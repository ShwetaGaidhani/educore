"""Pydantic schemas for Course management and enrollment statistics."""

import re
from datetime import datetime
from enum import Enum
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.course import DurationUnit

COURSE_CODE_REGEX = re.compile(r"^[A-Z0-9][A-Z0-9_-]{1,49}$")


class CourseSortField(str, Enum):
    """Allowed sort fields for course listing."""

    COURSE_ID = "course_id"
    COURSE_NAME = "course_name"
    COURSE_CODE = "course_code"
    COURSE_DURATION = "course_duration"
    CREATED_AT = "created_at"


class CourseBase(BaseModel):
    """Shared validation fields for Course payloads."""

    course_name: str = Field(
        ...,
        min_length=2,
        max_length=150,
        description="Human-readable name of the course.",
        examples=["Backend Engineering with FastAPI"],
    )
    course_code: str = Field(
        ...,
        min_length=2,
        max_length=50,
        description="Unique alphanumeric course identifier (uppercase, hyphens/underscores allowed).",
        examples=["CS-BE-101"],
    )
    course_duration: int = Field(
        ...,
        gt=0,
        le=120,
        description="Positive duration integer.",
        examples=[6],
    )
    duration_unit: DurationUnit = Field(
        ...,
        description="Duration unit: 'months' or 'weeks'.",
        examples=["months"],
    )
    description: Optional[str] = Field(
        default=None,
        max_length=2000,
        description="Optional course syllabus or overview.",
        examples=["Covers REST API design, MySQL, SQLAlchemy, and automated testing."],
    )

    @field_validator("course_name")
    @classmethod
    def validate_course_name(cls, value: str) -> str:
        cleaned = " ".join(value.split())
        if len(cleaned) < 2:
            raise ValueError("Course name cannot be empty or whitespace only.")
        return cleaned

    @field_validator("course_code")
    @classmethod
    def validate_course_code(cls, value: str) -> str:
        normalized = value.strip().upper()
        if not COURSE_CODE_REGEX.match(normalized):
            raise ValueError(
                "Course code must be 2-50 characters and contain only letters, digits, hyphens, or underscores."
            )
        return normalized

    @field_validator("description")
    @classmethod
    def normalize_description(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned if cleaned else None


class CourseCreate(CourseBase):
    """Payload to create a new course."""


class CourseUpdate(BaseModel):
    """Payload to update an existing course."""

    course_name: Optional[str] = Field(default=None, min_length=2, max_length=150)
    course_code: Optional[str] = Field(default=None, min_length=2, max_length=50)
    course_duration: Optional[int] = Field(default=None, gt=0, le=120)
    duration_unit: Optional[DurationUnit] = None
    description: Optional[str] = Field(default=None, max_length=2000)

    @field_validator("course_name")
    @classmethod
    def validate_course_name(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        cleaned = " ".join(value.split())
        if len(cleaned) < 2:
            raise ValueError("Course name cannot be empty or whitespace only.")
        return cleaned

    @field_validator("course_code")
    @classmethod
    def validate_course_code(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        normalized = value.strip().upper()
        if not COURSE_CODE_REGEX.match(normalized):
            raise ValueError(
                "Course code must be 2-50 characters and contain only letters, digits, hyphens, or underscores."
            )
        return normalized


class CourseSummary(BaseModel):
    """Compact course representation embedded inside student responses."""

    model_config = ConfigDict(from_attributes=True)

    course_id: int
    course_name: str
    course_code: str
    course_duration: int
    duration_unit: DurationUnit
    description: Optional[str] = None


class CourseResponse(CourseSummary):
    """Full course representation including enrollment count and timestamps."""

    enrolled_students_count: int = Field(default=0, ge=0)
    created_at: datetime
    updated_at: datetime


class EnrolledStudentSummary(BaseModel):
    """Student summary embedded inside course enrollment detail responses."""

    model_config = ConfigDict(from_attributes=True)

    student_id: int
    full_name: str
    email: str
    phone: str
    created_at: datetime


class CourseWithStudentsResponse(CourseResponse):
    """Course details along with its enrolled students."""

    students: List[EnrolledStudentSummary] = Field(default_factory=list)


class EnrollmentStatsItem(BaseModel):
    """Per-course enrollment count entry."""

    course_id: int
    course_code: str
    course_name: str
    enrolled_students_count: int


class EnrollmentStatsResponse(BaseModel):
    """Overall enrollment statistics across courses."""

    total_courses: int
    total_students: int
    courses: List[EnrollmentStatsItem]
