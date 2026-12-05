from typing import Callable
from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
import jwt
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.errors import AppError
from app.core.security import decode_token
from app.models.user import User

bearer_scheme = HTTPBearer(auto_error=False)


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
    if not user or not user.is_active:
        raise AppError(401, "USER_INACTIVE", "User account not found or deactivated")
    if payload.get("tv") is not None and int(payload.get("tv")) != int(user.token_version):
        raise AppError(401, "TOKEN_REVOKED", "Session expired. Please sign in again.")
    return user


def require_roles(*roles: str) -> Callable:
    def dependency(current_user: User = Depends(get_current_user)) -> User:
        if current_user.role not in roles:
            raise AppError(
                403,
                "FORBIDDEN",
                f"Role '{current_user.role}' is not permitted to access this resource",
                {"required_roles": list(roles)},
            )
        return current_user

    return dependency
