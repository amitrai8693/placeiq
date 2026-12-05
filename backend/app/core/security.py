import re
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Optional
import bcrypt
import jwt
from app.core.config import get_settings
from app.core.errors import AppError

COMMON_PASSWORDS = {
    "password",
    "password1",
    "password123",
    "12345678",
    "123456789",
    "1234567890",
    "qwerty123",
    "qwertyui",
    "admin123",
    "student123",
    "welcome1",
    "letmein1",
    "pass1234",
    "passw0rd",
    "iloveyou1",
    "11111111",
    "00000000",
    "abc12345",
    "test1234",
}

# Precomputed dummy bcrypt hash used to keep unknown-email login timing constant
DUMMY_PASSWORD_HASH = "$2b$10$N9qo8uLOickgx2ZMRZoMyeIjZAgcfl7p92ldGxad68LJZdL17lhWy"


def validate_password_strength(password: str) -> None:
    """Enforce min 8 chars, uppercase + lowercase + digit, and reject common passwords."""
    if not password or len(password) < 8:
        raise AppError(400, "WEAK_PASSWORD", "Password must be at least 8 characters long.")
    if len(password) > 128:
        raise AppError(400, "WEAK_PASSWORD", "Password must be at most 128 characters long.")
    if not re.search(r"[A-Z]", password):
        raise AppError(400, "WEAK_PASSWORD", "Password must include at least one uppercase letter.")
    if not re.search(r"[a-z]", password):
        raise AppError(400, "WEAK_PASSWORD", "Password must include at least one lowercase letter.")
    if not re.search(r"[0-9]", password):
        raise AppError(400, "WEAK_PASSWORD", "Password must include at least one number.")
    normalized = password.strip().lower()
    if normalized in COMMON_PASSWORDS:
        raise AppError(400, "WEAK_PASSWORD", "Please choose a stronger, less common password.")


def hash_password(password: str) -> str:
    salt = bcrypt.gensalt(rounds=10)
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
) -> str:
    settings = get_settings()
    now = datetime.now(timezone.utc)
    expire = now + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    payload: Dict[str, Any] = {
        "sub": subject,
        "role": role,
        "type": "access",
        "tv": token_version,
        "iat": int(now.timestamp()),
        "exp": int(expire.timestamp()),
    }
    if extra:
        payload.update(extra)
    return jwt.encode(payload, settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM)


def create_refresh_token(subject: str, role: str, token_version: int = 1) -> str:
    settings = get_settings()
    now = datetime.now(timezone.utc)
    expire = now + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)
    payload = {
        "sub": subject,
        "role": role,
        "type": "refresh",
        "tv": token_version,
        "iat": int(now.timestamp()),
        "exp": int(expire.timestamp()),
    }
    return jwt.encode(payload, settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM)


def decode_token(token: str) -> Dict[str, Any]:
    settings = get_settings()
    return jwt.decode(token, settings.JWT_SECRET_KEY, algorithms=[settings.JWT_ALGORITHM])
