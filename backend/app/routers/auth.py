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
from app.core.errors import AppError
from app.core.security import (
    DUMMY_PASSWORD_HASH,
    create_access_token,
    create_refresh_token,
    decode_token,
    ensure_password_not_reused,
    hash_password,
    normalize_and_validate_gmail,
    record_password_history,
    reset_password_history,
    validate_password_policy,
    verify_password,
)
from app.models.platform import AuditLog, Notification
from app.models.student import Student
from app.models.user import Invite, OtpCode, User, UserSession
from app.schemas.auth import (
    AcceptInviteRequest,
    AuthResponse,
    ForgotPasswordRequest,
    LoginRequest,
    LoginStep1Response,
    RefreshRequest,
    RegisterResponse,
    ResendOtpRequest,
    ResetPasswordRequest,
    StudentRegisterRequest,
    UserOut,
    VerifyLoginOtpRequest,
)
from app.services.email_service import (
    TEST_MAILBOX,
    build_admin_login_alert_template,
    create_email_log_entry,
    deliver_email_with_retries,
    get_email_provider,
    mask_email,
)
from app.services.otp_service import (
    create_and_send_otp,
    get_runtime_security_limits,
    is_user_locked,
    record_failed_security_attempt,
    reset_failed_security_attempts,
    verify_latest_otp_for_user,
    verify_otp_by_session,
)

router = APIRouter(prefix="/auth", tags=["auth"])

REFRESH_COOKIE_NAME = "placeiq_refresh_token"

# Rate limiters per IP (5 per 15 min on student register; 40 per 15 min on general auth endpoints)
_REGISTER_IP_ATTEMPTS: Dict[str, List[float]] = defaultdict(list)
_AUTH_IP_ATTEMPTS: Dict[str, List[float]] = defaultdict(list)
_RATE_WINDOW_SEC = 900


def _client_ip(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for", "")
    if forwarded:
        first = forwarded.split(",")[0].strip()
        if first:
            return first[:64]
    real_ip = (request.headers.get("x-real-ip") or "").strip()
    if real_ip:
        return real_ip[:64]
    return (request.client.host if request.client else "") or "unknown"


def _check_register_ip_limit(request: Request) -> str:
    ip = _client_ip(request)
    now = time.time()
    recent = [t for t in _REGISTER_IP_ATTEMPTS[ip] if now - t < _RATE_WINDOW_SEC]
    if len(recent) >= 5:
        raise AppError(429, "RATE_LIMITED", "Too many registration attempts. Please try again later.")
    recent.append(now)
    _REGISTER_IP_ATTEMPTS[ip] = recent
    return ip


def _check_auth_ip_limit(request: Request) -> str:
    ip = _client_ip(request)
    now = time.time()
    recent = [t for t in _AUTH_IP_ATTEMPTS[ip] if now - t < _RATE_WINDOW_SEC]
    if len(recent) >= 40:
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


def _hash_token(raw: str) -> str:
    settings = get_settings()
    return hashlib.sha256(f"{settings.OTP_HMAC_SECRET}:{raw}".encode("utf-8")).hexdigest()


def _issue_session_and_tokens(
    db: Session,
    user: User,
    request: Request,
    response: Response,
) -> str:
    settings = get_settings()
    now = datetime.now(timezone.utc)
    ip = _client_ip(request)
    device = (request.headers.get("user-agent") or "Browser")[:250]

    # Create session row first to obtain session ID for token binding
    placeholder_hash = _hash_token(secrets.token_urlsafe(32))
    sess = UserSession(
        user_id=user.id,
        refresh_token_hash=placeholder_hash,
        device=device,
        ip=ip[:64],
        expires_at=now + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS),
        last_activity_at=now,
    )
    db.add(sess)
    db.flush()

    access_token = create_access_token(
        str(user.id),
        user.role,
        token_version=user.token_version,
        session_id=sess.id,
    )
    refresh_token = create_refresh_token(
        str(user.id),
        user.role,
        token_version=user.token_version,
        session_id=sess.id,
    )
    sess.refresh_token_hash = _hash_token(refresh_token)
    set_refresh_cookie(response, request, refresh_token)
    return access_token


