"""Integration tests for MySQL stored procedures in sql/stored_procedures.sql."""

from datetime import date
from pathlib import Path
from typing import Generator

import pymysql
import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.models.course import Course
from app.models.student import Student
from app.models.user import User, UserRole
from tests.conftest import TEST_DB_URL, test_engine

STORED_PROCEDURES_SQL_PATH = (
    Path(__file__).resolve().parent.parent / "sql" / "stored_procedures.sql"
)

pytestmark = [
    pytest.mark.database,
    pytest.mark.skipif(
        not TEST_DB_URL.startswith("mysql"),
        reason="Stored procedure tests require TEST_DATABASE_URL pointing to MySQL",
    ),
]


def _parse_stored_procedures_sql(sql_path: Path) -> list[str]:
    """Parse sql/stored_procedures.sql into executable statements without USE/DELIMITER."""
    raw_sql = sql_path.read_text(encoding="utf-8")
    filtered_lines = [
        line
        for line in raw_sql.splitlines()
        if not line.strip().upper().startswith("USE ")
        and not line.strip().upper().startswith("DELIMITER")
    ]
    cleaned_sql = "\n".join(filtered_lines)
    return [stmt.strip() for stmt in cleaned_sql.split("//") if stmt.strip()]


@pytest.fixture(scope="module", autouse=True)
def install_stored_procedures() -> Generator[None, None, None]:
    """Install the 3 stored procedures on educore_test_db for this test module."""
    if not TEST_DB_URL.startswith("mysql"):
        yield
        return

    statements = _parse_stored_procedures_sql(STORED_PROCEDURES_SQL_PATH)
    raw_conn = test_engine.raw_connection()
    try:
        with raw_conn.cursor() as cursor:
            for stmt in statements:
                cursor.execute(stmt)
        raw_conn.commit()
    finally:
        raw_conn.close()

    yield

    raw_conn = test_engine.raw_connection()
    try:
        with raw_conn.cursor() as cursor:
            cursor.execute("DROP PROCEDURE IF EXISTS sp_register_student_with_user")
            cursor.execute("DROP PROCEDURE IF EXISTS sp_reassign_student_course")
            cursor.execute("DROP PROCEDURE IF EXISTS sp_delete_student_safely")
        raw_conn.commit()
    finally:
        raw_conn.close()


def _call_register_student(
    *,
    full_name: str,
    email: str,
    phone: str,
    date_of_birth: date | None,
    address: str | None,
    course_id: int,
    username: str | None,
    password_hash: str | None,
) -> int:
    """Invoke sp_register_student_with_user and return OUT p_student_id."""
    raw_conn = test_engine.raw_connection()
    try:
        with raw_conn.cursor() as cursor:
            cursor.execute(
                "CALL sp_register_student_with_user("
                "%s, %s, %s, %s, %s, %s, %s, %s, @p_student_id)",
                (
                    full_name,
                    email,
                    phone,
                    date_of_birth,
                    address,
                    course_id,
                    username,
                    password_hash,
                ),
            )
            while cursor.nextset():
                pass
            cursor.execute("SELECT @p_student_id")
            row = cursor.fetchone()
            assert row is not None and row[0] is not None
            return int(row[0])
    finally:
        raw_conn.close()


def _call_procedure(proc_name: str, *args: object) -> None:
    """Invoke a stored procedure with positional IN arguments."""
    placeholders = ", ".join(["%s"] * len(args))
    raw_conn = test_engine.raw_connection()
    try:
        with raw_conn.cursor() as cursor:
            cursor.execute(f"CALL {proc_name}({placeholders})", args)
            while cursor.nextset():
                pass
    finally:
        raw_conn.close()


def test_sp_register_student_with_user_creates_records_atomically(
    db_session: Session,
    sample_course: Course,
) -> None:
    """Verify sp_register_student_with_user inserts Student and User and returns OUT ID."""
    password_digest = hash_password("SecurePass123!")

    student_id = _call_register_student(
        full_name="Rohan Verma",
        email="rohan.verma@educore.example.com",
        phone="+919811112222",
        date_of_birth=date(2001, 5, 14),
        address="12 MG Road, Bengaluru",
        course_id=sample_course.course_id,
        username="rohan.verma",
        password_hash=password_digest,
    )

    assert student_id > 0
    # End any open REPEATABLE READ snapshot on db_session before reading committed SP changes.
    db_session.rollback()
    db_session.expire_all()

    student = db_session.get(Student, student_id)
    assert student is not None
    assert student.full_name == "Rohan Verma"
    assert student.email == "rohan.verma@educore.example.com"
    assert student.course_id == sample_course.course_id

    user = db_session.scalar(select(User).where(User.student_id == student_id))
    assert user is not None
    assert user.username == "rohan.verma"
    assert user.email == "rohan.verma@educore.example.com"
    assert user.role == UserRole.STUDENT
    assert user.is_active is True


