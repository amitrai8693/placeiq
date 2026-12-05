from datetime import datetime
from typing import Optional
from pydantic import BaseModel, EmailStr, Field


class RegisterRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=150)
    email: EmailStr
    password: str = Field(..., min_length=8, max_length=128)
    role: str = Field(default="student")
    roll_no: Optional[str] = Field(default=None, max_length=64)
    branch: Optional[str] = Field(default="MCA", max_length=32)
    passout_year: Optional[int] = Field(default=2028, ge=2020, le=2035)
    batch_division: Optional[str] = Field(default="A", max_length=4)


class RegisterResponse(BaseModel):
    message: str
    email: str


class LoginRequest(BaseModel):
    email: Optional[EmailStr] = None
    roll_no: Optional[str] = None
    password: str = Field(..., min_length=1, max_length=128)
    trust_device: bool = False


class VerifyLoginOtpRequest(BaseModel):
    otp_session_id: str = Field(..., min_length=8, max_length=128)
    otp: str = Field(..., min_length=4, max_length=12)
    trust_device: bool = False
    device_label: Optional[str] = Field(default=None, max_length=120)


class ResendOtpRequest(BaseModel):
    otp_session_id: str = Field(..., min_length=8, max_length=128)


class ForgotPasswordRequest(BaseModel):
    email: EmailStr


class ResetPasswordRequest(BaseModel):
    email: EmailStr
    otp: str = Field(..., min_length=4, max_length=12)
    new_password: str = Field(..., min_length=8, max_length=128)


class RefreshRequest(BaseModel):
    refresh_token: Optional[str] = None


class UserOut(BaseModel):
    id: int
    name: str
    email: Optional[str] = None
    role: str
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