@router.post("/student/register", response_model=RegisterResponse, status_code=201)
def student_register(
    payload: StudentRegisterRequest,
    request: Request,
    db: Session = Depends(get_db),
):
    ip = _check_register_ip_limit(request)

    clean_name = " ".join(payload.name.strip().split())
    if len(clean_name) < 2:
        raise AppError(400, "INVALID_NAME", "Please enter your full name (at least 2 characters).")

    roll_key = payload.roll_no.strip()
    if not roll_key:
        raise AppError(400, "INVALID_ROLL_NO", "Please enter your roll number.")
    if roll_key.isdigit():
        roll_key = str(int(roll_key))

    batch_key = payload.batch.strip().upper()
    if batch_key not in ("A", "B", "C", "D", "E"):
        raise AppError(400, "INVALID_BATCH", "Batch must be one of A, B, C, D, or E.")

    clean_gmail = normalize_and_validate_gmail(payload.email)

    validate_password_policy(
        payload.password,
        role="STUDENT",
        name=clean_name,
        email=clean_gmail,
        roll_no=roll_key,
    )

    if payload.password != payload.confirm_password:
        raise AppError(400, "PASSWORD_MISMATCH", "Passwords do not match.")

    # Roll No must exist in imported roster, be active, unclaimed, and match chosen batch
    student = db.query(Student).filter(Student.roll_no == roll_key).first()
    if not student:
        db.add(
            AuditLog(
                actor_user_id=None,
                action="STUDENT_REGISTER_REJECTED",
                target_type="students",
                target_id="roll_not_found",
                ip_address=ip[:64],
                details={"reason": "roll_not_found"},
            )
        )
        db.commit()
        raise AppError(
            404,
            "ROLL_NOT_FOUND",
            "Roll number not found in the MCA FY roster. Check your roll number or contact your TPO.",
        )

    if not student.is_active:
        db.add(
            AuditLog(
                actor_user_id=None,
                action="STUDENT_REGISTER_REJECTED",
                target_type="students",
                target_id="student_inactive",
                ip_address=ip[:64],
                details={"reason": "student_inactive"},
            )
        )
        db.commit()
        raise AppError(
            403,
            "STUDENT_INACTIVE",
            "This roster account has been deactivated. Contact your TPO.",
        )

    if student.profile_claimed:
        db.add(
            AuditLog(
                actor_user_id=None,
                action="STUDENT_REGISTER_REJECTED",
                target_type="students",
                target_id="roll_already_claimed",
                ip_address=ip[:64],
                details={"reason": "roll_already_claimed"},
            )
        )
        db.commit()
        raise AppError(
            409,
            "ROLL_ALREADY_CLAIMED",
            "This roll number is already registered. Please sign in or contact your TPO.",
        )

    if student.batch_division.upper() != batch_key:
        db.add(
            AuditLog(
                actor_user_id=None,
                action="STUDENT_REGISTER_REJECTED",
                target_type="students",
                target_id="batch_mismatch",
                ip_address=ip[:64],
                details={"reason": "batch_mismatch"},
            )
        )
        db.commit()
        raise AppError(
            400,
            "BATCH_MISMATCH",
            "Selected batch does not match the roster record for this roll number.",
        )

    # Gmail must be unique
    if db.query(User).filter(User.email == clean_gmail).first():
        db.add(
            AuditLog(
                actor_user_id=None,
                action="STUDENT_REGISTER_REJECTED",
                target_type="users",
                target_id="duplicate_email",
                ip_address=ip[:64],
                details={"reason": "duplicate_email"},
            )
        )
        db.commit()
        raise AppError(
            409,
            "EMAIL_ALREADY_REGISTERED",
            "This Gmail address is already registered. Please sign in or use a different @gmail.com address.",
        )

    user = db.query(User).filter(User.id == student.user_id).first()
    if not user:
        raise AppError(404, "ROLL_NOT_FOUND", "Student user record not found. Contact your TPO.")

    # Preserve privacy-safe display_name from roster (never overwrite with parents' names)
    safe_display = student.display_name or user.name
    now = datetime.now(timezone.utc)

    new_hash = hash_password(payload.password)
    user.name = safe_display
    user.email = clean_gmail
    user.password_hash = new_hash
    user.role = "STUDENT"
    user.status = "ACTIVE"
    user.is_active = True
    user.is_email_verified = False
    user.password_changed_at = now
    student.profile_claimed = True
    reset_password_history(db, user, new_hash)

    db.add(
        Notification(
            user_id=user.id,
            title="Account Claimed!",
            body=f"Welcome {safe_display}! Sign in with your Gmail + 6-digit OTP and complete your profile to unlock AI predictions.",
            type="welcome",
        )
    )
    db.add(
        AuditLog(
            actor_user_id=user.id,
            action="STUDENT_REGISTERED",
            target_type="users",
            target_id=str(user.id),
            ip_address=ip[:64],
            details={"batch": batch_key},
        )
    )
    db.commit()

    return RegisterResponse(
        message="Account created! Sign in with your Gmail and 6-digit login code.",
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

    clean_gmail = normalize_and_validate_gmail(payload.email)
    requested_role = payload.role.strip().upper()
    if requested_role not in ("STUDENT", "TPO", "ADMIN"):
        raise AppError(400, "INVALID_ROLE", "Role tab must be STUDENT, TPO, or ADMIN.")

    user = db.query(User).filter(User.email == clean_gmail).first()
    pw_ok = verify_password(payload.password, user.password_hash if user else DUMMY_PASSWORD_HASH)

    if not user or user.status == "INVITED":
        raise AppError(401, "INVALID_CREDENTIALS", "Invalid email or password")

    # Lockout check
    if is_user_locked(user, now) or user.status == "LOCKED":
        if is_user_locked(user, now):
            db.add(
                AuditLog(
                    actor_user_id=user.id,
                    action="LOGIN_LOCKED_ATTEMPT",
                    target_type="users",
                    target_id=str(user.id),
                    ip_address=ip[:64],
                    details={"role": user.role},
                )
            )
            db.commit()
            raise AppError(423, "ACCOUNT_LOCKED", "Account temporarily locked. Please try again later.")
        # Lock expired cleanly -> restore ACTIVE status
        reset_failed_security_attempts(user)

    if not pw_ok:
        record_failed_security_attempt(db, user, now)
        db.add(
            AuditLog(
                actor_user_id=user.id,
                action="LOGIN_FAILED",
                target_type="users",
                target_id=str(user.id),
                ip_address=ip[:64],
                details={"failed_count": user.failed_login_count},
            )
        )
        db.commit()
        raise AppError(401, "INVALID_CREDENTIALS", "Invalid email or password")

    # Role tab enforcement (never leak role mismatch vs password error)
    if user.role.upper() != requested_role:
        db.add(
            AuditLog(
                actor_user_id=user.id,
                action="LOGIN_ROLE_TAB_MISMATCH",
                target_type="users",
                target_id=str(user.id),
                ip_address=ip[:64],
                details={"requested_role": requested_role},
            )
        )
        db.commit()
        raise AppError(401, "INVALID_CREDENTIALS", "Invalid email or password")

    # Deactivated check (shown only after valid password + role check)
    if not user.is_active or user.status == "DISABLED":
        raise AppError(403, "ACCOUNT_DISABLED", "Your account is disabled. Contact the Admin.")

    # Maintenance mode check
    limits = get_runtime_security_limits(db)
    if limits["maintenance_mode"] and user.role != "ADMIN":
        raise AppError(503, "MAINTENANCE_MODE", "System is under maintenance. Please try again later.")

    # Admin optional bypass ONLY when ADMIN_2FA is explicitly false (true by default)
    if user.role == "ADMIN" and not settings.ADMIN_2FA:
        user.last_login_at = now
        user.last_login_ip = ip[:64]
        access = _issue_session_and_tokens(db, user, request, response)
        db.add(
            AuditLog(
                actor_user_id=user.id,
                action="ADMIN_LOGIN_SUCCESS",
                target_type="users",
                target_id=str(user.id),
                ip_address=ip[:64],
                details={"2fa": False},
            )
        )
        db.commit()
        return LoginStep1Response(
            requires_otp=False,
            access_token=access,
            user=UserOut.model_validate(user),
        )

    ua = (request.headers.get("user-agent") or "")[:255]
    otp_row, expiry_sec = create_and_send_otp(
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
        expires_in_seconds=expiry_sec,
        cooldown_seconds=60,
    )


@router.post("/login/verify-otp", response_model=AuthResponse)
def login_verify_otp(
    payload: VerifyLoginOtpRequest,
    request: Request,
    response: Response,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
):
    ip = _check_auth_ip_limit(request)
    settings = get_settings()
    _otp_row, user = verify_otp_by_session(
        db=db,
        session_id=payload.otp_session_id.strip(),
        purpose="login",
        code=payload.otp.strip(),
        ip_address=ip,
    )

    now = datetime.now(timezone.utc)
    if not user.is_email_verified:
        user.is_email_verified = True
        user.email_verified_at = now
    user.last_login_at = now
    user.last_login_ip = ip[:64]

    access_token = _issue_session_and_tokens(db, user, request, response)

    db.add(
        AuditLog(
            actor_user_id=user.id,
            action="LOGIN_SUCCESS",
            target_type="users",
            target_id=str(user.id),
            ip_address=ip[:64],
            details={"role": user.role},
        )
    )

    # Send "New admin login" alert email on every successful Admin login
    if user.role == "ADMIN" and user.email:
        ua = (request.headers.get("user-agent") or "Browser")[:120]
        alert = build_admin_login_alert_template(
            login_time=now.strftime("%Y-%m-%d %H:%M:%S UTC"),
            ip_address=ip,
            device=ua,
            app_name=settings.APP_NAME,
        )
        log_entry = create_email_log_entry(db, user.email, alert.subject, "admin_login_alert")
        db.commit()
        prov = get_email_provider()
        background_tasks.add_task(
            deliver_email_with_retries,
            log_id=log_entry.id,
            to_email=user.email,
            subject=alert.subject,
            html_body=alert.html_body,
            text_body=alert.text_body,
            provider=prov,
        )
    else:
        db.commit()

    db.refresh(user)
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
        return {"message": "If eligible, a new code has been sent.", "cooldown_seconds": 60}

    user = db.query(User).filter(User.id == existing.user_id).first()
    if not user or not user.email or not user.is_active or user.status != "ACTIVE":
        return {"message": "If eligible, a new code has been sent.", "cooldown_seconds": 60}

    new_otp, expiry_sec = create_and_send_otp(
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
        "expires_in_seconds": expiry_sec,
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
    clean_gmail = normalize_and_validate_gmail(payload.email)
    user = db.query(User).filter(User.email == clean_gmail).first()

    if user and user.email and user.is_active and user.status == "ACTIVE":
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
            pass

    return {
        "message": "If an account exists for that Gmail, a reset code has been sent.",
    }


@router.post("/reset-password")
def reset_password(
    payload: ResetPasswordRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
):
    ip = _check_auth_ip_limit(request)
    clean_gmail = normalize_and_validate_gmail(payload.email)

    user = db.query(User).filter(User.email == clean_gmail).first()
    if not user or not user.is_active or user.status == "DISABLED":
        raise AppError(400, "INVALID_OTP", "Invalid or expired code.")

    if payload.confirm_password is not None and payload.new_password != payload.confirm_password:
        raise AppError(400, "PASSWORD_MISMATCH", "Passwords do not match.")

    roll_no = user.student.roll_no if (user.role == "STUDENT" and user.student) else ""
    validate_password_policy(
        payload.new_password,
        role=user.role,
        name=user.name,
        email=clean_gmail,
        roll_no=roll_no,
    )

    otp_row = verify_latest_otp_for_user(
        db,
        user,
        "reset_password",
        payload.otp.strip(),
        ip_address=ip,
        consume=False,
    )
    ensure_password_not_reused(db, user, payload.new_password)

    now = datetime.now(timezone.utc)
    otp_row.consumed_at = now
    new_hash = hash_password(payload.new_password)
    record_password_history(db, user, new_hash)
    user.password_hash = new_hash
    user.password_changed_at = now
    user.token_version = (user.token_version or 1) + 1

    # Revoke all active sessions on password reset
    active_sessions = (
        db.query(UserSession)
        .filter(UserSession.user_id == user.id, UserSession.revoked_at.is_(None))
        .all()
    )
    for s in active_sessions:
        s.revoked_at = now

    db.add(
        AuditLog(
            actor_user_id=user.id,
            action="PASSWORD_RESET",
            target_type="users",
            target_id=str(user.id),
            ip_address=ip[:64],
            details={},
        )
    )
    db.commit()
    clear_refresh_cookie(response, request)
    return {"message": "Password updated successfully. All sessions have been signed out."}


@router.post("/accept-invite")
def accept_invite(
    payload: AcceptInviteRequest,
    request: Request,
    db: Session = Depends(get_db),
):
    ip = _check_auth_ip_limit(request)
    token_hash = _hash_token(payload.token.strip())
    inv = db.query(Invite).filter(Invite.token_hash == token_hash).first()

    now = datetime.now(timezone.utc)
    if not inv or inv.used_at is not None:
        raise AppError(400, "INVALID_INVITE", "Invite link is invalid or has already been used.")
    exp = inv.expires_at if inv.expires_at.tzinfo else inv.expires_at.replace(tzinfo=timezone.utc)
    if now > exp:
        raise AppError(400, "EXPIRED_INVITE", "Invite link has expired. Ask an Admin to resend the invite.")

    user = db.query(User).filter(User.email == inv.email.lower(), User.role == inv.role).first()
    if not user:
        raise AppError(400, "INVALID_INVITE", "Invited account not found.")

    if payload.confirm_password is not None and payload.new_password != payload.confirm_password:
        raise AppError(400, "PASSWORD_MISMATCH", "Passwords do not match.")

    validate_password_policy(
        payload.new_password,
        role=user.role,
        name=user.name,
        email=user.email or inv.email,
    )

    new_hash = hash_password(payload.new_password)
    user.password_hash = new_hash
    user.status = "ACTIVE"
    user.is_active = True
    user.is_email_verified = True
    user.email_verified_at = now
    user.password_changed_at = now
    inv.used_at = now
    reset_password_history(db, user, new_hash)

    db.add(
        AuditLog(
            actor_user_id=user.id,
            action="INVITE_ACCEPTED",
            target_type="invites",
            target_id=str(inv.id),
            ip_address=ip[:64],
            details={"role": user.role},
        )
    )
    db.commit()
    return {"message": f"{user.role} account activated! Please sign in with your Gmail and 6-digit OTP."}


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
        sid = decoded.get("sid")
    except jwt.ExpiredSignatureError:
        raise AppError(401, "TOKEN_EXPIRED", "Refresh token expired")
    except AppError:
        raise
    except Exception:
        raise AppError(401, "INVALID_TOKEN", "Invalid refresh token")

    user = db.query(User).filter(User.id == user_id).first()
    if not user or not user.is_active or user.status != "ACTIVE":
        raise AppError(401, "USER_INACTIVE", "User not found or inactive")
    if tv is not None and int(tv) != int(user.token_version):
        clear_refresh_cookie(response, request)
        raise AppError(401, "TOKEN_REVOKED", "Session invalidated. Please sign in again.")

    now = datetime.now(timezone.utc)
    if sid is not None:
        sess = db.query(UserSession).filter(UserSession.id == int(sid), UserSession.user_id == user.id).first()
        if not sess or sess.revoked_at is not None or sess.refresh_token_hash != _hash_token(raw_refresh):
            clear_refresh_cookie(response, request)
            raise AppError(401, "SESSION_REVOKED", "Session has been revoked.")
        settings = get_settings()
        last_act = sess.last_activity_at if sess.last_activity_at.tzinfo else sess.last_activity_at.replace(tzinfo=timezone.utc)
        if user.role == "ADMIN" and (now - last_act) > timedelta(minutes=settings.ADMIN_IDLE_TIMEOUT_MINUTES):
            sess.revoked_at = now
            db.commit()
            clear_refresh_cookie(response, request)
            raise AppError(401, "ADMIN_IDLE_TIMEOUT", "Admin session timed out due to inactivity.")
        new_access = create_access_token(str(user.id), user.role, token_version=user.token_version, session_id=sess.id)
        new_refresh = create_refresh_token(str(user.id), user.role, token_version=user.token_version, session_id=sess.id)
        sess.refresh_token_hash = _hash_token(new_refresh)
        sess.last_activity_at = now
        db.commit()
    else:
        new_access = _issue_session_and_tokens(db, user, request, response)
        db.commit()
        return AuthResponse(access_token=new_access, user=UserOut.model_validate(user))

    set_refresh_cookie(response, request, new_refresh)
    return AuthResponse(access_token=new_access, user=UserOut.model_validate(user))


@router.post("/logout")
def logout(request: Request, response: Response, db: Session = Depends(get_db)):
    raw_refresh = request.cookies.get(REFRESH_COOKIE_NAME)
    if raw_refresh:
        sess = (
            db.query(UserSession)
            .filter(UserSession.refresh_token_hash == _hash_token(raw_refresh), UserSession.revoked_at.is_(None))
            .first()
        )
        if sess:
            sess.revoked_at = datetime.now(timezone.utc)
            db.commit()
    clear_refresh_cookie(response, request)
    return {"message": "Signed out cleanly"}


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
