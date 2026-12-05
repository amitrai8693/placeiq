from datetime import datetime
from typing import Optional
from pydantic import BaseModel, EmailStr, Field


class StudentRegisterRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=150)
    roll_no: str = Field(..., min_length=1, max_length=32)
    batch: str = Field(..., min_length=1, max_length=4)
    email: str = Field(..., min_length=3, max_length=255)
    password: str = Field(..., min_length=1, max_length=128)
    confirm_password: str = Field(..., min_length=1, max_length=128)


class RegisterResponse(BaseModel):
    message: str


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=1, max_length=128)
    role: str = Field(default="STUDENT")  # STUDENT | TPO | ADMIN


class VerifyLoginOtpRequest(BaseModel):
    otp_session_id: str = Field(..., min_length=8, max_length=128)
    otp: str = Field(..., min_length=6, max_length=12)


class ResendOtpRequest(BaseModel):
    otp_session_id: str = Field(..., min_length=8, max_length=128)


class ForgotPasswordRequest(BaseModel):
    email: EmailStr


class ResetPasswordRequest(BaseModel):
    email: EmailStr
    otp: str = Field(..., min_length=6, max_length=12)
    new_password: str = Field(..., min_length=1, max_length=128)
    confirm_password: Optional[str] = Field(default=None, min_length=1, max_length=128)


class AcceptInviteRequest(BaseModel):
    token: str = Field(..., min_length=16, max_length=256)
    new_password: str = Field(..., min_length=1, max_length=128)
    confirm_password: Optional[str] = Field(default=None, min_length=1, max_length=128)


class RefreshRequest(BaseModel):
    refresh_token: Optional[str] = None


class UserOut(BaseModel):
    id: int
    name: str
    email: Optional[str] = None
    role: str
    status: str = "ACTIVE"
    is_active: bool
    is_email_verified: bool = False
    email_verified_at: Optional[datetime] = None

    model_config = {"from_attributes": True}


class LoginStep1Response(BaseModel):
    requires_otp: bool = True
    otp_session_id: Optional[str] = None
    masked_email: Optional[str] = None
    expires_in_seconds: int = 300
    cooldown_seconds: int = 60
    access_token: Optional[str] = None
    token_type: str = "bearer"
    user: Optional[UserOut] = None


class AuthResponse(BaseModel):
    access_token: str
    refresh_token: Optional[str] = None
    token_type: str = "bearer"
    user: UserOut
