import re
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional
import bcrypt
import jwt
from sqlalchemy.orm import Session
from app.core.config import get_settings
from app.core.errors import AppError

# Precomputed valid bcrypt (cost 12) dummy hash for constant-time unknown-user checks
DUMMY_PASSWORD_HASH = bcrypt.hashpw(b"placeiq-dummy-constant-timing", bcrypt.gensalt(rounds=12)).decode("utf-8")

EMAIL_REGEX = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")
MAX_PASSWORD_HISTORY = 2
PASSWORD_REUSE_MESSAGE = "You cannot reuse your last 2 passwords. Please choose a different password."


def normalize_and_validate_gmail(raw_email: str) -> str:
    """Trim, lowercase, validate format, and enforce ALLOWED_EMAIL_DOMAINS (gmail.com)."""
    settings = get_settings()
    email = (raw_email or "").strip().lower()
    if not email or not EMAIL_REGEX.match(email):
        raise AppError(400, "INVALID_EMAIL", "Please enter a valid Gmail address.")
    domain = email.rsplit("@", 1)[1]
    if domain not in settings.allowed_email_domains_list:
        allowed = ", ".join(settings.allowed_email_domains_list)
        raise AppError(400, "EMAIL_DOMAIN_NOT_ALLOWED", f"Only {allowed} email addresses are allowed.")
    return email


def validate_password_policy(
    password: str,
    *,
    role: str = "STUDENT",
    name: str = "",
    email: str = "",
    roll_no: str = "",
) -> None:
    """
    Enforce password policy uniformly across registration, password change, and password reset:
    - Minimum 8 characters, maximum 64 characters
    - At least 1 uppercase letter (A-Z)
    - At least 1 lowercase letter (a-z)
    - At least 1 number (0-9)
    - Special characters are OPTIONAL
    - Spaces are not allowed
    - Must not contain the user's email address
    """
    _ = (role, name, roll_no)

    if not password or len(password) < 8:
        raise AppError(
            400,
            "WEAK_PASSWORD",
            "Password must be at least 8 characters long.",
        )
    if len(password) > 64:
        raise AppError(400, "WEAK_PASSWORD", "Password must be at most 64 characters long.")
    if any(ch.isspace() for ch in password):
        raise AppError(400, "WEAK_PASSWORD", "Password must not contain spaces.")
    if not re.search(r"[A-Z]", password):
        raise AppError(400, "WEAK_PASSWORD", "Password must include at least one uppercase letter (A-Z).")
    if not re.search(r"[a-z]", password):
        raise AppError(400, "WEAK_PASSWORD", "Password must include at least one lowercase letter (a-z).")
    if not re.search(r"[0-9]", password):
        raise AppError(400, "WEAK_PASSWORD", "Password must include at least one number (0-9).")

    pw_lower = password.lower()
    clean_email = (email or "").strip().lower()
    if clean_email:
        if clean_email in pw_lower:
            raise AppError(400, "WEAK_PASSWORD", "Password must not contain your email address.")
        local = clean_email.split("@", 1)[0].strip() if "@" in clean_email else ""
        if len(local) >= 3 and local in pw_lower:
            raise AppError(400, "WEAK_PASSWORD", "Password must not contain your email address.")


def ensure_password_not_reused(db: Session, user: Any, new_password: str) -> None:
    """Reject new_password if it matches either of the user's last 2 password hashes."""
    from app.models.user import PasswordHistory

    rows = (
        db.query(PasswordHistory)
        .filter(PasswordHistory.user_id == user.id)
        .order_by(PasswordHistory.created_at.desc(), PasswordHistory.id.desc())
        .limit(MAX_PASSWORD_HISTORY)
        .all()
    )
    hashes_to_check: List[str] = [r.password_hash for r in rows]

    # Backward compatibility for existing accounts created before password_history existed
    current_hash = getattr(user, "password_hash", "") or ""
    if len(hashes_to_check) < MAX_PASSWORD_HISTORY and current_hash.startswith("$2"):
        if current_hash not in hashes_to_check:
            hashes_to_check.append(current_hash)

    for prev_hash in hashes_to_check[:MAX_PASSWORD_HISTORY]:
        if verify_password(new_password, prev_hash):
            raise AppError(400, "PASSWORD_REUSED", PASSWORD_REUSE_MESSAGE)


