import hashlib
import hmac
import os
import secrets
from datetime import datetime, timedelta, timezone
from typing import Optional, Tuple
from fastapi import BackgroundTasks
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import AppError
from app.models.platform import AuditLog
from app.models.user import OtpCode, SystemSetting, User
from app.services.email_service import (
    build_otp_email_template,
    create_email_log_entry,
    deliver_email_with_retries,
    get_email_provider,
)

RESEND_COOLDOWN_SECONDS = 60
ACCOUNT_LOCK_FAILURES = 10
ACCOUNT_LOCK_MINUTES = 15
ADMIN_OTP_LOCK_MINUTES = 30


def _ensure_utc(dt: Optional[datetime]) -> Optional[datetime]:
    if dt is None:
        return None
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=timezone.utc)


def get_runtime_security_limits(db: Session) -> dict:
    settings = get_settings()
    row = db.query(SystemSetting).filter(SystemSetting.id == 1).first()
    if row:
        return {
            "otp_expiry_minutes": row.otp_expiry_minutes,
            "admin_otp_expiry_minutes": row.admin_otp_expiry_minutes,
            "max_otps_per_email_per_hour": row.max_otps_per_email_per_hour,
            "max_otps_per_ip_per_day": row.max_otps_per_ip_per_day,
            "maintenance_mode": row.maintenance_mode,
        }
    return {
        "otp_expiry_minutes": settings.OTP_EXPIRY_MINUTES,
        "admin_otp_expiry_minutes": settings.ADMIN_OTP_EXPIRY_MINUTES,
        "max_otps_per_email_per_hour": 5,
        "max_otps_per_ip_per_day": 20,
        "maintenance_mode": False,
    }


def generate_otp_code() -> str:
    return f"{secrets.randbelow(1_000_000):06d}"


def hash_otp_code(user_id: int, purpose: str, code: str) -> str:
    settings = get_settings()
    secret = settings.OTP_HMAC_SECRET.encode("utf-8")
    msg = f"{user_id}:{purpose}:{code.strip()}".encode("utf-8")
    return hmac.new(secret, msg, hashlib.sha256).hexdigest()


def verify_otp_hash(user_id: int, purpose: str, code: str, expected_hash: str) -> bool:
    candidate = hash_otp_code(user_id, purpose, code)
    return hmac.compare_digest(candidate, expected_hash)


def is_user_locked(user: User, now: Optional[datetime] = None) -> bool:
    now = now or datetime.now(timezone.utc)
    locked_until = _ensure_utc(user.locked_until)
    if locked_until and locked_until > now:
        return True
    return False


def record_failed_security_attempt(db: Session, user: User, now: Optional[datetime] = None) -> None:
    now = now or datetime.now(timezone.utc)
    user.failed_login_count = (user.failed_login_count or 0) + 1
    if user.failed_login_count >= ACCOUNT_LOCK_FAILURES:
        user.locked_until = now + timedelta(minutes=ACCOUNT_LOCK_MINUTES)
        user.status = "LOCKED"


def reset_failed_security_attempts(user: User) -> None:
    user.failed_login_count = 0
    user.locked_until = None
    if user.status == "LOCKED":
        user.status = "ACTIVE"


