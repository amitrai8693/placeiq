import hashlib
import secrets
import time
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Optional
import jwt
from fastapi import APIRouter, BackgroundTasks, Depends, Query, Request, Response
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.core.deps import get_current_user
from app.core.errors import AppError
from app.core.security import (
    DUMMY_PASSWORD_HASH,
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    validate_password_strength,
    verify_password,
)
from app.models.platform import AuditLog, Notification
from app.models.student import Student
from app.models.user import OtpCode, TrustedDevice, User
from app.schemas.auth import (
    AuthResponse,
    ForgotPasswordRequest,
    LoginRequest,
    LoginStep1Response,
    RefreshRequest,
    RegisterRequest,
    RegisterResponse,
    ResendOtpRequest,
    ResetPasswordRequest,
    UserOut,
    VerifyLoginOtpRequest,
)
from app.services.email_service import TEST_MAILBOX, mask_email
from app.services.otp_service import (
    create_and_send_otp,
    is_user_locked,
    record_failed_security_attempt,
    reset_failed_security_attempts,
    verify_latest_otp_for_user,
    verify_otp_by_session,
)

router = APIRouter(prefix="/auth", tags=["auth"])

REFRESH_COOKIE_NAME = "placeiq_refresh_token"
TRUSTED_DEVICE_COOKIE_NAME = "placeiq_trusted_device"

# Per-IP auth rate limiter (e.g. login / forgot / resend probes)
_AUTH_IP_ATTEMPTS: Dict[str, List[float]] = defaultdict(list)
_AUTH_IP_WINDOW_SEC = 900
_AUTH_IP_MAX_ATTEMPTS = 40


def _check_auth_ip_limit(request: Request) -> str:
    ip = (request.client.host if request.client else "") or "unknown"
    now = time.time()
    recent = [t for t in _AUTH_IP_ATTEMPTS[ip] if now - t < _AUTH_IP_WINDOW_SEC]
    if len(recent) >= _AUTH_IP_MAX_ATTEMPTS:
        raise AppError(429, "RATE_LIMITED", "Too many authentication requests. Please try again later.")
    recent.append(now)
    _AUTH_IP_ATTEMPTS[ip] = recent
    return ip


def _cookie_secure_flag(request: Request) -> bool:
    settings = get_settings()
    return bool(settings.is_production or settings.COOKIE_SECURE or request.url.scheme == "https")


def set_refresh_cookie(response: Response, request: Request, token: str) -> None:
    settings = get_settings()
    response.set_cookie(
        key=REFRESH_COOKIE_NAME,
        value=token,
        httponly=True,
        secure=_cookie_secure_flag(request),
        samesite="strict",
        max_age=settings.REFRESH_TOKEN_EXPIRE_DAYS * 86400,
        path="/api/v1/auth",
    )


def clear_refresh_cookie(response: Response, request: Request) -> None:
    response.delete_cookie(
        key=REFRESH_COOKIE_NAME,
        path="/api/v1/auth",
        httponly=True,
        secure=_cookie_secure_flag(request),
        samesite="strict",
    )


def _hash_device_token(raw_token: str) -> str:
    settings = get_settings()
    return hashlib.sha256(f"{settings.OTP_HMAC_SECRET}:dev:{raw_token}".encode("utf-8")).hexdigest()


