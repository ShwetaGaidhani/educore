"""Pytest configuration and isolated database fixtures for EduCore."""

import os
from typing import Dict, Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import Session, sessionmaker

from app.core.security import create_access_token, hash_password
from app.db.base import Base
from app.db.session import create_db_engine, get_db
from app.main import app
from app.models.course import Course, DurationUnit
from app.models.student import Student
from app.models.user import User, UserRole

# Default to a dedicated isolated SQLite test database if TEST_DATABASE_URL is not set
# (allows running out-of-the-box without touching any production MySQL database,
# while still supporting MySQL via TEST_DATABASE_URL=mysql+pymysql://...).
TEST_DB_URL = os.getenv("TEST_DATABASE_URL", "sqlite:///./test_educore_isolated.db")

test_engine = create_db_engine(TEST_DB_URL, echo=False)
TestingSessionLocal = sessionmaker(
    bind=test_engine,
    autocommit=False,
    autoflush=False,
    expire_on_commit=False,
)


@pytest.fixture(scope="session", autouse=True)
def setup_test_database() -> Generator[None, None, None]:
    """Create schema once per test session and drop it afterward."""
    Base.metadata.drop_all(bind=test_engine)
    Base.metadata.create_all(bind=test_engine)
    yield
    Base.metadata.drop_all(bind=test_engine)
    test_engine.dispose()
    if TEST_DB_URL.startswith("sqlite:///./"):
        db_file = TEST_DB_URL.replace("sqlite:///./", "")
        if os.path.exists(db_file):
            os.remove(db_file)


@pytest.fixture(autouse=True)
def clean_tables() -> Generator[None, None, None]:
    """Ensure every test starts with a clean, empty database."""
    yield
    with test_engine.begin() as conn:
        if TEST_DB_URL.startswith("mysql"):
            conn.execute(text("SET FOREIGN_KEY_CHECKS = 0"))
            conn.execute(text("TRUNCATE TABLE users"))
            conn.execute(text("TRUNCATE TABLE students"))
            conn.execute(text("TRUNCATE TABLE courses"))
            conn.execute(text("SET FOREIGN_KEY_CHECKS = 1"))
        else:
            conn.execute(text("DELETE FROM users"))
            conn.execute(text("DELETE FROM students"))
            conn.execute(text("DELETE FROM courses"))


@pytest.fixture
def db_session() -> Generator[Session, None, None]:
    """Provide a clean SQLAlchemy session for direct DB tests."""
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.rollback()
        session.close()


@pytest.fixture
def client() -> Generator[TestClient, None, None]:
    """Provide a FastAPI TestClient wired to the isolated test database."""

    def override_get_db() -> Generator[Session, None, None]:
        db = TestingSessionLocal()
        try:
            yield db
        except Exception:
            db.rollback()
            raise
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture
def admin_user(db_session: Session) -> User:
    """Create an active admin user."""
    user = User(
        username="admin_tester",
        email="admin@educore.example.com",
        password_hash=hash_password("AdminPass123!"),
        role=UserRole.ADMIN,
        student_id=None,
        is_active=True,
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)
    return user


@pytest.fixture
def admin_headers(admin_user: User) -> Dict[str, str]:
    """Return Bearer Authorization headers for the admin user."""
    token = create_access_token(
        subject=admin_user.username,
        role=admin_user.role.value,
        user_id=admin_user.user_id,
        student_id=None,
    )
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def sample_course(db_session: Session) -> Course:
    """Create a primary sample course."""
    course = Course(
        course_name="Backend Engineering with Python",
        course_code="CS-BE-101",
        course_duration=6,
        duration_unit=DurationUnit.MONTHS,
        description="FastAPI, SQLAlchemy, and MySQL.",
    )
    db_session.add(course)
    db_session.commit()
    db_session.refresh(course)
    return course


@pytest.fixture
def second_course(db_session: Session) -> Course:
    """Create a secondary sample course for reassignment and filtering tests."""
    course = Course(
        course_name="Database Systems Mastery",
        course_code="DB-SQL-202",
        course_duration=10,
        duration_unit=DurationUnit.WEEKS,
        description="Relational modeling and SQL optimization.",
    )
    db_session.add(course)
    db_session.commit()
    db_session.refresh(course)
    return course


@pytest.fixture
def student_account(
    db_session: Session, sample_course: Course
) -> tuple[Student, User]:
    """Create a sample student paired with an active student login account."""
    student = Student(
        full_name="Aarav Mehta",
        email="aarav.mehta@educore.example.com",
        phone="+919876543210",
        course_id=sample_course.course_id,
    )
    db_session.add(student)
    db_session.flush()

    user = User(
        username="aarav.mehta",
        email="aarav.mehta@educore.example.com",
        password_hash=hash_password("StudentPass123!"),
        role=UserRole.STUDENT,
        student_id=student.student_id,
        is_active=True,
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(student)
    db_session.refresh(user)
    return student, user


@pytest.fixture
def student_headers(student_account: tuple[Student, User]) -> Dict[str, str]:
    """Return Bearer Authorization headers for the primary student."""
    student, user = student_account
    token = create_access_token(
        subject=user.username,
        role=user.role.value,
        user_id=user.user_id,
        student_id=student.student_id,
    )
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def other_student_account(
    db_session: Session, sample_course: Course
) -> tuple[Student, User]:
    """Create a second student account to verify ownership isolation."""
    student = Student(
        full_name="Diya Kulkarni",
        email="diya.kulkarni@educore.example.com",
        phone="+919876543211",
        course_id=sample_course.course_id,
    )
    db_session.add(student)
    db_session.flush()

    user = User(
        username="diya.kulkarni",
        email="diya.kulkarni@educore.example.com",
        password_hash=hash_password("StudentPass123!"),
        role=UserRole.STUDENT,
        student_id=student.student_id,
        is_active=True,
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(student)
    db_session.refresh(user)
    return student, user


@pytest.fixture
def other_student_headers(
    other_student_account: tuple[Student, User]
) -> Dict[str, str]:
    """Return Bearer Authorization headers for the second student."""
    student, user = other_student_account
    token = create_access_token(
        subject=user.username,
        role=user.role.value,
        user_id=user.user_id,
        student_id=student.student_id,
    )
    return {"Authorization": f"Bearer {token}"}
