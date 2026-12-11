"""Student management service with transactional integrity and SQL JOIN queries."""

import math
from datetime import date
from typing import Optional

from sqlalchemy import asc, desc, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.core.exceptions import (
    BadRequestError,
    ConflictError,
    ResourceNotFoundError,
)
from app.core.security import hash_password
from app.models.course import Course
from app.models.student import Student
from app.models.user import User, UserRole
from app.schemas.common import PaginatedResponse, PaginationMeta, SortOrder
from app.schemas.student import (
    StudentCreate,
    StudentResponse,
    StudentSortField,
    StudentUpdate,
)


def create_student_with_optional_user(
    db: Session,
    *,
    full_name: str,
    email: str,
    phone: str,
    course_id: int,
    date_of_birth: Optional[date] = None,
    address: Optional[str] = None,
    username: Optional[str] = None,
    password: Optional[str] = None,
) -> tuple[Student, Optional[User]]:
    """Atomically create a student and optional linked user account in one transaction."""
    course = db.get(Course, course_id)
    if course is None:
        raise ResourceNotFoundError(
            f"Assigned course with ID {course_id} does not exist."
        )

    existing_student = db.scalar(select(Student).where(Student.email == email))
    if existing_student is not None:
        raise ConflictError(f"A student with email '{email}' already exists.")

    if username is not None:
        existing_user_email = db.scalar(select(User).where(User.email == email))
        if existing_user_email is not None:
            raise ConflictError(f"An account with email '{email}' already exists.")
        existing_username = db.scalar(
            select(User).where(User.username == username.strip().lower())
        )
        if existing_username is not None:
            raise ConflictError(f"Username '{username}' is already taken.")

    student = Student(
        full_name=full_name,
        email=email,
        phone=phone,
        date_of_birth=date_of_birth,
        address=address,
        course_id=course_id,
    )

    created_user: Optional[User] = None
    try:
        db.add(student)
        db.flush()

        if username is not None and password is not None:
            created_user = User(
                username=username.strip().lower(),
                email=email,
                password_hash=hash_password(password),
                role=UserRole.STUDENT,
                student_id=student.student_id,
                is_active=True,
            )
            db.add(created_user)

        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ConflictError(
            "Student registration failed due to duplicate email/username or invalid course reference."
        ) from exc
    except Exception:
        db.rollback()
        raise

    refreshed_student = db.scalar(
        select(Student)
        .options(joinedload(Student.course))
        .where(Student.student_id == student.student_id)
    )
    if created_user is not None:
        db.refresh(created_user)
    return refreshed_student, created_user  # type: ignore[return-value]


