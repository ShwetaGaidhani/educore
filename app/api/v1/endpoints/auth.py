"""Authentication and user profile API endpoints."""

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.db.session import get_db
from app.models.user import User
from app.schemas.auth import (
    LoginRequest,
    RegisterRequest,
    TokenResponse,
    UserResponse,
)
from app.services import auth_service

router = APIRouter(prefix="/auth", tags=["Authentication"])

COMMON_AUTH_ERRORS = {
    401: {"description": "Invalid credentials or missing/expired JWT token"},
    403: {"description": "Forbidden (inactive account or privilege escalation attempt)"},
    422: {"description": "Request validation error"},
}


@router.post(
    "/register",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a new student account",
    description=(
        "Atomically creates a student record linked to an existing course and an active "
        "student user account. Public registration is strictly restricted to the 'student' role; "
        "attempting to register with 'admin' privileges returns HTTP 403."
    ),
    responses={
        201: {"description": "Student account created successfully"},
        403: {"description": "Privilege escalation attempt rejected"},
        404: {"description": "Assigned course_id does not exist"},
        409: {"description": "Email or username already registered"},
        422: {"description": "Validation error in registration fields"},
    },
)
def register(
    payload: RegisterRequest,
    db: Session = Depends(get_db),
) -> UserResponse:
    """Register a student user account and student profile in one transaction."""
    return auth_service.register_student_account(db, payload)


@router.post(
    "/login",
    response_model=TokenResponse,
    status_code=status.HTTP_200_OK,
    summary="Authenticate and obtain JWT access token",
    description=(
        "Validates username or email and password against stored bcrypt hashes and "
        "issues a signed HS256 JWT access token with role and ownership claims."
    ),
    responses={
        200: {"description": "Login successful, JWT returned"},
        **COMMON_AUTH_ERRORS,
    },
)
def login(
    payload: LoginRequest,
    db: Session = Depends(get_db),
) -> TokenResponse:
    """Authenticate an admin or student account and return a JWT token."""
    return auth_service.authenticate_user(db, payload)


@router.get(
    "/me",
    response_model=UserResponse,
    status_code=status.HTTP_200_OK,
    summary="Retrieve current authenticated user profile",
    description=(
        "Returns the authenticated user's profile (excluding password hashes) along with "
        "their linked student profile and assigned course if the user is a student."
    ),
    responses={
        200: {"description": "Authenticated user profile"},
        401: {"description": "Missing, invalid, or expired JWT token"},
        403: {"description": "Account is inactive"},
    },
)
def get_me(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UserResponse:
    """Return the currently authenticated user's profile."""
    return auth_service.get_user_profile(db, current_user.user_id)