@router.post("/register", response_model=RegisterResponse, status_code=201)
def register(payload: RegisterRequest, request: Request, db: Session = Depends(get_db)):
    _check_auth_ip_limit(request)
    if payload.role != "student":
        raise AppError(403, "FORBIDDEN", "Self-registration is restricted to students")

    validate_password_strength(payload.password)

    clean_email = payload.email.strip().lower()
    existing = db.query(User).filter(User.email == clean_email).first()
    if existing:
        raise AppError(409, "EMAIL_EXISTS", "An account with this email already exists")

    roll_no = (payload.roll_no or "").strip() or f"PIQ{int(datetime.now(timezone.utc).timestamp())}"
    existing_st = db.query(Student).filter(Student.roll_no == roll_no).first()
    if existing_st:
        if not existing_st.profile_claimed:
            raise AppError(
                409,
                "ROLL_IN_ROSTER",
                "This roll number is already in the MCA FY roster. Please activate your account using OTP/TPO approval on the Activate page.",
            )
        raise AppError(409, "ROLL_EXISTS", "Roll number is already registered")

    user = User(
        name=payload.name.strip(),
        email=clean_email,
        password_hash=hash_password(payload.password),
        role="student",
        is_active=True,
        is_email_verified=False,
    )
    db.add(user)
    db.flush()

    div = (payload.batch_division or "A").strip().upper()
    if div not in ("A", "B", "C", "D", "E"):
        div = "A"

    student = Student(
        user_id=user.id,
        roll_no=roll_no,
        display_name=payload.name.strip(),
        program="MCA",
        year="FY",
        batch_division=div,
        academic_year="2026-27",
        semester=1,
        profile_claimed=True,
        branch=(payload.branch or "MCA").upper(),
        passout_year=payload.passout_year or 2028,
        cgpa=0.0,
        backlogs=0,
        tenth_pct=0.0,
        twelfth_pct=0.0,
    )
    db.add(student)
    db.add(
        Notification(
            user_id=user.id,
            title="Welcome to PlaceIQ!",
            body="Sign in with your email OTP and complete your academic profile to unlock AI placement predictions.",
            type="welcome",
        )
    )
    db.add(
        AuditLog(
            actor_user_id=user.id,
            action="USER_REGISTERED",
            target_type="users",
            target_id=str(user.id),
            details={"role": "student"},
        )
    )
    db.commit()

    return RegisterResponse(
        message="Account created. Please sign in with your email and verification code.",
        email=clean_email,
    )


@router.post("/login", response_model=LoginStep1Response)
def login_step1(
    payload: LoginRequest,
    request: Request,
    response: Response,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
):
    ip = _check_auth_ip_limit(request)
    settings = get_settings()
    now = datetime.now(timezone.utc)

    user: Optional[User] = None
    if payload.email:
        user = db.query(User).filter(User.email == payload.email.strip().lower()).first()
    elif payload.roll_no:
        st = db.query(Student).filter(Student.roll_no == str(payload.roll_no).strip()).first()
        if st:
            if not st.profile_claimed:
                raise AppError(
                    403,
                    "ACCOUNT_NOT_ACTIVATED",
                    "Account not yet activated. Please activate your roll number first.",
                )
            user = db.query(User).filter(User.id == st.user_id).first()
    else:
        raise AppError(400, "MISSING_IDENTIFIER", "Provide email and password to sign in.")

    # Constant-timing password check (even when user doesn't exist)
    pw_ok = verify_password(payload.password, user.password_hash if user else DUMMY_PASSWORD_HASH)

    if not user or not user.email:
        raise AppError(401, "INVALID_CREDENTIALS", "Invalid email or password")

    if is_user_locked(user, now):
        db.add(
            AuditLog(
                actor_user_id=user.id,
                action="LOGIN_LOCKED_ATTEMPT",
                target_type="users",
                target_id=str(user.id),
                details={"role": user.role},
            )
        )
        db.commit()
        raise AppError(
            423,
            "ACCOUNT_LOCKED",
            "Account temporarily locked due to too many failed attempts. Please try again later.",
        )

    if not pw_ok:
        record_failed_security_attempt(db, user, now)
        db.add(
            AuditLog(
                actor_user_id=user.id,
                action="LOGIN_FAILED",
                target_type="users",
                target_id=str(user.id),
                details={"failed_count": user.failed_login_count},
            )
        )
        db.commit()
        raise AppError(401, "INVALID_CREDENTIALS", "Invalid email or password")

    if not user.is_active:
        raise AppError(403, "ACCOUNT_DISABLED", "Account is deactivated")

    # Optional: Trusted device check (NEVER bypasses OTP for TPO/Admin)
    raw_dev_cookie = request.cookies.get(TRUSTED_DEVICE_COOKIE_NAME)
    if raw_dev_cookie and user.role != "admin":
        dev_hash = _hash_device_token(raw_dev_cookie)
        td = (
            db.query(TrustedDevice)
            .filter(
                TrustedDevice.user_id == user.id,
                TrustedDevice.token_hash == dev_hash,
                TrustedDevice.revoked_at.is_(None),
            )
            .first()
        )
        exp = td.expires_at if (td and td.expires_at.tzinfo) else (td.expires_at.replace(tzinfo=timezone.utc) if td else None)
        if td and exp and exp > now:
            td.last_used_at = now
            reset_failed_security_attempts(user)
            db.add(
                AuditLog(
                    actor_user_id=user.id,
                    action="LOGIN_SUCCESS_TRUSTED_DEVICE",
                    target_type="users",
                    target_id=str(user.id),
                    details={"device_id": td.id},
                )
            )
            db.commit()
            acc = create_access_token(str(user.id), user.role, token_version=user.token_version)
            ref = create_refresh_token(str(user.id), user.role, token_version=user.token_version)
            set_refresh_cookie(response, request, ref)
            return LoginStep1Response(
                requires_otp=False,
                access_token=acc,
                user=UserOut.model_validate(user),
            )

    ua = (request.headers.get("user-agent") or "")[:255]
    otp_row = create_and_send_otp(
        db=db,
        user=user,
        purpose="login",
        to_email=user.email,
        ip_address=ip,
        user_agent=ua,
        background_tasks=background_tasks,
        enforce_cooldown=False,
    )

    return LoginStep1Response(
        requires_otp=True,
        otp_session_id=otp_row.session_id,
        masked_email=mask_email(user.email),
        expires_in_seconds=settings.OTP_EXPIRY_MINUTES * 60,
        cooldown_seconds=60,
    )


