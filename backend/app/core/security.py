import re
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Optional
import bcrypt
import jwt
from app.core.common_passwords import get_common_passwords
from app.core.config import get_settings
from app.core.errors import AppError

# Precomputed valid bcrypt (cost 12) dummy hash for constant-time unknown-user checks
DUMMY_PASSWORD_HASH = bcrypt.hashpw(b"placeiq-dummy-constant-timing", bcrypt.gensalt(rounds=12)).decode("utf-8")

EMAIL_REGEX = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")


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
    Enforce password complexity & anti-dictionary policy:
    - Min 10 chars (ADMIN: 12)
    - Uppercase, lowercase, digit, special character
    - No whitespace/spaces
    - Must not contain user name tokens, email username, or roll_no
    - Must not be in top-10,000 common-password blocklist
    """
    role_upper = (role or "STUDENT").strip().upper()
    min_len = 12 if role_upper == "ADMIN" else 10

    if not password or len(password) < min_len:
        raise AppError(
            400,
            "WEAK_PASSWORD",
            f"Password must be at least {min_len} characters long.",
        )
    if len(password) > 128:
        raise AppError(400, "WEAK_PASSWORD", "Password must be at most 128 characters long.")
    if any(ch.isspace() for ch in password):
        raise AppError(400, "WEAK_PASSWORD", "Password must not contain spaces.")
    if not re.search(r"[A-Z]", password):
        raise AppError(400, "WEAK_PASSWORD", "Password must include at least one uppercase letter.")
    if not re.search(r"[a-z]", password):
        raise AppError(400, "WEAK_PASSWORD", "Password must include at least one lowercase letter.")
    if not re.search(r"[0-9]", password):
        raise AppError(400, "WEAK_PASSWORD", "Password must include at least one number.")
    if not re.search(r"[^A-Za-z0-9\s]", password):
        raise AppError(400, "WEAK_PASSWORD", "Password must include at least one special character.")

    pw_lower = password.lower()

    # Check user's name parts, email local part, and roll number
    if name:
        for tok in re.split(r"[^a-zA-Z0-9]+", name):
            if len(tok) >= 3 and tok.lower() in pw_lower:
                raise AppError(400, "WEAK_PASSWORD", "Password must not contain your name.")
    if email and "@" in email:
        local = email.split("@", 1)[0].strip().lower()
        if len(local) >= 3 and local in pw_lower:
            raise AppError(400, "WEAK_PASSWORD", "Password must not contain your email username.")
    if roll_no and len(roll_no.strip()) >= 2 and roll_no.strip().lower() in pw_lower:
        raise AppError(400, "WEAK_PASSWORD", "Password must not contain your roll number.")

    if pw_lower in get_common_passwords():
        raise AppError(400, "WEAK_PASSWORD", "This password is too common. Please choose a stronger one.")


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


def decode_token(token: str) -> Dict[str, Any]:
    settings = get_settings()
    return jwt.decode(token, settings.jwt_secret, algorithms=[settings.JWT_ALGORITHM])