def create_student(db: Session, payload: StudentCreate) -> StudentResponse:
    """Create a student (and optional login account) for Admin endpoints."""
    if (payload.username is None) != (payload.password is None):
        raise BadRequestError(
            "Both 'username' and 'password' must be provided together when creating a login account."
        )

    student, _ = create_student_with_optional_user(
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
    return StudentResponse.model_validate(student)


def list_students(
    db: Session,
    *,
    search: Optional[str] = None,
    course_id: Optional[int] = None,
    page: int = 1,
    size: int = 10,
    sort_by: StudentSortField = StudentSortField.STUDENT_ID,
    sort_order: SortOrder = SortOrder.ASC,
) -> PaginatedResponse[StudentResponse]:
    """Retrieve paginated students joined with their course details."""
    count_stmt = select(func.count(Student.student_id))
    query = select(Student).options(joinedload(Student.course))

    if search and search.strip():
        pattern = f"%{search.strip()}%"
        search_filter = or_(
            Student.full_name.ilike(pattern),
            Student.email.ilike(pattern),
        )
        count_stmt = count_stmt.where(search_filter)
        query = query.where(search_filter)

    if course_id is not None:
        count_stmt = count_stmt.where(Student.course_id == course_id)
        query = query.where(Student.course_id == course_id)

    total_items = db.scalar(count_stmt) or 0
    total_pages = math.ceil(total_items / size) if total_items > 0 else 0

    sort_column_map = {
        StudentSortField.STUDENT_ID: Student.student_id,
        StudentSortField.FULL_NAME: Student.full_name,
        StudentSortField.EMAIL: Student.email,
        StudentSortField.COURSE_ID: Student.course_id,
        StudentSortField.CREATED_AT: Student.created_at,
    }
    order_fn = asc if sort_order == SortOrder.ASC else desc
    query = query.order_by(order_fn(sort_column_map[sort_by]))

    offset = (page - 1) * size
    students = db.scalars(query.offset(offset).limit(size)).unique().all()

    return PaginatedResponse[StudentResponse](
        items=[StudentResponse.model_validate(s) for s in students],
        pagination=PaginationMeta(
            page=page,
            size=size,
            total_items=total_items,
            total_pages=total_pages,
            has_next=page < total_pages,
            has_prev=page > 1 and total_pages > 0,
        ),
    )


def get_student_by_id(db: Session, student_id: int) -> StudentResponse:
    """Retrieve a single student along with complete course details via SQL JOIN."""
    student = db.scalar(
        select(Student)
        .options(joinedload(Student.course))
        .where(Student.student_id == student_id)
    )
    if student is None:
        raise ResourceNotFoundError(f"Student with ID {student_id} was not found.")
    return StudentResponse.model_validate(student)


def update_student(
    db: Session, student_id: int, payload: StudentUpdate
) -> StudentResponse:
    """Update student profile details without altering course assignment."""
    student = db.scalar(
        select(Student).where(Student.student_id == student_id).with_for_update()
    )
    if student is None:
        raise ResourceNotFoundError(f"Student with ID {student_id} was not found.")

    update_data = payload.model_dump(exclude_unset=True)
    if "email" in update_data and update_data["email"] != student.email:
        new_email = update_data["email"]
        duplicate_student = db.scalar(
            select(Student).where(
                Student.email == new_email,
                Student.student_id != student_id,
            )
        )
        if duplicate_student is not None:
            raise ConflictError(f"A student with email '{new_email}' already exists.")

        duplicate_user = db.scalar(
            select(User).where(
                User.email == new_email,
                User.student_id != student_id,
            )
        )
        if duplicate_user is not None:
            raise ConflictError(f"An account with email '{new_email}' already exists.")

        linked_user = db.scalar(select(User).where(User.student_id == student_id))
        if linked_user is not None:
            linked_user.email = new_email

    for field, value in update_data.items():
        setattr(student, field, value)

    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ConflictError("Student update violated uniqueness constraints.") from exc
    except Exception:
        db.rollback()
        raise

    return get_student_by_id(db, student_id)


def reassign_student_course(
    db: Session, student_id: int, new_course_id: int
) -> StudentResponse:
    """Safely reassign a student to another course using row locking and transactions."""
    student = db.scalar(
        select(Student).where(Student.student_id == student_id).with_for_update()
    )
    if student is None:
        raise ResourceNotFoundError(f"Student with ID {student_id} was not found.")

    target_course = db.get(Course, new_course_id)
    if target_course is None:
        raise ResourceNotFoundError(
            f"Target course with ID {new_course_id} does not exist."
        )

    student.course_id = new_course_id
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise BadRequestError("Invalid course assignment.") from exc
    except Exception:
        db.rollback()
        raise

    return get_student_by_id(db, student_id)


def delete_student(
    db: Session, student_id: int, *, restrict_if_enrolled: bool = False
) -> None:
    """Safely delete a student and their linked user account without deleting the course.

    When ``restrict_if_enrolled`` is True, deletion is blocked with HTTP 409 Conflict
    if the student is currently associated with a course.
    """
    student = db.scalar(
        select(Student).where(Student.student_id == student_id).with_for_update()
    )
    if student is None:
        raise ResourceNotFoundError(f"Student with ID {student_id} was not found.")

    if restrict_if_enrolled and student.course_id is not None:
        raise ConflictError(
            f"Cannot delete student '{student.full_name}' because they are currently enrolled in course ID {student.course_id}."
        )

    try:
        linked_user = db.scalar(select(User).where(User.student_id == student_id))
        if linked_user is not None:
            db.delete(linked_user)
        db.delete(student)
        db.commit()
    except Exception:
        db.rollback()
        raise
