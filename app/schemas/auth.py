"""Pydantic schemas for authentication, registration, and user profiles."""

import re
from datetime import date, datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator, model_validator

from app.models.user import UserRole
from app.schemas.student import (
    StudentResponse,
    validate_dob_policy,
    validate_full_name_policy,
    validate_phone_policy,
)

USERNAME_REGEX = re.compile(r"^[a-zA-Z0-9_.-]{3,50}$")


def validate_password_strength(password: str) -> str:
    """Enforce minimum password complexity policy."""
    if len(password) < 8:
        raise ValueError("Password must be at least 8 characters long.")
    if not any(ch.isalpha() for ch in password) or not any(ch.isdigit() for ch in password):
        raise ValueError("Password must contain at least one letter and one digit.")
    return password


class RegisterRequest(BaseModel):
    """Self-registration payload for creating a student account and profile."""

    username: str = Field(..., min_length=3, max_length=50, examples=["priya.nair"])
    email: EmailStr = Field(..., examples=["priya.nair@educore.example.com"])
    password: str = Field(..., min_length=8, max_length=128, examples=["SecurePass123!"])
    full_name: str = Field(..., min_length=2, max_length=150, examples=["Priya Nair"])
    phone: str = Field(..., min_length=10, max_length=20, examples=["+919876543211"])
    course_id: int = Field(..., gt=0, examples=[1])
    date_of_birth: Optional[date] = Field(default=None, examples=["2001-09-20"])
    address: Optional[str] = Field(default=None, max_length=500, examples=["MG Road, Bengaluru"])
    role: UserRole = Field(
        default=UserRole.STUDENT,
        description="Account role. Public registration is strictly limited to 'student'.",
    )

    @field_validator("username")
    @classmethod
    def check_username(cls, value: str) -> str:
        cleaned = value.strip()
        if not USERNAME_REGEX.match(cleaned):
            raise ValueError(
                "Username must be 3-50 characters and contain only letters, digits, '.', '_', or '-'."
            )
        return cleaned.lower()

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: EmailStr) -> str:
        return str(value).strip().lower()

    @field_validator("password")
    @classmethod
    def check_password(cls, value: str) -> str:
        return validate_password_strength(value)

    @field_validator("full_name")
    @classmethod
    def check_full_name(cls, value: str) -> str:
        return validate_full_name_policy(value)

    @field_validator("phone")
    @classmethod
    def check_phone(cls, value: str) -> str:
        return validate_phone_policy(value)

    @field_validator("date_of_birth")
    @classmethod
    def check_dob(cls, value: Optional[date]) -> Optional[date]:
        return validate_dob_policy(value)


class LoginRequest(BaseModel):
    """Login request accepting either username or email with password."""

    username: Optional[str] = Field(
        default=None,
        description="Username or email address.",
        examples=["admin"],
    )
    email: Optional[EmailStr] = Field(
        default=None,
        description="Optional email alias if username is not provided.",
        examples=["admin@educore.example.com"],
    )
    password: str = Field(..., min_length=1, max_length=128, examples=["AdminPass123!"])

    @model_validator(mode="after")
    def require_identifier(self) -> "LoginRequest":
        if not (self.username and self.username.strip()) and not self.email:
            raise ValueError("Either 'username' or 'email' must be provided.")
        return self

    @property
    def identifier(self) -> str:
        if self.username and self.username.strip():
            return self.username.strip().lower()
        return str(self.email).strip().lower()


class UserResponse(BaseModel):
    """Safe user profile schema (never exposes password_hash)."""

    model_config = ConfigDict(from_attributes=True)

    user_id: int
    username: str
    email: str
    role: UserRole
    student_id: Optional[int] = None
    is_active: bool
    created_at: datetime
    student: Optional[StudentResponse] = None


class TokenResponse(BaseModel):
    """JWT access token response."""

    access_token: str
    token_type: str = "bearer"
    expires_in: int
    user: UserResponse
