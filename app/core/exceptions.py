"""Custom domain and application exception hierarchy."""

from typing import Any, Optional


class EduCoreException(Exception):
    """Base application exception carrying HTTP status and error code."""

    def __init__(
        self,
        message: str,
        status_code: int = 400,
        error_code: str = "BAD_REQUEST",
        details: Optional[Any] = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.error_code = error_code
        self.details = details


class BadRequestError(EduCoreException):
    """400 Bad Request - invalid business request."""

    def __init__(
        self, message: str = "Invalid request.", details: Optional[Any] = None
    ) -> None:
        super().__init__(
            message=message,
            status_code=400,
            error_code="BAD_REQUEST",
            details=details,
        )


class AuthenticationError(EduCoreException):
    """401 Unauthorized - missing, invalid, or expired credentials/token."""

    def __init__(
        self,
        message: str = "Authentication credentials were invalid or missing.",
        details: Optional[Any] = None,
    ) -> None:
        super().__init__(
            message=message,
            status_code=401,
            error_code="UNAUTHORIZED",
            details=details,
        )


class ForbiddenError(EduCoreException):
    """403 Forbidden - authenticated user lacks permission."""

    def __init__(
        self,
        message: str = "You do not have permission to perform this action.",
        details: Optional[Any] = None,
    ) -> None:
        super().__init__(
            message=message,
            status_code=403,
            error_code="FORBIDDEN",
            details=details,
        )


class ResourceNotFoundError(EduCoreException):
    """404 Not Found - requested resource does not exist."""

    def __init__(
        self,
        message: str = "Requested resource was not found.",
        details: Optional[Any] = None,
    ) -> None:
        super().__init__(
            message=message,
            status_code=404,
            error_code="NOT_FOUND",
            details=details,
        )


class ConflictError(EduCoreException):
    """409 Conflict - duplicate resource or state conflict."""

    def __init__(
        self,
        message: str = "Resource conflict occurred.",
        details: Optional[Any] = None,
    ) -> None:
        super().__init__(
            message=message,
            status_code=409,
            error_code="CONFLICT",
            details=details,
        )


class DatabaseOperationError(EduCoreException):
    """500 Internal Server Error - sanitized database failure."""

    def __init__(
        self,
        message: str = "A database error occurred while processing your request.",
        details: Optional[Any] = None,
    ) -> None:
        super().__init__(
            message=message,
            status_code=500,
            error_code="DATABASE_ERROR",
            details=details,
        )