def test_sp_register_student_with_user_rolls_back_on_invalid_course(
    db_session: Session,
) -> None:
    """Verify invalid course_id raises SQLSTATE 45000 and leaves no partial rows."""
    with pytest.raises(pymysql.err.OperationalError) as exc_info:
        _call_register_student(
            full_name="Invalid Course Student",
            email="invalid.course@educore.example.com",
            phone="+919822223333",
            date_of_birth=date(2002, 1, 10),
            address="Nowhere",
            course_id=999999,
            username="invalid.course",
            password_hash=hash_password("SecurePass123!"),
        )

    assert exc_info.value.args[0] == 1644
    assert "Assigned course does not exist" in exc_info.value.args[1]

    db_session.rollback()
    db_session.expire_all()
    assert db_session.scalar(select(func.count(Student.student_id))) == 0
    assert db_session.scalar(select(func.count(User.user_id))) == 0


def test_sp_register_student_with_user_rolls_back_student_on_user_failure(
    db_session: Session,
    sample_course: Course,
    student_account: tuple[Student, User],
) -> None:
    """Verify duplicate username failure on users rolls back the student insert too."""
    _, existing_user = student_account
    initial_student_count = db_session.scalar(select(func.count(Student.student_id)))
    initial_user_count = db_session.scalar(select(func.count(User.user_id)))

    with pytest.raises(pymysql.err.IntegrityError):
        _call_register_student(
            full_name="Duplicate Username Candidate",
            email="unique.email.rollback@educore.example.com",
            phone="+919833334444",
            date_of_birth=None,
            address=None,
            course_id=sample_course.course_id,
            username=existing_user.username,
            password_hash=hash_password("SecurePass123!"),
        )

    db_session.rollback()
    db_session.expire_all()
    assert db_session.scalar(select(func.count(Student.student_id))) == initial_student_count
    assert db_session.scalar(select(func.count(User.user_id))) == initial_user_count


def test_sp_reassign_student_course_updates_and_rolls_back_on_missing_course(
    db_session: Session,
    sample_course: Course,
    second_course: Course,
    student_account: tuple[Student, User],
) -> None:
    """Verify sp_reassign_student_course updates valid target and rejects invalid course."""
    student, _ = student_account
    assert student.course_id == sample_course.course_id

    _call_procedure("sp_reassign_student_course", student.student_id, second_course.course_id)
    db_session.rollback()
    db_session.expire_all()

    updated_student = db_session.get(Student, student.student_id)
    assert updated_student is not None
    assert updated_student.course_id == second_course.course_id

    with pytest.raises(pymysql.err.OperationalError) as exc_info:
        _call_procedure("sp_reassign_student_course", student.student_id, 999999)

    assert exc_info.value.args[0] == 1644
    assert "Target course does not exist" in exc_info.value.args[1]

    db_session.rollback()
    db_session.expire_all()
    unchanged_student = db_session.get(Student, student.student_id)
    assert unchanged_student is not None
    assert unchanged_student.course_id == second_course.course_id


def test_sp_delete_student_safely_preserves_course_and_siblings(
    db_session: Session,
    sample_course: Course,
    student_account: tuple[Student, User],
    other_student_account: tuple[Student, User],
) -> None:
    """Verify sp_delete_student_safely removes target student/user without affecting siblings."""
    student, user = student_account
    sibling_student, sibling_user = other_student_account
    target_student_id = student.student_id
    target_user_id = user.user_id
    course_id = sample_course.course_id
    sibling_student_id = sibling_student.student_id
    sibling_user_id = sibling_user.user_id

    _call_procedure("sp_delete_student_safely", target_student_id)
    db_session.rollback()
    db_session.expire_all()

    assert db_session.get(Student, target_student_id) is None
    assert db_session.get(User, target_user_id) is None
    assert db_session.get(Course, course_id) is not None
    assert db_session.get(Student, sibling_student_id) is not None
    assert db_session.get(User, sibling_user_id) is not None

    with pytest.raises(pymysql.err.OperationalError) as exc_info:
        _call_procedure("sp_delete_student_safely", target_student_id)

    assert exc_info.value.args[0] == 1644
    assert "Student not found" in exc_info.value.args[1]
