"""Course management service with SQL aggregation, validation, and safe deletion."""

import math
from typing import Optional

from sqlalchemy import asc, desc, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.core.exceptions import ConflictError, ResourceNotFoundError
from app.models.course import Course
from app.models.student import Student
from app.schemas.common import PaginatedResponse, PaginationMeta, SortOrder
from app.schemas.course import (
    CourseCreate,
    CourseResponse,
    CourseSortField,
    CourseUpdate,
    CourseWithStudentsResponse,
    EnrolledStudentSummary,
    EnrollmentStatsItem,
    EnrollmentStatsResponse,
)


def _to_course_response(course: Course, enrolled_count: int) -> CourseResponse:
    """Map a Course ORM entity and aggregated student count to CourseResponse."""
    return CourseResponse(
        course_id=course.course_id,
        course_name=course.course_name,
        course_code=course.course_code,
        course_duration=course.course_duration,
        duration_unit=course.duration_unit,
        description=course.description,
        enrolled_students_count=enrolled_count,
        created_at=course.created_at,
        updated_at=course.updated_at,
    )


def create_course(db: Session, payload: CourseCreate) -> CourseResponse:
    """Create a new course after enforcing unique course code validation."""
    existing = db.scalar(
        select(Course).where(Course.course_code == payload.course_code)
    )
    if existing is not None:
        raise ConflictError(
            f"Course with code '{payload.course_code}' already exists."
        )

    course = Course(
        course_name=payload.course_name,
        course_code=payload.course_code,
        course_duration=payload.course_duration,
        duration_unit=payload.duration_unit,
        description=payload.description,
    )
    try:
        db.add(course)
        db.commit()
        db.refresh(course)
    except IntegrityError as exc:
        db.rollback()
        raise ConflictError(
            f"Course with code '{payload.course_code}' already exists."
        ) from exc
    except Exception:
        db.rollback()
        raise

    return _to_course_response(course, enrolled_count=0)


def list_courses(
    db: Session,
    *,
    search: Optional[str] = None,
    page: int = 1,
    size: int = 10,
    sort_by: CourseSortField = CourseSortField.COURSE_ID,
    sort_order: SortOrder = SortOrder.ASC,
) -> PaginatedResponse[CourseResponse]:
    """List courses with enrollment counts using a single SQL LEFT JOIN + GROUP BY."""
    count_stmt = select(func.count(Course.course_id))
    enrollment_count = func.count(Student.student_id).label("enrolled_count")

    query = (
        select(Course, enrollment_count)
        .outerjoin(Student, Student.course_id == Course.course_id)
        .group_by(Course.course_id)
    )

    if search and search.strip():
        pattern = f"%{search.strip()}%"
        search_filter = or_(
            Course.course_name.ilike(pattern),
            Course.course_code.ilike(pattern),
        )
        count_stmt = count_stmt.where(search_filter)
        query = query.where(search_filter)

    total_items = db.scalar(count_stmt) or 0
    total_pages = math.ceil(total_items / size) if total_items > 0 else 0

    sort_column_map = {
        CourseSortField.COURSE_ID: Course.course_id,
        CourseSortField.COURSE_NAME: Course.course_name,
        CourseSortField.COURSE_CODE: Course.course_code,
        CourseSortField.COURSE_DURATION: Course.course_duration,
        CourseSortField.CREATED_AT: Course.created_at,
    }
    order_fn = asc if sort_order == SortOrder.ASC else desc
    query = query.order_by(order_fn(sort_column_map[sort_by]))

    offset = (page - 1) * size
    rows = db.execute(query.offset(offset).limit(size)).all()

    items = [_to_course_response(course, int(count or 0)) for course, count in rows]
    return PaginatedResponse[CourseResponse](
        items=items,
        pagination=PaginationMeta(
            page=page,
            size=size,
            total_items=total_items,
            total_pages=total_pages,
            has_next=page < total_pages,
            has_prev=page > 1 and total_pages > 0,
        ),
    )


