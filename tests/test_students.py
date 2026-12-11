"""Student management positive and negative tests."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.course import Course
from app.models.student import Student
from app.models.user import User


@pytest.mark.positive
def test_create_multiple_students_in_same_course(
    client: TestClient, admin_headers: dict[str, str], sample_course: Course
) -> None:
    resp1 = client.post(
        "/api/v1/students",
        headers=admin_headers,
        json={
            "full_name": "Neha Joshi",
            "email": "neha.joshi@educore.example.com",
            "phone": "+919811112222",
            "course_id": sample_course.course_id,
        },
    )
    resp2 = client.post(
        "/api/v1/students",
        headers=admin_headers,
        json={
            "full_name": "Vikram Rao",
            "email": "vikram.rao@educore.example.com",
            "phone": "9811113333",
            "course_id": sample_course.course_id,
            "username": "vikram.rao",
            "password": "StudentPass123!",
        },
    )
    assert resp1.status_code == 201
    assert resp2.status_code == 201
    assert resp1.json()["course"]["course_code"] == sample_course.course_code
    assert resp2.json()["course"]["course_id"] == sample_course.course_id


@pytest.mark.positive
def test_retrieve_students_search_filter_sort_pagination(
    client: TestClient,
    admin_headers: dict[str, str],
    sample_course: Course,
    second_course: Course,
    student_account: tuple[Student, User],
    other_student_account: tuple[Student, User],
) -> None:
    client.post(
        "/api/v1/students",
        headers=admin_headers,
        json={
            "full_name": "Kabir Sen",
            "email": "kabir.sen@educore.example.com",
            "phone": "+919811114444",
            "course_id": second_course.course_id,
        },
    )

    list_resp = client.get(
        f"/api/v1/students?course_id={sample_course.course_id}&sort_by=full_name&sort_order=desc",
        headers=admin_headers,
    )
    assert list_resp.status_code == 200
    data = list_resp.json()
    assert data["pagination"]["total_items"] == 2
    assert data["items"][0]["full_name"] == "Diya Kulkarni"

    search_resp = client.get(
        "/api/v1/students?search=kabir",
        headers=admin_headers,
    )
    assert search_resp.status_code == 200
    assert len(search_resp.json()["items"]) == 1
    assert search_resp.json()["items"][0]["course"]["course_id"] == second_course.course_id


@pytest.mark.positive
def test_update_student_preserves_course_and_other_students(
    client: TestClient,
    admin_headers: dict[str, str],
    db_session: Session,
    student_account: tuple[Student, User],
    other_student_account: tuple[Student, User],
) -> None:
    student, _ = student_account
    other_student, _ = other_student_account

    resp = client.put(
        f"/api/v1/students/{student.student_id}",
        headers=admin_headers,
        json={
            "full_name": "Aarav S. Mehta",
            "email": "aarav.updated@educore.example.com",
            "phone": "+919900001111",
        },
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["full_name"] == "Aarav S. Mehta"
    assert data["email"] == "aarav.updated@educore.example.com"
    assert data["course_id"] == student.course_id

    # Linked user email stays in sync
    db_session.expire_all()
    db_session.rollback()
    refreshed_user = db_session.scalar(
        select(User).where(User.student_id == student.student_id)
    )
    assert refreshed_user is not None
    assert refreshed_user.email == "aarav.updated@educore.example.com"

    # Other student unaffected
    other_check = client.get(
        f"/api/v1/students/{other_student.student_id}",
        headers=admin_headers,
    )
    assert other_check.status_code == 200
    assert other_check.json()["full_name"] == other_student.full_name


@pytest.mark.positive
def test_reassign_student_course_success(
    client: TestClient,
    admin_headers: dict[str, str],
    student_account: tuple[Student, User],
    second_course: Course,
) -> None:
    student, _ = student_account
    resp = client.patch(
        f"/api/v1/students/{student.student_id}/course",
        headers=admin_headers,
        json={"course_id": second_course.course_id},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["course_id"] == second_course.course_id
    assert data["course"]["course_code"] == second_course.course_code


@pytest.mark.positive
def test_delete_student_safely_preserves_course_and_siblings(
    client: TestClient,
    admin_headers: dict[str, str],
    sample_course: Course,
    student_account: tuple[Student, User],
    other_student_account: tuple[Student, User],
) -> None:
    student, _ = student_account
    other_student, _ = other_student_account

    del_resp = client.delete(
        f"/api/v1/students/{student.student_id}",
        headers=admin_headers,
    )
    assert del_resp.status_code == 204

    course_resp = client.get(
        f"/api/v1/courses/{sample_course.course_id}",
        headers=admin_headers,
    )
    assert course_resp.status_code == 200
    assert course_resp.json()["enrolled_students_count"] == 1

    sibling_resp = client.get(
        f"/api/v1/students/{other_student.student_id}",
        headers=admin_headers,
    )
    assert sibling_resp.status_code == 200


@pytest.mark.positive
def test_delete_student_restrict_if_enrolled_option(
    client: TestClient,
    admin_headers: dict[str, str],
    student_account: tuple[Student, User],
) -> None:
    student, _ = student_account

    restricted_resp = client.delete(
        f"/api/v1/students/{student.student_id}?restrict_if_enrolled=true",
        headers=admin_headers,
    )
    assert restricted_resp.status_code == 409
    assert "enrolled" in restricted_resp.json()["error"]["message"].lower()

    # Student remains intact after restricted attempt
    check_resp = client.get(
        f"/api/v1/students/{student.student_id}", headers=admin_headers
    )
    assert check_resp.status_code == 200

    # Default cascade/safe delete succeeds
    safe_del_resp = client.delete(
        f"/api/v1/students/{student.student_id}", headers=admin_headers
    )
    assert safe_del_resp.status_code == 204


@pytest.mark.negative
def test_register_student_duplicate_email_and_invalid_course_rejected(
    client: TestClient,
    admin_headers: dict[str, str],
    sample_course: Course,
    student_account: tuple[Student, User],
) -> None:
    student, _ = student_account

    dup_resp = client.post(
        "/api/v1/students",
        headers=admin_headers,
        json={
            "full_name": "Duplicate Email Student",
            "email": student.email,
            "phone": "+919876543255",
            "course_id": sample_course.course_id,
        },
    )
    assert dup_resp.status_code == 409

    bad_course_resp = client.post(
        "/api/v1/students",
        headers=admin_headers,
        json={
            "full_name": "Invalid Course Student",
            "email": "valid.new@educore.example.com",
            "phone": "+919876543256",
            "course_id": 99999,
        },
    )
    assert bad_course_resp.status_code == 404


@pytest.mark.negative
def test_student_validation_policies_reject_invalid_inputs(
    client: TestClient, admin_headers: dict[str, str], sample_course: Course
) -> None:
    bad_email = client.post(
        "/api/v1/students",
        headers=admin_headers,
        json={
            "full_name": "Valid Name",
            "email": "not-an-email",
            "phone": "+919876543210",
            "course_id": sample_course.course_id,
        },
    )
    assert bad_email.status_code == 422

    bad_phone = client.post(
        "/api/v1/students",
        headers=admin_headers,
        json={
            "full_name": "Valid Name",
            "email": "valid1@educore.example.com",
            "phone": "12345",
            "course_id": sample_course.course_id,
        },
    )
    assert bad_phone.status_code == 422

    bad_name = client.post(
        "/api/v1/students",
        headers=admin_headers,
        json={
            "full_name": "12345!!!",
            "email": "valid2@educore.example.com",
            "phone": "+919876543210",
            "course_id": sample_course.course_id,
        },
    )
    assert bad_name.status_code == 422

    missing_fields = client.post(
        "/api/v1/students",
        headers=admin_headers,
        json={"full_name": "Incomplete"},
    )
    assert missing_fields.status_code == 422


@pytest.mark.negative
def test_invalid_student_id_and_course_reassignment_errors(
    client: TestClient,
    admin_headers: dict[str, str],
    student_account: tuple[Student, User],
) -> None:
    student, _ = student_account

    missing_student = client.get("/api/v1/students/999999", headers=admin_headers)
    assert missing_student.status_code == 404

    bad_reassign_course = client.patch(
        f"/api/v1/students/{student.student_id}/course",
        headers=admin_headers,
        json={"course_id": 888888},
    )
    assert bad_reassign_course.status_code == 404

    bad_reassign_student = client.patch(
        "/api/v1/students/999999/course",
        headers=admin_headers,
        json={"course_id": student.course_id},
    )
    assert bad_reassign_student.status_code == 404
