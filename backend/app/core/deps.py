from datetime import datetime, timedelta, timezone
from typing import Callable
from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
import jwt
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.core.errors import AppError
from app.core.security import decode_token
from app.models.user import User, UserSession

bearer_scheme = HTTPBearer(auto_error=False)


def _ensure_utc(dt: datetime) -> datetime:
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=timezone.utc)


def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    if not credentials:
        raise AppError(401, "UNAUTHORIZED", "Authentication credentials missing")
    try:
        payload = decode_token(credentials.credentials)
        if payload.get("type") != "access":
            raise AppError(401, "INVALID_TOKEN", "Access token required")
        user_id = int(payload["sub"])
    except jwt.ExpiredSignatureError:
        raise AppError(401, "TOKEN_EXPIRED", "Access token has expired")
    except Exception:
        raise AppError(401, "INVALID_TOKEN", "Invalid authentication token")

    user = db.query(User).filter(User.id == user_id).first()
    if not user or not user.is_active or user.status != "ACTIVE":
        raise AppError(401, "USER_INACTIVE", "User account not found or disabled")

    now = datetime.now(timezone.utc)
    if user.locked_until and _ensure_utc(user.locked_until) > now:
        raise AppError(401, "ACCOUNT_LOCKED", "Account temporarily locked")

    if payload.get("tv") is not None and int(payload.get("tv")) != int(user.token_version):
        raise AppError(401, "TOKEN_REVOKED", "Session expired. Please sign in again.")

    sid = payload.get("sid")
    if sid is not None:
        sess = db.query(UserSession).filter(UserSession.id == int(sid), UserSession.user_id == user.id).first()
        if not sess or sess.revoked_at is not None or _ensure_utc(sess.expires_at) <= now:
            raise AppError(401, "SESSION_REVOKED", "Session has been logged out.")
        # Admin idle timeout (30 minutes)
        if user.role == "ADMIN":
            settings = get_settings()
            last_act = _ensure_utc(sess.last_activity_at)
            if (now - last_act) > timedelta(minutes=settings.ADMIN_IDLE_TIMEOUT_MINUTES):
                sess.revoked_at = now
                db.commit()
                raise AppError(401, "ADMIN_IDLE_TIMEOUT", "Admin session timed out due to inactivity.")
        sess.last_activity_at = now
        db.commit()

    return user


def require_roles(*roles: str) -> Callable:
    allowed = {r.upper() for r in roles}

    def dependency(current_user: User = Depends(get_current_user)) -> User:
        if current_user.role.upper() not in allowed:
            raise AppError(
                403,
                "FORBIDDEN",
                f"Role '{current_user.role}' is not permitted to access this resource",
                {"required_roles": sorted(allowed)},
            )
        return current_user

    return dependency
