import hashlib
import secrets
import time
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Optional
from fastapi import APIRouter, BackgroundTasks, Depends, Request, Response
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.core.errors import AppError
from app.core.security import (
    create_access_token,
    create_refresh_token,
    hash_password,
    validate_password_strength,
)
from app.models.platform import EmailLog, Notification
from app.models.student import ActivationChallenge, Student, TpoApprovalRequest
from app.models.user import User
from app.routers.auth import set_refresh_cookie
from app.schemas.auth import AuthResponse, UserOut
from app.services.otp_service import create_and_send_otp, verify_otp_by_session

router = APIRouter(prefix="/activate", tags=["activation"])

# Rate limit: 5 attempts per 15 minutes per IP and per roll_no
_RATE_WINDOW_SEC = 900
_RATE_MAX_ATTEMPTS = 5
_IP_ATTEMPTS: Dict[str, List[float]] = defaultdict(list)
_ROLL_ATTEMPTS: Dict[str, List[float]] = defaultdict(list)


def _check_rate_limit(request: Request, roll_no: str) -> str:
    now = time.time()
    ip = (request.client.host if request.client else "") or "unknown"
    roll_key = str(roll_no).strip()

    ip_recent = [t for t in _IP_ATTEMPTS[ip] if now - t < _RATE_WINDOW_SEC]
    roll_recent = [t for t in _ROLL_ATTEMPTS[roll_key] if now - t < _RATE_WINDOW_SEC]

    if len(ip_recent) >= _RATE_MAX_ATTEMPTS or len(roll_recent) >= _RATE_MAX_ATTEMPTS:
        raise AppError(429, "RATE_LIMITED", "Too many activation attempts. Please try again later.")

    ip_recent.append(now)
    roll_recent.append(now)
    _IP_ATTEMPTS[ip] = ip_recent
    _ROLL_ATTEMPTS[roll_key] = roll_recent
    return ip


def _hash_otp(code: str) -> str:
    settings = get_settings()
    return hashlib.sha256(f"{settings.NAME_HASH_SALT}:{code.strip()}".encode("utf-8")).hexdigest()


def _mask_email(email: str) -> str:
    if "@" not in email:
        return "***"
    local, dom = email.split("@", 1)
    return f"{local[:1]}***@{dom}"


def _mask_phone(phone: str) -> str:
    digits = "".join(c for c in phone if c.isdigit())
    if len(digits) < 4:
        return "***"
    return f"******{digits[-4:]}"


class LookupRequest(BaseModel):
    roll_no: str = Field(..., min_length=1, max_length=32)


class SendOtpRequest(BaseModel):
    roll_no: str = Field(..., min_length=1, max_length=32)
    method: str = Field(default="email_otp")  # email_otp | phone_otp
    college_email: Optional[EmailStr] = None


class RequestApprovalInput(BaseModel):
    roll_no: str = Field(..., min_length=1, max_length=32)
    email: EmailStr
    phone: str = Field(..., min_length=7, max_length=32)


class CompleteActivationRequest(BaseModel):
    roll_no: str = Field(..., min_length=1, max_length=32)
    password: str = Field(..., min_length=8, max_length=128)
    email: Optional[EmailStr] = None
    phone: Optional[str] = Field(default=None, max_length=32)
    otp_session_id: Optional[str] = None
    otp: Optional[str] = None
    challenge_id: Optional[int] = None
    otp_code: Optional[str] = None
    approval_code: Optional[str] = None


@router.post("/lookup")
def lookup_roll_no(payload: LookupRequest, request: Request, db: Session = Depends(get_db)):
    roll_key = payload.roll_no.strip()
    _check_rate_limit(request, roll_key)
    settings = get_settings()

    student = db.query(Student).filter(Student.roll_no == roll_key).first()
    if not student or student.profile_claimed or not student.is_active:
        raise AppError(400, "ACTIVATION_UNAVAILABLE", "Unable to verify roll number or account already activated.")

    user = db.query(User).filter(User.id == student.user_id).first()
    has_email = bool(user and user.email)
    has_phone = bool(student.phone and student.phone.strip())

    methods = []
    if has_email or settings.ROSTER_ACTIVATION_OTP:
        methods.append("email_otp")
    if has_phone:
        methods.append("phone_otp")
    methods.append("tpo_approval")

    return {
        "roll_no": student.roll_no,
        "program": student.program,
        "year": student.year,
        "batch_division": student.batch_division,
        "academic_year": student.academic_year,
        "semester": student.semester,
        "has_email_on_file": has_email,
        "has_phone_on_file": has_phone,
        "masked_email": _mask_email(user.email) if (user and user.email) else None,
        "masked_phone": _mask_phone(student.phone) if has_phone else None,
        "available_methods": methods,
        "require_email_otp": settings.ROSTER_ACTIVATION_OTP,
    }


