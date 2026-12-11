"""Course ORM model and duration unit enumeration."""

import enum
from datetime import datetime
from typing import TYPE_CHECKING, Optional

from sqlalchemy import CheckConstraint, Enum, Integer, String, Text, TIMESTAMP, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.models.student import Student


class DurationUnit(str, enum.Enum):
    """Supported units for course duration."""

    MONTHS = "months"
    WEEKS = "weeks"


class Course(Base):
    """Represents an academic or training course offered in EduCore."""

    __tablename__ = "courses"
    __table_args__ = (
        CheckConstraint("course_duration > 0", name="course_duration_positive"),
        {"mysql_engine": "InnoDB", "mysql_charset": "utf8mb4"},
    )

    course_id: Mapped[int] = mapped_column(
        Integer, primary_key=True, autoincrement=True
    )
    course_name: Mapped[str] = mapped_column(
        String(150), nullable=False, index=True
    )
    course_code: Mapped[str] = mapped_column(
        String(50), nullable=False, unique=True
    )
    course_duration: Mapped[int] = mapped_column(Integer, nullable=False)
    duration_unit: Mapped[DurationUnit] = mapped_column(
        Enum(
            DurationUnit,
            values_callable=lambda enum_cls: [item.value for item in enum_cls],
            name="duration_unit_enum",
        ),
        nullable=False,
    )
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        TIMESTAMP, nullable=False, server_default=func.current_timestamp()
    )
    updated_at: Mapped[datetime] = mapped_column(
        TIMESTAMP,
        nullable=False,
        server_default=func.current_timestamp(),
        onupdate=func.current_timestamp(),
    )

    students: Mapped[list["Student"]] = relationship(
        "Student",
        back_populates="course",
        passive_deletes=True,
    )

    def __repr__(self) -> str:
        return (
            f"Course(course_id={self.course_id!r}, "
            f"course_code={self.course_code!r}, "
            f"course_name={self.course_name!r})"
        )
