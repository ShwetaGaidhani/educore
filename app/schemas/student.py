"""Pydantic schemas for Student management and validation."""

import re
from datetime import date, datetime
from enum import Enum
from typing import Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.schemas.course import CourseSummary

FULL_NAME_REGEX = re.compile(r"^[A-Za-z][A-Za-z\s'.-]{1,149}$")
PHONE_POLICY_REGEX = re.compile(r"^\+?[1-9]\d{9,14}$")


def validate_full_name_policy(value: str) -> str:
    """Enforce allowed characters and non-blank full names."""
    cleaned = " ".join(value.split())
    if len(cleaned) < 2 or not FULL_NAME_REGEX.match(cleaned):
        raise ValueError(
            "Full name must be 2-150 characters, start with a letter, and contain only letters, spaces, hyphens, apostrophes, or periods."
        )
    return cleaned


def validate_phone_policy(value: str) -> str:
    """Validate and normalize phone numbers (10-15 digits, optional leading '+')."""
    normalized = re.sub(r"[\s().-]+", "", value.strip())
    if not PHONE_POLICY_REGEX.match(normalized):
        raise ValueError(
            "Phone number must contain 10 to 15 digits (optional leading '+' country code, cannot start with 0)."
        )
    return normalized


def validate_dob_policy(value: Optional[date]) -> Optional[date]:
    """Ensure date of birth is realistic and strictly in the past."""
    if value is None:
        return None
    today = date.today()
    if value >= today:
        raise ValueError("Date of birth must be in the past.")
    if value < date(1900, 1, 1):
        raise ValueError("Date of birth cannot be earlier than 1900-01-01.")
    return value


class StudentSortField(str, Enum):
    """Allowed sort fields for student listing."""

    STUDENT_ID = "student_id"
    FULL_NAME = "full_name"
    EMAIL = "email"
    COURSE_ID = "course_id"
    CREATED_AT = "created_at"


class StudentCreate(BaseModel):
    """Payload for Admin to register a student with an assigned course."""

    full_name: str = Field(
        ...,
        min_length=2,
        max_length=150,
        examples=["Aarav Sharma"],
    )
    email: EmailStr = Field(..., examples=["aarav.sharma@educore.example.com"])
    phone: str = Field(
        ...,
        min_length=10,
        max_length=20,
        description="10 to 15 digits with optional leading '+'.",
        examples=["+919876543210"],
    )
    date_of_birth: Optional[date] = Field(default=None, examples=["2002-05-14"])
    address: Optional[str] = Field(
        default=None,
        max_length=500,
        examples=["42 Residency Road, Pune"],
    )
    course_id: int = Field(..., gt=0, examples=[1])

    # Optional user account credentials created atomically alongside the student
    username: Optional[str] = Field(
        default=None,
        min_length=3,
        max_length=50,
        pattern=r"^[a-zA-Z0-9_.-]+$",
        description="Optional username to create a student login account atomically.",
        examples=["aarav.sharma"],
    )
    password: Optional[str] = Field(
        default=None,
        min_length=8,
        max_length=128,
        description="Password required when username is provided.",
        examples=["StudentPass123!"],
    )

    @field_validator("full_name")
    @classmethod
    def check_full_name(cls, value: str) -> str:
        return validate_full_name_policy(value)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: EmailStr) -> str:
        return str(value).strip().lower()

    @field_validator("phone")
    @classmethod
    def check_phone(cls, value: str) -> str:
        return validate_phone_policy(value)

    @field_validator("date_of_birth")
    @classmethod
    def check_dob(cls, value: Optional[date]) -> Optional[date]:
        return validate_dob_policy(value)

    @field_validator("address")
    @classmethod
    def normalize_address(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned if cleaned else None


class StudentUpdate(BaseModel):
    """Payload to update a student's profile details (without requiring course change)."""

    full_name: Optional[str] = Field(default=None, min_length=2, max_length=150)
    email: Optional[EmailStr] = None
    phone: Optional[str] = Field(default=None, min_length=10, max_length=20)
    date_of_birth: Optional[date] = None
    address: Optional[str] = Field(default=None, max_length=500)

    @field_validator("full_name")
    @classmethod
    def check_full_name(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        return validate_full_name_policy(value)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: Optional[EmailStr]) -> Optional[str]:
        if value is None:
            return None
        return str(value).strip().lower()

    @field_validator("phone")
    @classmethod
    def check_phone(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        return validate_phone_policy(value)

    @field_validator("date_of_birth")
    @classmethod
    def check_dob(cls, value: Optional[date]) -> Optional[date]:
        return validate_dob_policy(value)


class StudentCourseReassign(BaseModel):
    """Payload to reassign a student to a different course."""

    course_id: int = Field(..., gt=0, examples=[2])


class StudentResponse(BaseModel):
    """Student representation joined with complete course details."""

    model_config = ConfigDict(from_attributes=True)

    student_id: int
    full_name: str
    email: str
    phone: str
    date_of_birth: Optional[date] = None
    address: Optional[str] = None
    course_id: int
    course: CourseSummary
    created_at: datetime
    updated_at: datetime