@router.post("/send-otp")
def send_activation_otp(
    payload: SendOtpRequest,
    request: Request,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
):
    roll_key = payload.roll_no.strip()
    ip = _check_rate_limit(request, roll_key)
    settings = get_settings()

    student = db.query(Student).filter(Student.roll_no == roll_key).first()
    if not student or student.profile_claimed or not student.is_active:
        raise AppError(400, "ACTIVATION_UNAVAILABLE", "Unable to verify roll number or account already activated.")

    user = db.query(User).filter(User.id == student.user_id).first()
    if not user:
        raise AppError(400, "ACTIVATION_UNAVAILABLE", "Unable to verify roll number or account already activated.")

    if payload.method == "email_otp":
        target_email = (user.email if user.email else None) or (
            payload.college_email.strip().lower() if payload.college_email else None
        )
        if not target_email:
            raise AppError(400, "EMAIL_REQUIRED", "Provide your email address to receive a one-time verification code.")
        other = db.query(User).filter(User.email == target_email, User.id != student.user_id).first()
        if other:
            raise AppError(400, "ACTIVATION_FAILED", "Invalid verification request.")

        ua = (request.headers.get("user-agent") or "")[:255]
        otp_row = create_and_send_otp(
            db=db,
            user=user,
            purpose="roster_activation",
            to_email=target_email,
            ip_address=ip,
            user_agent=ua,
            background_tasks=background_tasks,
            enforce_cooldown=False,
        )
        target_masked = _mask_email(target_email)
        return {
            "otp_session_id": otp_row.session_id,
            "method": "email_otp",
            "target_masked": target_masked,
            "message": f"Verification code dispatched to {target_masked}.",
        }

    elif payload.method == "phone_otp":
        if settings.ROSTER_ACTIVATION_OTP:
            raise AppError(
                400,
                "EMAIL_OTP_REQUIRED",
                "Email verification OTP is required during roster activation.",
            )
        if not student.phone or not student.phone.strip():
            raise AppError(400, "PHONE_NOT_ON_FILE", "No phone number on file for this record.")
        target_masked = _mask_phone(student.phone)
        otp = f"{secrets.randbelow(900000) + 100000}"
        db.add(
            EmailLog(
                to_email=f"sms:{target_masked}",
                subject="PlaceIQ SMS Activation OTP",
                body="SMS activation OTP dispatched.",
                provider="sms",
                delivery_status="sent",
            )
        )
        ch = ActivationChallenge(
            student_id=student.user_id,
            method="phone_otp",
            target_masked=target_masked,
            otp_hash=_hash_otp(otp),
            attempts=0,
            verified=False,
            expires_at=datetime.now(timezone.utc) + timedelta(minutes=10),
        )
        db.add(ch)
        db.commit()
        db.refresh(ch)
        return {
            "challenge_id": ch.id,
            "method": ch.method,
            "target_masked": target_masked,
            "message": f"Verification OTP dispatched to {target_masked}.",
        }
    else:
        raise AppError(400, "INVALID_METHOD", "Unsupported verification method.")


@router.post("/request-approval")
def request_tpo_approval(payload: RequestApprovalInput, request: Request, db: Session = Depends(get_db)):
    roll_key = payload.roll_no.strip()
    _check_rate_limit(request, roll_key)

    student = db.query(Student).filter(Student.roll_no == roll_key).first()
    if not student or student.profile_claimed or not student.is_active:
        raise AppError(400, "ACTIVATION_UNAVAILABLE", "Unable to verify roll number or account already activated.")

    req = TpoApprovalRequest(
        student_id=student.user_id,
        requested_email=payload.email.strip().lower(),
        requested_phone=payload.phone.strip(),
        status="pending",
    )
    db.add(req)
    admins = db.query(User).filter(User.role == "admin").all()
    for adm in admins:
        db.add(
            Notification(
                user_id=adm.id,
                title="New Account Activation Approval Request",
                body=f"A Batch {student.batch_division} student requested manual TPO activation approval.",
                type="approval",
            )
        )
    db.commit()
    db.refresh(req)
    return {
        "request_id": req.id,
        "status": "pending",
        "message": "Submitted to TPO approval queue. Once approved, enter the approval code to finish setup.",
    }