def record_password_history(db: Session, user: Any, new_password_hash: str) -> None:
    """Append the latest password hash and retain only the 2 most recent hashes."""
    from app.models.user import PasswordHistory

    existing = (
        db.query(PasswordHistory)
        .filter(PasswordHistory.user_id == user.id)
        .order_by(PasswordHistory.created_at.desc(), PasswordHistory.id.desc())
        .all()
    )
    # Seed prior password hash for pre-migration accounts on their first change/reset
    current_hash = getattr(user, "password_hash", "") or ""
    if not existing and current_hash.startswith("$2") and current_hash != new_password_hash:
        db.add(PasswordHistory(user_id=user.id, password_hash=current_hash))
        db.flush()

    db.add(PasswordHistory(user_id=user.id, password_hash=new_password_hash))
    db.flush()

    all_rows = (
        db.query(PasswordHistory)
        .filter(PasswordHistory.user_id == user.id)
        .order_by(PasswordHistory.created_at.desc(), PasswordHistory.id.desc())
        .all()
    )
    for stale in all_rows[MAX_PASSWORD_HISTORY:]:
        db.delete(stale)


def reset_password_history(db: Session, user: Any, new_password_hash: str = "") -> None:
    """Clear password history for a user and optionally record their initial hash."""
    from app.models.user import PasswordHistory

    db.query(PasswordHistory).filter(PasswordHistory.user_id == user.id).delete()
    if new_password_hash:
        db.add(PasswordHistory(user_id=user.id, password_hash=new_password_hash))
        db.flush()


def hash_password(password: str) -> str:
    salt = bcrypt.gensalt(rounds=12)
    return bcrypt.hashpw(password.encode("utf-8"), salt).decode("utf-8")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    try:
        return bcrypt.checkpw(plain_password.encode("utf-8"), hashed_password.encode("utf-8"))
    except Exception:
        return False


def create_access_token(
    subject: str,
    role: str,
    extra: Optional[Dict[str, Any]] = None,
    token_version: int = 1,
    session_id: Optional[int] = None,
) -> str:
    settings = get_settings()
    now = datetime.now(timezone.utc)
    ttl_min = (
        settings.ADMIN_ACCESS_TOKEN_EXPIRE_MINUTES
        if role.upper() == "ADMIN"
        else settings.ACCESS_TOKEN_EXPIRE_MINUTES
    )
    expire = now + timedelta(minutes=ttl_min)
    payload: Dict[str, Any] = {
        "sub": subject,
        "role": role.upper(),
        "type": "access",
        "tv": token_version,
        "iat": int(now.timestamp()),
        "exp": int(expire.timestamp()),
    }
    if session_id is not None:
        payload["sid"] = session_id
    if extra:
        payload.update(extra)
    return jwt.encode(payload, settings.jwt_secret, algorithm=settings.JWT_ALGORITHM)


def create_refresh_token(
    subject: str,
    role: str,
    token_version: int = 1,
    session_id: Optional[int] = None,
) -> str:
    settings = get_settings()
    now = datetime.now(timezone.utc)
    expire = now + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)
    payload: Dict[str, Any] = {
        "sub": subject,
        "role": role.upper(),
        "type": "refresh",
        "tv": token_version,
        "iat": int(now.timestamp()),
        "exp": int(expire.timestamp()),
    }
    if session_id is not None:
        payload["sid"] = session_id
    return jwt.encode(payload, settings.jwt_secret, algorithm=settings.JWT_ALGORITHM)


def create_voice_session_token(
    subject: str,
    role: str,
    jti: str,
    language: str = "auto",
    token_version: int = 1,
    ttl_seconds: int = 300,
) -> str:
    settings = get_settings()
    now = datetime.now(timezone.utc)
    expire = now + timedelta(seconds=ttl_seconds)
    payload: Dict[str, Any] = {
        "sub": subject,
        "role": role.upper(),
        "type": "voice_live",
        "jti": jti,
        "lang": language,
        "tv": token_version,
        "iat": int(now.timestamp()),
        "exp": int(expire.timestamp()),
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm=settings.JWT_ALGORITHM)


def decode_token(token: str) -> Dict[str, Any]:
    settings = get_settings()
    return jwt.decode(token, settings.jwt_secret, algorithms=[settings.JWT_ALGORITHM])
