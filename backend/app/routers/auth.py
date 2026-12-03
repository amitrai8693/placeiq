from datetime import datetime, timezone
from fastapi import APIRouter, Depends
import jwt
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import get_current_user
from app.core.errors import AppError
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    verify_password,
)
from app.models.platform import EmailLog, Notification
from app.models.student import Student
from app.models.user import User
from app.schemas.auth import (
    AuthResponse,
    ForgotPasswordRequest,
    LoginRequest,
    RefreshRequest,
    RegisterRequest,
    UserOut,
)

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", response_model=AuthResponse, status_code=201)
def register(payload: RegisterRequest, db: Session = Depends(get_db)):
    if payload.role != "student":
        raise AppError(403, "FORBIDDEN", "Self-registration is restricted to students")

    existing = db.query(User).filter(User.email == payload.email.lower()).first()
    if existing:
        raise AppError(409, "EMAIL_EXISTS", "An account with this email already exists")

    roll_no = payload.roll_no or f"PIQ{int(datetime.now(timezone.utc).timestamp())}"
    if db.query(Student).filter(Student.roll_no == roll_no).first():
        raise AppError(409, "ROLL_EXISTS", "Roll number is already registered")

    user = User(
        name=payload.name.strip(),
        email=payload.email.lower(),
        password_hash=hash_password(payload.password),
        role="student",
        is_active=True,
    )
    db.add(user)
    db.flush()

    student = Student(
        user_id=user.id,
        roll_no=roll_no,
        branch=(payload.branch or "CSE").upper(),
        batch=payload.batch or 2026,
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
            body="Complete your academic profile, skills, and projects to unlock AI placement predictions.",
            type="welcome",
        )
    )
    db.commit()
    db.refresh(user)

    return AuthResponse(
        access_token=create_access_token(str(user.id), user.role),
        refresh_token=create_refresh_token(str(user.id), user.role),
        user=UserOut.model_validate(user),
    )


@router.post("/login", response_model=AuthResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == payload.email.lower()).first()
    if not user or not verify_password(payload.password, user.password_hash):
        raise AppError(401, "INVALID_CREDENTIALS", "Invalid email or password")
    if not user.is_active:
        raise AppError(403, "ACCOUNT_DISABLED", "Account is deactivated")

    return AuthResponse(
        access_token=create_access_token(str(user.id), user.role),
        refresh_token=create_refresh_token(str(user.id), user.role),
        user=UserOut.model_validate(user),
    )


@router.post("/refresh", response_model=AuthResponse)
def refresh_token(payload: RefreshRequest, db: Session = Depends(get_db)):
    try:
        decoded = decode_token(payload.refresh_token)
        if decoded.get("type") != "refresh":
            raise AppError(401, "INVALID_TOKEN", "Refresh token required")
        user_id = int(decoded["sub"])
    except jwt.ExpiredSignatureError:
        raise AppError(401, "TOKEN_EXPIRED", "Refresh token expired")
    except Exception:
        raise AppError(401, "INVALID_TOKEN", "Invalid refresh token")

    user = db.query(User).filter(User.id == user_id).first()
    if not user or not user.is_active:
        raise AppError(401, "USER_INACTIVE", "User not found or inactive")

    return AuthResponse(
        access_token=create_access_token(str(user.id), user.role),
        refresh_token=create_refresh_token(str(user.id), user.role),
        user=UserOut.model_validate(user),
    )


@router.post("/logout")
def logout():
    return {"message": "Logged out successfully"}


@router.post("/forgot-password")
def forgot_password(payload: ForgotPasswordRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == payload.email.lower()).first()
    if user:
        db.add(
            EmailLog(
                to_email=user.email,
                subject="PlaceIQ Password Reset Request",
                body=f"Mock password reset link generated for {user.email}. Token: mock-reset-{user.id}",
            )
        )
        db.commit()
    return {
        "message": f"Mock password reset email dispatched for {payload.email} (logged in EmailLog)."
    }


@router.get("/me", response_model=UserOut)
def get_me(current_user: User = Depends(get_current_user)):
    return UserOut.model_validate(current_user)
