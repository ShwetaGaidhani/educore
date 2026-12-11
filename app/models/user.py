"""User ORM model and role enumeration."""

import enum
from datetime import datetime
from typing import TYPE_CHECKING, Optional

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Enum,
    ForeignKey,
    Integer,
    String,
    TIMESTAMP,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.models.student import Student


class UserRole(str, enum.Enum):
    """Supported RBAC user roles."""

    ADMIN = "admin"
    STUDENT = "student"


class User(Base):
    """Represents an authenticated user account with role-based permissions."""

    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint(
            "(role = 'admin' AND student_id IS NULL) OR (role = 'student')",
            name="role_student_link_consistency",
        ),
        {"mysql_engine": "InnoDB", "mysql_charset": "utf8mb4"},
    )

    user_id: Mapped[int] = mapped_column(
        Integer, primary_key=True, autoincrement=True
    )
    username: Mapped[str] = mapped_column(
        String(50), nullable=False, unique=True
    )
    email: Mapped[str] = mapped_column(
        String(255), nullable=False, unique=True
    )
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[UserRole] = mapped_column(
        Enum(
            UserRole,
            values_callable=lambda enum_cls: [item.value for item in enum_cls],
            name="user_role_enum",
        ),
        nullable=False,
    )
    student_id: Mapped[Optional[int]] = mapped_column(
        Integer,
        ForeignKey(
            "students.student_id",
            onupdate="CASCADE",
            ondelete="CASCADE",
        ),
        nullable=True,
        unique=True,
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("1")
    )
    created_at: Mapped[datetime] = mapped_column(
        TIMESTAMP, nullable=False, server_default=func.current_timestamp()
    )

    student: Mapped[Optional["Student"]] = relationship(
        "Student",
        back_populates="user",
    )

    def __repr__(self) -> str:
        return (
            f"User(user_id={self.user_id!r}, "
            f"username={self.username!r}, "
            f"role={self.role.value!r}, is_active={self.is_active!r})"
        )
