"""Authentication and JWT security tests."""

from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.security import create_access_token, hash_password
from app.models.course import Course
from app.models.student import Student
from app.models.user import User, UserRole


@pytest.mark.positive
def test_register_student_account_success(
    client: TestClient, db_session: Session, sample_course: Course
) -> None:
    response = client.post(
        "/api/v1/auth/register",
        json={
            "username": "rohan.verma",
            "email": "Rohan.Verma@educore.example.com",
            "password": "StrongPass123!",
            "full_name": "Rohan Verma",
            "phone": "+91 98765-43219",
            "course_id": sample_course.course_id,
            "date_of_birth": "2001-03-15",
            "address": "12 MG Road, Pune",
        },
    )
    assert response.status_code == 201
    data = response.json()
    assert data["username"] == "rohan.verma"
    assert data["email"] == "rohan.verma@educore.example.com"
    assert data["role"] == "student"
    assert data["is_active"] is True
    assert "password_hash" not in data
    assert data["student"]["full_name"] == "Rohan Verma"
    assert data["student"]["phone"] == "+919876543219"
    assert data["student"]["course"]["course_code"] == sample_course.course_code

    db_session.expire_all()
    db_session.rollback()
    assert db_session.scalar(select(func.count(Student.student_id))) == 1
    assert db_session.scalar(select(func.count(User.user_id))) == 1


@pytest.mark.positive
def test_login_by_username_and_email_success(
    client: TestClient, student_account: tuple[Student, User]
) -> None:
    _, user = student_account

    resp_username = client.post(
        "/api/v1/auth/login",
        json={"username": user.username, "password": "StudentPass123!"},
    )
    assert resp_username.status_code == 200
    body = resp_username.json()
    assert body["token_type"] == "bearer"
    assert body["access_token"]
    assert "password_hash" not in body["user"]

    resp_email = client.post(
        "/api/v1/auth/login",
        json={"username": user.email, "password": "StudentPass123!"},
    )
    assert resp_email.status_code == 200
    assert resp_email.json()["user"]["user_id"] == user.user_id


@pytest.mark.positive
def test_get_me_returns_profile_without_password_hash(
    client: TestClient,
    student_headers: dict[str, str],
    student_account: tuple[Student, User],
) -> None:
    student, user = student_account
    response = client.get("/api/v1/auth/me", headers=student_headers)
    assert response.status_code == 200
    data = response.json()
    assert data["user_id"] == user.user_id
    assert data["student_id"] == student.student_id
    assert "password_hash" not in data
    assert data["student"]["course"]["course_id"] == student.course_id


@pytest.mark.negative
def test_register_admin_role_rejected_prevents_privilege_escalation(
    client: TestClient, db_session: Session, sample_course: Course
) -> None:
    response = client.post(
        "/api/v1/auth/register",
        json={
            "username": "evil.admin",
            "email": "evil@educore.example.com",
            "password": "StrongPass123!",
            "full_name": "Evil Admin",
            "phone": "+919876543299",
            "course_id": sample_course.course_id,
            "role": "admin",
        },
    )
    assert response.status_code == 403
    db_session.expire_all()
    db_session.rollback()
    assert db_session.scalar(select(func.count(User.user_id))) == 0
    assert db_session.scalar(select(func.count(Student.student_id))) == 0


@pytest.mark.negative
def test_register_invalid_course_rolls_back_atomically(
    client: TestClient, db_session: Session
) -> None:
    response = client.post(
        "/api/v1/auth/register",
        json={
            "username": "orphan.user",
            "email": "orphan@educore.example.com",
            "password": "StrongPass123!",
            "full_name": "Orphan User",
            "phone": "+919876543288",
            "course_id": 99999,
        },
    )
    assert response.status_code == 404
    db_session.expire_all()
    db_session.rollback()
    assert db_session.scalar(select(func.count(Student.student_id))) == 0
    assert db_session.scalar(select(func.count(User.user_id))) == 0


@pytest.mark.negative
def test_login_invalid_credentials_returns_401(
    client: TestClient, admin_user: User
) -> None:
    resp_wrong_pw = client.post(
        "/api/v1/auth/login",
        json={"username": admin_user.username, "password": "WrongPassword1!"},
    )
    assert resp_wrong_pw.status_code == 401

    resp_missing = client.post(
        "/api/v1/auth/login",
        json={"username": "nonexistent_user", "password": "SomePassword1!"},
    )
    assert resp_missing.status_code == 401


@pytest.mark.negative
def test_expired_and_tampered_jwt_rejected(
    client: TestClient, admin_user: User
) -> None:
    expired_token = create_access_token(
        subject=admin_user.username,
        role=admin_user.role.value,
        user_id=admin_user.user_id,
        expires_delta=timedelta(minutes=-5),
    )
    resp_expired = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {expired_token}"},
    )
    assert resp_expired.status_code == 401
    assert "expired" in resp_expired.json()["error"]["message"].lower()

    resp_tampered = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": "Bearer tampered.jwt.token"},
    )
    assert resp_tampered.status_code == 401


@pytest.mark.negative
def test_missing_token_returns_401(client: TestClient) -> None:
    response = client.get("/api/v1/auth/me")
    assert response.status_code == 401


@pytest.mark.negative
def test_inactive_user_cannot_login_or_access_endpoints(
    client: TestClient, db_session: Session
) -> None:
    inactive_admin = User(
        username="disabled_admin",
        email="disabled@educore.example.com",
        password_hash=hash_password("DisabledPass123!"),
        role=UserRole.ADMIN,
        student_id=None,
        is_active=False,
    )
    db_session.add(inactive_admin)
    db_session.commit()
    db_session.refresh(inactive_admin)

    login_resp = client.post(
        "/api/v1/auth/login",
        json={"username": "disabled_admin", "password": "DisabledPass123!"},
    )
    assert login_resp.status_code == 403

    token = create_access_token(
        subject=inactive_admin.username,
        role=inactive_admin.role.value,
        user_id=inactive_admin.user_id,
    )
    me_resp = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert me_resp.status_code == 403