@router.post("/login/verify-otp", response_model=AuthResponse)
def login_verify_otp(
    payload: VerifyLoginOtpRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
):
    _check_auth_ip_limit(request)
    settings = get_settings()
    _otp_row, user = verify_otp_by_session(
        db=db,
        session_id=payload.otp_session_id.strip(),
        purpose="login",
        code=payload.otp.strip(),
    )

    now = datetime.now(timezone.utc)
    if not user.is_email_verified:
        user.is_email_verified = True
        user.email_verified_at = now

    if payload.trust_device and user.role != "admin":
        raw_dev_token = secrets.token_urlsafe(32)
        ua_label = (payload.device_label or request.headers.get("user-agent") or "Trusted Browser")[:110]
        db.add(
            TrustedDevice(
                user_id=user.id,
                token_hash=_hash_device_token(raw_dev_token),
                device_label=ua_label,
                expires_at=now + timedelta(days=settings.TRUSTED_DEVICE_DAYS),
            )
        )
        response.set_cookie(
            key=TRUSTED_DEVICE_COOKIE_NAME,
            value=raw_dev_token,
            httponly=True,
            secure=_cookie_secure_flag(request),
            samesite="strict",
            max_age=settings.TRUSTED_DEVICE_DAYS * 86400,
            path="/api/v1/auth",
        )

    db.add(
        AuditLog(
            actor_user_id=user.id,
            action="LOGIN_SUCCESS",
            target_type="users",
            target_id=str(user.id),
            details={"role": user.role},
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


@router.post("/resend-otp")
def resend_otp(
    payload: ResendOtpRequest,
    request: Request,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
):
    ip = _check_auth_ip_limit(request)
    ua = (request.headers.get("user-agent") or "")[:255]

    existing = (
        db.query(OtpCode)
        .filter(OtpCode.session_id == payload.otp_session_id.strip())
        .first()
    )
    if not existing:
        # Never reveal session/account existence
        return {"message": "If eligible, a new code has been sent.", "cooldown_seconds": 60}

    user = db.query(User).filter(User.id == existing.user_id).first()
    if not user or not user.email or not user.is_active:
        return {"message": "If eligible, a new code has been sent.", "cooldown_seconds": 60}

    new_otp = create_and_send_otp(
        db=db,
        user=user,
        purpose=existing.purpose,
        to_email=user.email,
        ip_address=ip,
        user_agent=ua,
        background_tasks=background_tasks,
        enforce_cooldown=True,
    )
    return {
        "message": "If eligible, a new code has been sent.",
        "otp_session_id": new_otp.session_id,
        "cooldown_seconds": 60,
    }


@router.post("/forgot-password")
def forgot_password(
    payload: ForgotPasswordRequest,
    request: Request,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
):
    ip = _check_auth_ip_limit(request)
    ua = (request.headers.get("user-agent") or "")[:255]
    user = db.query(User).filter(User.email == payload.email.strip().lower()).first()

    if user and user.email and user.is_active:
        try:
            create_and_send_otp(
                db=db,
                user=user,
                purpose="reset_password",
                to_email=user.email,
                ip_address=ip,
                user_agent=ua,
                background_tasks=background_tasks,
                enforce_cooldown=False,
            )
        except AppError:
            # Suppress rate-limit detail on forgot-password so account state never leaks
            pass

    return {
        "message": "If an account exists for that email, a reset code has been sent.",
    }


@router.post("/reset-password")
def reset_password(
    payload: ResetPasswordRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
):
    _check_auth_ip_limit(request)
    validate_password_strength(payload.new_password)

    user = db.query(User).filter(User.email == payload.email.strip().lower()).first()
    if not user or not user.is_active:
        raise AppError(400, "INVALID_OTP", "Invalid or expired code.")

    verify_latest_otp_for_user(db, user, "reset_password", payload.otp.strip())

    user.password_hash = hash_password(payload.new_password)
    user.token_version = (user.token_version or 1) + 1
    db.add(
        AuditLog(
            actor_user_id=user.id,
            action="PASSWORD_RESET",
            target_type="users",
            target_id=str(user.id),
            details={},
        )
    )
    db.commit()
    clear_refresh_cookie(response, request)
    return {"message": "Password updated successfully. All sessions have been signed out."}


@router.post("/refresh", response_model=AuthResponse)
def refresh_token(
    request: Request,
    response: Response,
    payload: Optional[RefreshRequest] = None,
    db: Session = Depends(get_db),
):
    raw_refresh = request.cookies.get(REFRESH_COOKIE_NAME) or (payload.refresh_token if payload else None)
    if not raw_refresh:
        raise AppError(401, "INVALID_TOKEN", "Refresh token required")

    try:
        decoded = decode_token(raw_refresh)
        if decoded.get("type") != "refresh":
            raise AppError(401, "INVALID_TOKEN", "Refresh token required")
        user_id = int(decoded["sub"])
        tv = decoded.get("tv")
    except jwt.ExpiredSignatureError:
        raise AppError(401, "TOKEN_EXPIRED", "Refresh token expired")
    except AppError:
        raise
    except Exception:
        raise AppError(401, "INVALID_TOKEN", "Invalid refresh token")

    user = db.query(User).filter(User.id == user_id).first()
    if not user or not user.is_active:
        raise AppError(401, "USER_INACTIVE", "User not found or inactive")
    if tv is not None and int(tv) != int(user.token_version):
        clear_refresh_cookie(response, request)
        raise AppError(401, "TOKEN_REVOKED", "Session invalidated. Please sign in again.")

    new_access = create_access_token(str(user.id), user.role, token_version=user.token_version)
    new_refresh = create_refresh_token(str(user.id), user.role, token_version=user.token_version)
    set_refresh_cookie(response, request, new_refresh)

    return AuthResponse(
        access_token=new_access,
        user=UserOut.model_validate(user),
    )


@router.post("/logout")
def logout(request: Request, response: Response):
    clear_refresh_cookie(response, request)
    return {"message": "Signed out cleanly"}


@router.get("/trusted-devices")
def list_trusted_devices(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    now = datetime.now(timezone.utc)
    rows = (
        db.query(TrustedDevice)
        .filter(TrustedDevice.user_id == current_user.id, TrustedDevice.revoked_at.is_(None))
        .order_by(TrustedDevice.last_used_at.desc())
        .all()
    )
    items = []
    for r in rows:
        exp = r.expires_at if r.expires_at.tzinfo else r.expires_at.replace(tzinfo=timezone.utc)
        if exp > now:
            items.append(
                {
                    "id": r.id,
                    "device_label": r.device_label,
                    "created_at": r.created_at,
                    "last_used_at": r.last_used_at,
                    "expires_at": r.expires_at,
                }
            )
    return items


@router.delete("/trusted-devices/{device_id}")
def revoke_trusted_device(
    device_id: int,
    request: Request,
    response: Response,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    td = (
        db.query(TrustedDevice)
        .filter(TrustedDevice.id == device_id, TrustedDevice.user_id == current_user.id)
        .first()
    )
    if not td:
        raise AppError(404, "NOT_FOUND", "Trusted device not found")
    td.revoked_at = datetime.now(timezone.utc)
    db.commit()
    response.delete_cookie(key=TRUSTED_DEVICE_COOKIE_NAME, path="/api/v1/auth")
    return {"message": "Trusted device revoked"}


@router.get("/test-mailbox")
def get_test_mailbox(email: str = Query(default="")):
    settings = get_settings()
    if settings.is_production:
        raise AppError(404, "NOT_FOUND", "Not available")
    target = email.strip().lower()
    items = list(TEST_MAILBOX)
    if target:
        items = [m for m in items if m["to_email"].lower() == target]
    return list(reversed(items))