def create_and_send_otp(
    db: Session,
    user: User,
    purpose: str,
    to_email: str,
    ip_address: str = "",
    user_agent: str = "",
    background_tasks: Optional[BackgroundTasks] = None,
    enforce_cooldown: bool = True,
) -> Tuple[OtpCode, int]:
    settings = get_settings()
    limits = get_runtime_security_limits(db)
    now = datetime.now(timezone.utc)

    # 1. Per-IP daily limit (default 20/day)
    if ip_address:
        day_ago = now - timedelta(hours=24)
        ip_cnt = (
            db.query(OtpCode)
            .filter(OtpCode.ip_address == ip_address, OtpCode.created_at >= day_ago)
            .count()
        )
        if ip_cnt >= limits["max_otps_per_ip_per_day"]:
            raise AppError(429, "RATE_LIMITED", "Too many verification code requests. Please try again later.")

    # 2. Per-email hourly limit (default 5/hour)
    hour_ago = now - timedelta(hours=1)
    email_cnt = (
        db.query(OtpCode)
        .filter(OtpCode.user_id == user.id, OtpCode.created_at >= hour_ago)
        .count()
    )
    if email_cnt >= limits["max_otps_per_email_per_hour"]:
        raise AppError(429, "RATE_LIMITED", "Too many verification codes sent recently. Please try again later.")

    # 3. 60-second resend cooldown for same user + purpose
    if enforce_cooldown:
        latest = (
            db.query(OtpCode)
            .filter(OtpCode.user_id == user.id, OtpCode.purpose == purpose)
            .order_by(OtpCode.id.desc())
            .first()
        )
        if latest:
            created = _ensure_utc(latest.created_at)
            elapsed = (now - created).total_seconds()
            if elapsed < RESEND_COOLDOWN_SECONDS:
                wait_sec = max(1, int(RESEND_COOLDOWN_SECONDS - elapsed))
                raise AppError(
                    429,
                    "RESEND_COOLDOWN",
                    f"Please wait {wait_sec}s before requesting a new code.",
                    {"retry_after": wait_sec},
                )

    # 4. Invalidate any older unconsumed active OTPs for same user + purpose
    active_olds = (
        db.query(OtpCode)
        .filter(
            OtpCode.user_id == user.id,
            OtpCode.purpose == purpose,
            OtpCode.consumed_at.is_(None),
        )
        .all()
    )
    for old in active_olds:
        old.consumed_at = now

    is_admin = user.role.upper() == "ADMIN"
    expiry_minutes = limits["admin_otp_expiry_minutes"] if is_admin else limits["otp_expiry_minutes"]
    max_attempts = 3 if is_admin else 5

    # 5. Generate new 6-digit code & store only HMAC-SHA256 hash
    code = generate_otp_code()
    session_id = secrets.token_urlsafe(24)
    otp_row = OtpCode(
        user_id=user.id,
        session_id=session_id,
        purpose=purpose,
        code_hash=hash_otp_code(user.id, purpose, code),
        expires_at=now + timedelta(minutes=expiry_minutes),
        attempts=0,
        max_attempts=max_attempts,
        ip_address=(ip_address or "")[:64],
        user_agent=(user_agent or "")[:255],
    )
    db.add(otp_row)

    rendered = build_otp_email_template(
        code=code,
        purpose=purpose,
        expiry_minutes=expiry_minutes,
        app_name=settings.APP_NAME,
    )
    log_entry = create_email_log_entry(db, to_email, rendered.subject, purpose)
    db.commit()
    db.refresh(otp_row)

    session_factory = None
    bind = db.get_bind()
    if bind is not None:
        from sqlalchemy.orm import sessionmaker
        session_factory = sessionmaker(autocommit=False, autoflush=False, bind=bind)

    prov = get_email_provider()
    kwargs = {
        "log_id": log_entry.id,
        "to_email": to_email,
        "subject": rendered.subject,
        "html_body": rendered.html_body,
        "text_body": rendered.text_body,
        "provider": prov,
    }
    if session_factory is not None:
        kwargs["session_factory"] = session_factory

    if background_tasks is not None and not (os.environ.get("VERCEL") or os.environ.get("VERCEL_ENV")):
        background_tasks.add_task(deliver_email_with_retries, **kwargs)
    else:
        deliver_email_with_retries(**kwargs)

    return otp_row, expiry_minutes * 60


