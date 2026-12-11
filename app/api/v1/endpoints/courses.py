"""Course management API endpoints."""

from typing import Optional

from fastapi import APIRouter, Depends, Path, Query, Response, status
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user, require_admin
from app.db.session import get_db
from app.models.user import User
from app.schemas.common import PaginatedResponse, SortOrder
from app.schemas.course import (
    CourseCreate,
    CourseResponse,
    CourseSortField,
    CourseUpdate,
    CourseWithStudentsResponse,
    EnrollmentStatsResponse,
)
from app.services import course_service

router = APIRouter(prefix="/courses", tags=["Courses"])


@router.post(
    "",
    response_model=CourseResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new course (Admin only)",
    description="Creates a new course with a unique course code and positive duration.",
    responses={
        201: {"description": "Course created successfully"},
        401: {"description": "Authentication required"},
        403: {"description": "Admin role required"},
        409: {"description": "Duplicate course_code"},
        422: {"description": "Validation failure"},
    },
)
def create_course(
    payload: CourseCreate,
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> CourseResponse:
    """Create a course (Admin only)."""
    return course_service.create_course(db, payload)


@router.get(
    "/stats/enrollment",
    response_model=EnrollmentStatsResponse,
    status_code=status.HTTP_200_OK,
    summary="Retrieve enrollment statistics across all courses (Admin only)",
    description="Returns total courses, total enrolled students, and per-course enrollment counts.",
    responses={
        200: {"description": "Aggregated enrollment statistics"},
        401: {"description": "Authentication required"},
        403: {"description": "Admin role required"},
    },
)
def get_enrollment_stats(
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> EnrollmentStatsResponse:
    """Return course enrollment statistics (Admin only)."""
    return course_service.get_enrollment_stats(db)


@router.get(
    "",
    response_model=PaginatedResponse[CourseResponse],
    status_code=status.HTTP_200_OK,
    summary="List courses with enrollment counts, search, pagination, and sorting",
    description=(
        "Accessible to authenticated Admins and Students. Supports searching by course name "
        "or course code, sorting, and pagination, and includes enrolled student counts."
    ),
    responses={
        200: {"description": "Paginated list of courses"},
        401: {"description": "Authentication required"},
        422: {"description": "Invalid pagination or sorting parameters"},
    },
)
def list_courses(
    search: Optional[str] = Query(
        default=None,
        max_length=150,
        description="Case-insensitive search by course name or course code.",
    ),
    page: int = Query(default=1, ge=1, description="Page number (1-indexed)."),
    size: int = Query(default=10, ge=1, le=100, description="Items per page (1-100)."),
    sort_by: CourseSortField = Query(
        default=CourseSortField.COURSE_ID,
        description="Field to sort results by.",
    ),
    sort_order: SortOrder = Query(
        default=SortOrder.ASC,
        description="Sort direction ('asc' or 'desc').",
    ),
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> PaginatedResponse[CourseResponse]:
    """List courses with enrollment counts."""
    return course_service.list_courses(
        db,
        search=search,
        page=page,
        size=size,
        sort_by=sort_by,
        sort_order=sort_order,
    )


@router.get(
    "/{course_id}",
    response_model=CourseResponse,
    status_code=status.HTTP_200_OK,
    summary="Retrieve a course by ID",
    description="Accessible to authenticated Admins and Students. Includes total enrolled students count.",
    responses={
        200: {"description": "Course details"},
        401: {"description": "Authentication required"},
        404: {"description": "Course not found"},
    },
)
def get_course(
    course_id: int = Path(..., gt=0, description="Positive integer course ID."),
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CourseResponse:
    """Retrieve a course by ID."""
    return course_service.get_course_by_id(db, course_id)


@router.get(
    "/{course_id}/students",
    response_model=CourseWithStudentsResponse,
    status_code=status.HTTP_200_OK,
    summary="Retrieve a course with all enrolled students (Admin only)",
    description="Returns course details along with the list of enrolled students.",
    responses={
        200: {"description": "Course with enrolled students"},
        401: {"description": "Authentication required"},
        403: {"description": "Admin role required"},
        404: {"description": "Course not found"},
    },
)
def get_course_students(
    course_id: int = Path(..., gt=0, description="Positive integer course ID."),
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> CourseWithStudentsResponse:
    """Retrieve a course and its enrolled students (Admin only)."""
    return course_service.get_course_with_students(db, course_id)


@router.put(
    "/{course_id}",
    response_model=CourseResponse,
    status_code=status.HTTP_200_OK,
    summary="Update course details (Admin only)",
    description="Updates course metadata while enforcing unique course codes and valid duration.",
    responses={
        200: {"description": "Course updated successfully"},
        401: {"description": "Authentication required"},
        403: {"description": "Admin role required"},
        404: {"description": "Course not found"},
        409: {"description": "Duplicate course_code"},
        422: {"description": "Validation failure"},
    },
)
def update_course(
    payload: CourseUpdate,
    course_id: int = Path(..., gt=0, description="Positive integer course ID."),
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> CourseResponse:
    """Update a course (Admin only)."""
    return course_service.update_course(db, course_id, payload)


@router.delete(
    "/{course_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Safely delete a course (Admin only)",
    description=(
        "Deletes a course only when zero students are enrolled. "
        "Returns HTTP 409 Conflict if students are still assigned to the course."
    ),
    responses={
        204: {"description": "Course deleted successfully"},
        401: {"description": "Authentication required"},
        403: {"description": "Admin role required"},
        404: {"description": "Course not found"},
        409: {"description": "Cannot delete course with enrolled students"},
    },
)
def delete_course(
    course_id: int = Path(..., gt=0, description="Positive integer course ID."),
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> Response:
    """Delete a course safely (Admin only)."""
    course_service.delete_course(db, course_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
