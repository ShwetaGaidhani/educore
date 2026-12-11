"""Authentication service handling registration, login, and JWT issuance."""

from sqlalchemy import or_, select
from sqlalchemy.orm import Session, joinedload

from app.core.config import get_settings
from app.core.exceptions import AuthenticationError, ForbiddenError
from app.core.security import create_access_token, verify_password
from app.models.student import Student
from app.models.user import User, UserRole
from app.schemas.auth import (
    LoginRequest,
    RegisterRequest,
    TokenResponse,
    UserResponse,
)
from app.services.student_service import create_student_with_optional_user


def register_student_account(
    db: Session, payload: RegisterRequest
) -> UserResponse:
    """Register a student profile and user account atomically.

    Public registration is strictly limited to the 'student' role to prevent
    unauthorized privilege escalation.
    """
    if payload.role != UserRole.STUDENT:
        raise ForbiddenError(
            "Privilege escalation is not permitted. Public registration only supports the 'student' role."
        )

    _, user = create_student_with_optional_user(
        db,
        full_name=payload.full_name,
        email=payload.email,
        phone=payload.phone,
        course_id=payload.course_id,
        date_of_birth=payload.date_of_birth,
        address=payload.address,
        username=payload.username,
        password=payload.password,
    )
    assert user is not None

    loaded_user = db.scalar(
        select(User)
        .options(joinedload(User.student).joinedload(Student.course))
        .where(User.user_id == user.user_id)
    )
    return UserResponse.model_validate(loaded_user)


def authenticate_user(db: Session, payload: LoginRequest) -> TokenResponse:
    """Authenticate a user by username or email and return a signed JWT."""
    identifier = payload.identifier
    user = db.scalar(
        select(User)
        .options(joinedload(User.student).joinedload(Student.course))
        .where(or_(User.username == identifier, User.email == identifier))
    )

    if user is None or not verify_password(payload.password, user.password_hash):
        raise AuthenticationError("Invalid username/email or password.")

    if not user.is_active:
        raise ForbiddenError(
            "This user account is inactive. Please contact an administrator."
        )

    settings = get_settings()
    token = create_access_token(
        subject=user.username,
        role=user.role.value,
        user_id=user.user_id,
        student_id=user.student_id,
    )

    return TokenResponse(
        access_token=token,
        token_type="bearer",
        expires_in=settings.JWT_ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        user=UserResponse.model_validate(user),
    )


def get_user_profile(db: Session, user_id: int) -> UserResponse:
    """Return full profile for the currently authenticated user."""
    user = db.scalar(
        select(User)
        .options(joinedload(User.student).joinedload(Student.course))
        .where(User.user_id == user_id)
    )
    if user is None:
        raise AuthenticationError("Authenticated user account no longer exists.")
    return UserResponse.model_validate(user)