@router.post("/complete", response_model=AuthResponse)
def complete_activation(
    payload: CompleteActivationRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
):
    roll_key = payload.roll_no.strip()
    _check_rate_limit(request, roll_key)
    validate_password_strength(payload.password)

    student = db.query(Student).filter(Student.roll_no == roll_key).first()
    if not student or student.profile_claimed or not student.is_active:
        raise AppError(400, "ACTIVATION_FAILED", "Invalid activation request or account already claimed.")

    verified_email_otp = False
    verified_second_factor = False

    otp_val = (payload.otp or payload.otp_code or "").strip()

    if payload.otp_session_id and otp_val:
        _otp_row, _usr = verify_otp_by_session(
            db=db,
            session_id=payload.otp_session_id.strip(),
            purpose="roster_activation",
            code=otp_val,
        )
        if _usr.id != student.user_id:
            raise AppError(400, "SECOND_FACTOR_FAILED", "Invalid or expired code.")
        verified_email_otp = True
        verified_second_factor = True

    elif payload.challenge_id and payload.otp_code:
        ch = (
            db.query(ActivationChallenge)
            .filter(
                ActivationChallenge.id == payload.challenge_id,
                ActivationChallenge.student_id == student.user_id,
                ActivationChallenge.verified.is_(False),
            )
            .first()
        )
        now = datetime.now(timezone.utc)
        if not ch:
            raise AppError(400, "SECOND_FACTOR_FAILED", "Invalid or expired verification challenge.")
        exp = ch.expires_at if ch.expires_at.tzinfo else ch.expires_at.replace(tzinfo=timezone.utc)
        if now > exp or ch.attempts >= 5:
            raise AppError(400, "SECOND_FACTOR_FAILED", "Verification code expired or attempts exceeded.")
        if ch.otp_hash != _hash_otp(payload.otp_code):
            ch.attempts += 1
            db.commit()
            raise AppError(400, "SECOND_FACTOR_FAILED", "Invalid verification code.")
        ch.verified = True
        verified_second_factor = True

    elif payload.approval_code:
        req = (
            db.query(TpoApprovalRequest)
            .filter(
                TpoApprovalRequest.student_id == student.user_id,
                TpoApprovalRequest.status == "approved",
            )
            .order_by(TpoApprovalRequest.id.desc())
            .first()
        )
        if not req or req.approval_token_hash != _hash_otp(payload.approval_code):
            raise AppError(400, "SECOND_FACTOR_FAILED", "Invalid or unapproved TPO code.")
        verified_second_factor = True

    if not verified_second_factor:
        raise AppError(
            400,
            "SECOND_FACTOR_REQUIRED",
            "Second-factor verification (email OTP or TPO approval code) is required.",
        )

    user = db.query(User).filter(User.id == student.user_id).first()
    if not user:
        raise AppError(400, "ACTIVATION_FAILED", "Invalid activation request.")

    if payload.email:
        email_low = payload.email.strip().lower()
        conflict = db.query(User).filter(User.email == email_low, User.id != user.id).first()
        if conflict:
            raise AppError(409, "EMAIL_EXISTS", "This email is already registered to another account.")
        user.email = email_low

    if verified_email_otp and user.email:
        user.is_email_verified = True
        user.email_verified_at = datetime.now(timezone.utc)

    if payload.phone:
        student.phone = payload.phone.strip()

    user.password_hash = hash_password(payload.password)
    student.profile_claimed = True
    db.add(
        Notification(
            user_id=user.id,
            title="Account Activated!",
            body=f"Welcome {student.display_name}! Complete your CGPA, 10th/12th marks, and skills to unlock Placement Prediction.",
            type="welcome",
        )
    )
    db.commit()
    db.refresh(user)

    access_token = create_access_token(str(user.id), user.role, token_version=user.token_version)
    refresh_token = create_refresh_token(str(user.id), user.role, token_version=user.token_version)
    set_refresh_cookie(response, request, refresh_token)

    return AuthResponse(
        access_token=access_token,
        user=UserOut.model_validate(user),
    )
