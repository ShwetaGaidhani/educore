"""Edge cases and concurrency safety tests."""

from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient

from app.models.course import Course
from app.models.student import Student
from app.models.user import User


@pytest.mark.edge
def test_empty_student_and_course_lists(
    client: TestClient, admin_headers: dict[str, str]
) -> None:
    courses_resp = client.get("/api/v1/courses", headers=admin_headers)
    assert courses_resp.status_code == 200
    assert courses_resp.json()["items"] == []
    assert courses_resp.json()["pagination"]["total_items"] == 0

    students_resp = client.get("/api/v1/students", headers=admin_headers)
    assert students_resp.status_code == 200
    assert students_resp.json()["items"] == []
    assert students_resp.json()["pagination"]["total_items"] == 0


@pytest.mark.edge
def test_course_with_zero_students(
    client: TestClient, admin_headers: dict[str, str], sample_course: Course
) -> None:
    resp = client.get(
        f"/api/v1/courses/{sample_course.course_id}/students",
        headers=admin_headers,
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["enrolled_students_count"] == 0
    assert data["students"] == []


@pytest.mark.edge
def test_empty_search_results_and_invalid_pagination_or_sorting(
    client: TestClient, admin_headers: dict[str, str], sample_course: Course
) -> None:
    empty_search = client.get(
        "/api/v1/students?search=NoSuchStudentXYZ",
        headers=admin_headers,
    )
    assert empty_search.status_code == 200
    assert empty_search.json()["items"] == []
    assert empty_search.json()["pagination"]["total_pages"] == 0

    assert (
        client.get("/api/v1/students?page=0", headers=admin_headers).status_code == 422
    )
    assert (
        client.get("/api/v1/students?size=500", headers=admin_headers).status_code == 422
    )
    assert (
        client.get("/api/v1/students?sort_by=invalid_col", headers=admin_headers).status_code
        == 422
    )
    assert (
        client.get("/api/v1/courses?sort_order=sideways", headers=admin_headers).status_code
        == 422
    )


@pytest.mark.edge
def test_repeated_delete_requests_return_204_then_404(
    client: TestClient,
    admin_headers: dict[str, str],
    student_account: tuple[Student, User],
) -> None:
    student, _ = student_account

    first = client.delete(
        f"/api/v1/students/{student.student_id}", headers=admin_headers
    )
    assert first.status_code == 204

    second = client.delete(
        f"/api/v1/students/{student.student_id}", headers=admin_headers
    )
    assert second.status_code == 404


@pytest.mark.edge
def test_concurrent_registration_attempts_allow_only_one_winner(
    client: TestClient, sample_course: Course
) -> None:
    payload = {
        "username": "concurrent.student",
        "email": "concurrent@educore.example.com",
        "password": "Password123!",
        "full_name": "Concurrent Student",
        "phone": "+919876543290",
        "course_id": sample_course.course_id,
    }

    def attempt_register() -> int:
        resp = client.post("/api/v1/auth/register", json=payload)
        return resp.status_code

    with ThreadPoolExecutor(max_workers=4) as pool:
        statuses = list(pool.map(lambda _: attempt_register(), range(4)))

    assert statuses.count(201) == 1
    assert all(code in (201, 409) for code in statuses)


@pytest.mark.edge
def test_concurrent_course_reassignment_remains_consistent(
    client: TestClient,
    admin_headers: dict[str, str],
    student_account: tuple[Student, User],
    sample_course: Course,
    second_course: Course,
) -> None:
    student, _ = student_account
    targets = [second_course.course_id, sample_course.course_id, second_course.course_id]

    def reassign(target_id: int) -> int:
        resp = client.patch(
            f"/api/v1/students/{student.student_id}/course",
            headers=admin_headers,
            json={"course_id": target_id},
        )
        return resp.status_code

    with ThreadPoolExecutor(max_workers=3) as pool:
        statuses = list(pool.map(reassign, targets))

    assert all(code == 200 for code in statuses)

    final_resp = client.get(
        f"/api/v1/students/{student.student_id}",
        headers=admin_headers,
    )
    assert final_resp.status_code == 200
    assert final_resp.json()["course_id"] in (
        sample_course.course_id,
        second_course.course_id,
    )


@pytest.mark.positive
def test_health_endpoint(client: TestClient) -> None:
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "healthy"
    assert resp.json()["database"] == "connected"


@pytest.mark.positive
def test_mysql_url_normalization_for_cloud_paas() -> None:
    from app.core.config import normalize_mysql_url

    assert (
        normalize_mysql_url("mysql://user:pass@host:3306/railway")
        == "mysql+pymysql://user:pass@host:3306/railway"
    )
    assert (
        normalize_mysql_url("mysql+pymysql://user:pass@host:3306/db")
        == "mysql+pymysql://user:pass@host:3306/db"
    )