def verify_otp_by_session(
    db: Session,
    session_id: str,
    purpose: str,
    code: str,
    ip_address: str = "",
) -> Tuple[OtpCode, User]:
    now = datetime.now(timezone.utc)
    otp_row = (
        db.query(OtpCode)
        .filter(OtpCode.session_id == session_id, OtpCode.purpose == purpose)
        .first()
    )
    if not otp_row:
        raise AppError(400, "INVALID_OTP", "Invalid or expired code.")

    user = db.query(User).filter(User.id == otp_row.user_id).first()
    if not user or not user.is_active or user.status == "DISABLED":
        raise AppError(400, "INVALID_OTP", "Invalid or expired code.")

    if is_user_locked(user, now):
        raise AppError(
            423,
            "ACCOUNT_LOCKED",
            "Account temporarily locked due to too many failed attempts. Please try again later.",
            {"locked": True},
        )

    if otp_row.consumed_at is not None:
        raise AppError(400, "OTP_USED", "Invalid or expired code.", {"expired": True})

    if otp_row.attempts >= otp_row.max_attempts:
        raise AppError(
            400,
            "OTP_LOCKED",
            "Invalid or expired code.",
            {"locked": True, "remaining_attempts": 0},
        )

    expires_at = _ensure_utc(otp_row.expires_at)
    if expires_at and now > expires_at:
        raise AppError(400, "OTP_EXPIRED", "Invalid or expired code.", {"expired": True})

    if not verify_otp_hash(user.id, purpose, code, otp_row.code_hash):
        otp_row.attempts += 1
        record_failed_security_attempt(db, user, now)
        if otp_row.attempts >= otp_row.max_attempts:
            # Admin OTP: 3 wrong attempts -> 30-minute account lock
            if user.role.upper() == "ADMIN":
                user.locked_until = now + timedelta(minutes=ADMIN_OTP_LOCK_MINUTES)
                user.status = "LOCKED"
            db.add(
                AuditLog(
                    actor_user_id=user.id,
                    action="OTP_LOCKED",
                    target_type="otp_codes",
                    target_id=str(otp_row.id),
                    ip_address=ip_address[:64],
                    details={"purpose": purpose, "attempts": otp_row.attempts},
                )
            )
        db.commit()
        remaining = max(0, otp_row.max_attempts - otp_row.attempts)
        raise AppError(
            400,
            "OTP_LOCKED" if remaining == 0 else "INVALID_OTP",
            "Invalid or expired code.",
            {"remaining_attempts": remaining, "locked": remaining == 0},
        )

    otp_row.consumed_at = now
    reset_failed_security_attempts(user)
    db.commit()
    return otp_row, user


def verify_latest_otp_for_user(
    db: Session,
    user: User,
    purpose: str,
    code: str,
    ip_address: str = "",
    consume: bool = True,
) -> OtpCode:
    now = datetime.now(timezone.utc)
    if is_user_locked(user, now):
        raise AppError(
            423,
            "ACCOUNT_LOCKED",
            "Account temporarily locked due to too many failed attempts. Try again later.",
        )

    otp_row = (
        db.query(OtpCode)
        .filter(
            OtpCode.user_id == user.id,
            OtpCode.purpose == purpose,
            OtpCode.consumed_at.is_(None),
        )
        .order_by(OtpCode.id.desc())
        .first()
    )
    if not otp_row:
        raise AppError(400, "INVALID_OTP", "Invalid or expired code.")

    if otp_row.attempts >= otp_row.max_attempts:
        raise AppError(400, "INVALID_OTP", "Invalid or expired code.")

    expires_at = _ensure_utc(otp_row.expires_at)
    if expires_at and now > expires_at:
        raise AppError(400, "INVALID_OTP", "Invalid or expired code.")

    if not verify_otp_hash(user.id, purpose, code, otp_row.code_hash):
        otp_row.attempts += 1
        record_failed_security_attempt(db, user, now)
        if otp_row.attempts >= otp_row.max_attempts:
            if user.role.upper() == "ADMIN":
                user.locked_until = now + timedelta(minutes=ADMIN_OTP_LOCK_MINUTES)
                user.status = "LOCKED"
            db.add(
                AuditLog(
                    actor_user_id=user.id,
                    action="OTP_LOCKED",
                    target_type="otp_codes",
                    target_id=str(otp_row.id),
                    ip_address=ip_address[:64],
                    details={"purpose": purpose, "attempts": otp_row.attempts},
                )
            )
        db.commit()
        raise AppError(400, "INVALID_OTP", "Invalid or expired code.")

    if consume:
        otp_row.consumed_at = now
    reset_failed_security_attempts(user)
    db.commit()
    return otp_row


def cleanup_old_otps(db: Session) -> int:
    """Delete expired or consumed OTPs older than 24 hours."""
    now = datetime.now(timezone.utc)
    cutoff = now - timedelta(hours=24)
    rows = (
        db.query(OtpCode)
        .filter(
            OtpCode.created_at < cutoff,
            ((OtpCode.consumed_at.is_not(None)) | (OtpCode.expires_at < now)),
        )
        .all()
    )
    count = len(rows)
    for r in rows:
        db.delete(r)
    if count:
        db.commit()
    return count
