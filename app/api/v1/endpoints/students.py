"""Student management API endpoints."""

from typing import Optional

from fastapi import APIRouter, Depends, Path, Query, Response, status
from sqlalchemy.orm import Session

from app.api.dependencies import (
    get_current_user,
    require_admin,
    verify_student_access,
)
from app.db.session import get_db
from app.models.user import User
from app.schemas.common import PaginatedResponse, SortOrder
from app.schemas.student import (
    StudentCourseReassign,
    StudentCreate,
    StudentResponse,
    StudentSortField,
    StudentUpdate,
)
from app.services import student_service

router = APIRouter(prefix="/students", tags=["Students"])


@router.post(
    "",
    response_model=StudentResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a student with an assigned course (Admin only)",
    description=(
        "Registers a new student assigned to an existing course. Optionally creates a linked "
        "student login account atomically when both 'username' and 'password' are provided."
    ),
    responses={
        201: {"description": "Student registered successfully"},
        400: {"description": "Invalid business request (e.g., partial credentials)"},
        401: {"description": "Authentication required"},
        403: {"description": "Admin role required"},
        404: {"description": "Assigned course_id not found"},
        409: {"description": "Duplicate email or username"},
        422: {"description": "Validation failure"},
    },
)
def create_student(
    payload: StudentCreate,
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> StudentResponse:
    """Register a new student (Admin only)."""
    return student_service.create_student(db, payload)


@router.get(
    "",
    response_model=PaginatedResponse[StudentResponse],
    status_code=status.HTTP_200_OK,
    summary="Retrieve all students with course details, filtering, search, pagination, and sorting (Admin only)",
    description=(
        "Returns paginated student records joined with complete course information. "
        "Supports searching by name or email, filtering by course_id, sorting, and pagination."
    ),
    responses={
        200: {"description": "Paginated list of students with course details"},
        401: {"description": "Authentication required"},
        403: {"description": "Admin role required"},
        422: {"description": "Invalid query, pagination, or sorting parameters"},
    },
)
def list_students(
    search: Optional[str] = Query(
        default=None,
        max_length=150,
        description="Case-insensitive search by student full name or email.",
    ),
    course_id: Optional[int] = Query(
        default=None,
        gt=0,
        description="Filter students enrolled in a specific course ID.",
    ),
    page: int = Query(default=1, ge=1, description="Page number (1-indexed)."),
    size: int = Query(default=10, ge=1, le=100, description="Items per page (1-100)."),
    sort_by: StudentSortField = Query(
        default=StudentSortField.STUDENT_ID,
        description="Field to sort results by.",
    ),
    sort_order: SortOrder = Query(
        default=SortOrder.ASC,
        description="Sort direction ('asc' or 'desc').",
    ),
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> PaginatedResponse[StudentResponse]:
    """List students with filtering, search, pagination, and sorting (Admin only)."""
    return student_service.list_students(
        db,
        search=search,
        course_id=course_id,
        page=page,
        size=size,
        sort_by=sort_by,
        sort_order=sort_order,
    )


@router.get(
    "/{student_id}",
    response_model=StudentResponse,
    status_code=status.HTTP_200_OK,
    summary="Retrieve student details along with complete course information",
    description=(
        "Admins can retrieve any student record. Students can only retrieve their own record; "
        "attempting to access another student's ID returns HTTP 403."
    ),
    responses={
        200: {"description": "Student and course details"},
        401: {"description": "Authentication required"},
        403: {"description": "Ownership violation or insufficient permissions"},
        404: {"description": "Student not found"},
    },
)
def get_student(
    student_id: int = Path(..., gt=0, description="Positive integer student ID."),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> StudentResponse:
    """Retrieve a student by ID with ownership enforcement."""
    verify_student_access(student_id, current_user)
    return student_service.get_student_by_id(db, student_id)


@router.put(
    "/{student_id}",
    response_model=StudentResponse,
    status_code=status.HTTP_200_OK,
    summary="Update student profile details without changing course (Admin only)",
    description="Updates student personal details while preserving their existing course assignment.",
    responses={
        200: {"description": "Student updated successfully"},
        401: {"description": "Authentication required"},
        403: {"description": "Admin role required"},
        404: {"description": "Student not found"},
        409: {"description": "Duplicate email conflict"},
        422: {"description": "Validation failure"},
    },
)
def update_student(
    payload: StudentUpdate,
    student_id: int = Path(..., gt=0, description="Positive integer student ID."),
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> StudentResponse:
    """Update student profile details (Admin only)."""
    return student_service.update_student(db, student_id, payload)


@router.patch(
    "/{student_id}/course",
    response_model=StudentResponse,
    status_code=status.HTTP_200_OK,
    summary="Reassign a student to another course (Admin only)",
    description="Safely reassigns a student to a valid target course inside an atomic database transaction.",
    responses={
        200: {"description": "Student course reassigned successfully"},
        401: {"description": "Authentication required"},
        403: {"description": "Admin role required"},
        404: {"description": "Student or target course not found"},
        422: {"description": "Validation failure"},
    },
)
def reassign_student_course(
    payload: StudentCourseReassign,
    student_id: int = Path(..., gt=0, description="Positive integer student ID."),
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> StudentResponse:
    """Reassign a student's course (Admin only)."""
    return student_service.reassign_student_course(db, student_id, payload.course_id)


@router.delete(
    "/{student_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Safely delete a student (Admin only)",
    description=(
        "Deletes a student and any linked student login credentials inside a transaction "
        "without deleting the associated course or other students. Set 'restrict_if_enrolled=true' "
        "to block deletion with HTTP 409 if the student is assigned to a course."
    ),
    responses={
        204: {"description": "Student deleted successfully"},
        401: {"description": "Authentication required"},
        403: {"description": "Admin role required"},
        404: {"description": "Student not found"},
        409: {"description": "Deletion restricted because student is enrolled in a course"},
    },
)
def delete_student(
    student_id: int = Path(..., gt=0, description="Positive integer student ID."),
    restrict_if_enrolled: bool = Query(
        default=False,
        description="When true, restricts deletion if the student is associated with a course.",
    ),
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> Response:
    """Delete a student safely or restrict when enrolled (Admin only)."""
    student_service.delete_student(
        db, student_id, restrict_if_enrolled=restrict_if_enrolled
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)
