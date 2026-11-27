from pydantic import BaseModel, EmailStr, Field, field_validator
from typing import Optional


class LoginSchema(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=1)  # Don't enforce length here to avoid leaking info, but ensure presence
    totp_code: Optional[str] = None


class SignupSchema(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=8)
    display_name: Optional[str] = Field(None, min_length=2, max_length=50)


class ProfileSchema(BaseModel):
    display_name: str = Field(..., min_length=2, max_length=50)

    @field_validator('display_name', mode='before')
    @classmethod
    def tidy_name(cls, name):
        return ' '.join(name.split()) if isinstance(name, str) else name


class ForgotPasswordSchema(BaseModel):
    email: EmailStr


class ResetPasswordSchema(BaseModel):
    access_token: str = Field(..., min_length=10)
    password: str = Field(..., min_length=8, max_length=72)


class MFASchema(BaseModel):
    totp_code: str = Field(..., min_length=6, max_length=14)  # Covers recovery codes too


class GoogleAuthSchema(BaseModel):
    access_token: str = Field(..., min_length=10)