def get_course_by_id(db: Session, course_id: int) -> CourseResponse:
    """Retrieve a single course with its aggregated enrollment count."""
    stmt = (
        select(Course, func.count(Student.student_id).label("enrolled_count"))
        .outerjoin(Student, Student.course_id == Course.course_id)
        .where(Course.course_id == course_id)
        .group_by(Course.course_id)
    )
    row = db.execute(stmt).first()
    if row is None:
        raise ResourceNotFoundError(f"Course with ID {course_id} was not found.")
    course, count = row
    return _to_course_response(course, int(count or 0))


def get_course_with_students(
    db: Session, course_id: int
) -> CourseWithStudentsResponse:
    """Retrieve a course along with all enrolled students via joinedload."""
    stmt = (
        select(Course)
        .options(joinedload(Course.students))
        .where(Course.course_id == course_id)
    )
    course = db.scalars(stmt).unique().first()
    if course is None:
        raise ResourceNotFoundError(f"Course with ID {course_id} was not found.")

    sorted_students = sorted(course.students, key=lambda s: s.student_id)
    return CourseWithStudentsResponse(
        course_id=course.course_id,
        course_name=course.course_name,
        course_code=course.course_code,
        course_duration=course.course_duration,
        duration_unit=course.duration_unit,
        description=course.description,
        enrolled_students_count=len(sorted_students),
        created_at=course.created_at,
        updated_at=course.updated_at,
        students=[EnrolledStudentSummary.model_validate(s) for s in sorted_students],
    )


def update_course(
    db: Session, course_id: int, payload: CourseUpdate
) -> CourseResponse:
    """Update course details safely within a transaction."""
    course = db.scalar(
        select(Course).where(Course.course_id == course_id).with_for_update()
    )
    if course is None:
        raise ResourceNotFoundError(f"Course with ID {course_id} was not found.")

    update_data = payload.model_dump(exclude_unset=True)
    if "course_code" in update_data and update_data["course_code"] != course.course_code:
        duplicate = db.scalar(
            select(Course).where(
                Course.course_code == update_data["course_code"],
                Course.course_id != course_id,
            )
        )
        if duplicate is not None:
            raise ConflictError(
                f"Course with code '{update_data['course_code']}' already exists."
            )

    for field, value in update_data.items():
        setattr(course, field, value)

    try:
        db.commit()
        db.refresh(course)
    except IntegrityError as exc:
        db.rollback()
        raise ConflictError("Course update violated uniqueness constraints.") from exc
    except Exception:
        db.rollback()
        raise

    return get_course_by_id(db, course_id)


def delete_course(db: Session, course_id: int) -> None:
    """Safely delete a course only if zero students are enrolled."""
    course = db.scalar(
        select(Course).where(Course.course_id == course_id).with_for_update()
    )
    if course is None:
        raise ResourceNotFoundError(f"Course with ID {course_id} was not found.")

    enrolled_count = (
        db.scalar(
            select(func.count(Student.student_id)).where(
                Student.course_id == course_id
            )
        )
        or 0
    )
    if enrolled_count > 0:
        raise ConflictError(
            f"Cannot delete course '{course.course_code}' because {enrolled_count} student(s) are currently enrolled. Reassign or remove enrolled students first."
        )

    try:
        db.delete(course)
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ConflictError(
            "Cannot delete course because students are still assigned to it."
        ) from exc
    except Exception:
        db.rollback()
        raise


def get_enrollment_stats(db: Session) -> EnrollmentStatsResponse:
    """Compute enrollment statistics across all courses in one SQL query."""
    stmt = (
        select(
            Course.course_id,
            Course.course_code,
            Course.course_name,
            func.count(Student.student_id).label("enrolled_count"),
        )
        .outerjoin(Student, Student.course_id == Course.course_id)
        .group_by(Course.course_id, Course.course_code, Course.course_name)
        .order_by(Course.course_id.asc())
    )
    rows = db.execute(stmt).all()
    items = [
        EnrollmentStatsItem(
            course_id=row.course_id,
            course_code=row.course_code,
            course_name=row.course_name,
            enrolled_students_count=int(row.enrolled_count or 0),
        )
        for row in rows
    ]
    return EnrollmentStatsResponse(
        total_courses=len(items),
        total_students=sum(item.enrolled_students_count for item in items),
        courses=items,
    )
