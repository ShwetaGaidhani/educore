"""Database constraints, relationships, and transaction rollback tests."""

import pytest
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError, OperationalError
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.models.course import Course, DurationUnit
from app.models.student import Student
from app.models.user import User, UserRole
from app.services import student_service


@pytest.mark.database
def test_foreign_key_constraint_rejects_invalid_course_id(
    db_session: Session,
) -> None:
    orphan_student = Student(
        full_name="Invalid FK Student",
        email="fk.error@educore.example.com",
        phone="+919876543210",
        course_id=999999,
    )
    db_session.add(orphan_student)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()


@pytest.mark.database
def test_unique_constraints_enforced_at_database_level(
    db_session: Session, sample_course: Course
) -> None:
    dup_course = Course(
        course_name="Duplicate Code Course",
        course_code=sample_course.course_code,
        course_duration=4,
        duration_unit=DurationUnit.WEEKS,
    )
    db_session.add(dup_course)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()

    s1 = Student(
        full_name="Unique One",
        email="unique.student@educore.example.com",
        phone="+919876543210",
        course_id=sample_course.course_id,
    )
    s2 = Student(
        full_name="Unique Two",
        email="unique.student@educore.example.com",
        phone="+919876543211",
        course_id=sample_course.course_id,
    )
    db_session.add(s1)
    db_session.commit()

    db_session.add(s2)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()


@pytest.mark.database
def test_check_constraints_enforced_at_database_level(
    db_session: Session,
) -> None:
    bad_course = Course(
        course_name="Zero Duration",
        course_code="ZERO-01",
        course_duration=0,
        duration_unit=DurationUnit.MONTHS,
    )
    db_session.add(bad_course)
    with pytest.raises((IntegrityError, OperationalError)):
        db_session.commit()
    db_session.rollback()


@pytest.mark.database
def test_course_delete_restricted_when_students_enrolled(
    db_session: Session,
    sample_course: Course,
    student_account: tuple[Student, User],
) -> None:
    db_session.delete(sample_course)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()

    assert db_session.get(Course, sample_course.course_id) is not None


@pytest.mark.database
def test_student_deletion_does_not_delete_course_or_other_students(
    db_session: Session,
    sample_course: Course,
    student_account: tuple[Student, User],
    other_student_account: tuple[Student, User],
) -> None:
    student, user = student_account
    other_student, _ = other_student_account

    student_service.delete_student(db_session, student.student_id)

    assert db_session.get(Student, student.student_id) is None
    assert db_session.get(User, user.user_id) is None
    assert db_session.get(Course, sample_course.course_id) is not None
    assert db_session.get(Student, other_student.student_id) is not None


@pytest.mark.database
def test_transaction_rollback_leaves_no_partial_records_on_failure(
    db_session: Session,
    sample_course: Course,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def failing_hash(_: str) -> str:
        raise RuntimeError("Simulated password hashing failure mid-transaction")

    monkeypatch.setattr(student_service, "hash_password", failing_hash)

    with pytest.raises(RuntimeError, match="Simulated password hashing failure"):
        student_service.create_student_with_optional_user(
            db_session,
            full_name="Rollback Candidate",
            email="rollback.candidate@educore.example.com",
            phone="+919876543215",
            course_id=sample_course.course_id,
            username="rollback.candidate",
            password="Password123!",
        )

    assert db_session.scalar(select(func.count(Student.student_id))) == 0
    assert db_session.scalar(select(func.count(User.user_id))) == 0
