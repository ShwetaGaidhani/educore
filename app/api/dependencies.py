"""Authentication, RBAC authorization, and ownership dependencies."""

from typing import Optional

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.exceptions import AuthenticationError, ForbiddenError
from app.core.security import decode_access_token
from app.db.session import get_db
from app.models.user import User, UserRole

bearer_scheme = HTTPBearer(auto_error=False)


def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    """Validate Bearer JWT token and return the active authenticated User."""
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise AuthenticationError("Authentication credentials were not provided.")

    payload = decode_access_token(credentials.credentials)
    user_id = payload.get("uid")
    if not isinstance(user_id, int):
        raise AuthenticationError("Invalid token subject claim.")

    user = db.get(User, user_id)
    if user is None:
        raise AuthenticationError("Authenticated user no longer exists.")

    if not user.is_active:
        raise ForbiddenError(
            "User account is inactive. Access is denied."
        )

    return user


def require_admin(current_user: User = Depends(get_current_user)) -> User:
    """Ensure the authenticated user has the 'admin' role."""
    if current_user.role != UserRole.ADMIN:
        raise ForbiddenError("Administrator privileges are required for this action.")
    return current_user


def verify_student_access(student_id: int, current_user: User) -> None:
    """Allow Admins to access any student, or Students to access only their own record."""
    if current_user.role == UserRole.ADMIN:
        return
    if current_user.role == UserRole.STUDENT and current_user.student_id == student_id:
        return
    raise ForbiddenError(
        "You do not have permission to access another student's record."
    )
