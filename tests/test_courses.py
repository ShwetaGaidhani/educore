"""Course management positive and negative tests."""

import pytest
from fastapi.testclient import TestClient

from app.models.course import Course
from app.models.student import Student
from app.models.user import User


@pytest.mark.positive
def test_create_course_success(
    client: TestClient, admin_headers: dict[str, str]
) -> None:
    response = client.post(
        "/api/v1/courses",
        headers=admin_headers,
        json={
            "course_name": "Distributed Systems Architecture",
            "course_code": "cs-ds-401",
            "course_duration": 8,
            "duration_unit": "weeks",
            "description": "Consensus, replication, and fault tolerance.",
        },
    )
    assert response.status_code == 201
    data = response.json()
    assert data["course_name"] == "Distributed Systems Architecture"
    assert data["course_code"] == "CS-DS-401"
    assert data["course_duration"] == 8
    assert data["duration_unit"] == "weeks"
    assert data["enrolled_students_count"] == 0


@pytest.mark.positive
def test_list_courses_with_enrollment_counts_search_sort_pagination(
    client: TestClient,
    admin_headers: dict[str, str],
    sample_course: Course,
    second_course: Course,
    student_account: tuple[Student, User],
    other_student_account: tuple[Student, User],
) -> None:
    resp = client.get(
        "/api/v1/courses?sort_by=course_code&sort_order=asc&page=1&size=10",
        headers=admin_headers,
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["pagination"]["total_items"] == 2
    by_code = {c["course_code"]: c for c in data["items"]}
    assert by_code[sample_course.course_code]["enrolled_students_count"] == 2
    assert by_code[second_course.course_code]["enrolled_students_count"] == 0

    search_resp = client.get(
        "/api/v1/courses?search=DB-SQL",
        headers=admin_headers,
    )
    assert search_resp.status_code == 200
    assert len(search_resp.json()["items"]) == 1
    assert search_resp.json()["items"][0]["course_code"] == second_course.course_code


@pytest.mark.positive
def test_get_course_with_enrolled_students(
    client: TestClient,
    admin_headers: dict[str, str],
    sample_course: Course,
    student_account: tuple[Student, User],
    other_student_account: tuple[Student, User],
) -> None:
    resp = client.get(
        f"/api/v1/courses/{sample_course.course_id}/students",
        headers=admin_headers,
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["enrolled_students_count"] == 2
    assert len(data["students"]) == 2


@pytest.mark.positive
def test_update_and_delete_empty_course_success(
    client: TestClient, admin_headers: dict[str, str], second_course: Course
) -> None:
    update_resp = client.put(
        f"/api/v1/courses/{second_course.course_id}",
        headers=admin_headers,
        json={
            "course_name": "Advanced Database Engineering",
            "course_duration": 14,
        },
    )
    assert update_resp.status_code == 200
    assert update_resp.json()["course_name"] == "Advanced Database Engineering"
    assert update_resp.json()["course_duration"] == 14

    del_resp = client.delete(
        f"/api/v1/courses/{second_course.course_id}",
        headers=admin_headers,
    )
    assert del_resp.status_code == 204

    get_resp = client.get(
        f"/api/v1/courses/{second_course.course_id}",
        headers=admin_headers,
    )
    assert get_resp.status_code == 404


@pytest.mark.positive
def test_enrollment_statistics_endpoint(
    client: TestClient,
    admin_headers: dict[str, str],
    sample_course: Course,
    second_course: Course,
    student_account: tuple[Student, User],
) -> None:
    resp = client.get("/api/v1/courses/stats/enrollment", headers=admin_headers)
    assert resp.status_code == 200
    data = resp.json()
    assert data["total_courses"] == 2
    assert data["total_students"] == 1


@pytest.mark.negative
def test_duplicate_course_code_rejected(
    client: TestClient, admin_headers: dict[str, str], sample_course: Course
) -> None:
    resp = client.post(
        "/api/v1/courses",
        headers=admin_headers,
        json={
            "course_name": "Duplicate Course",
            "course_code": sample_course.course_code.lower(),
            "course_duration": 3,
            "duration_unit": "months",
        },
    )
    assert resp.status_code == 409


@pytest.mark.negative
def test_invalid_course_payloads_rejected(
    client: TestClient, admin_headers: dict[str, str]
) -> None:
    neg_duration = client.post(
        "/api/v1/courses",
        headers=admin_headers,
        json={
            "course_name": "Bad Duration",
            "course_code": "BAD-01",
            "course_duration": -4,
            "duration_unit": "months",
        },
    )
    assert neg_duration.status_code == 422

    empty_name = client.post(
        "/api/v1/courses",
        headers=admin_headers,
        json={
            "course_name": "   ",
            "course_code": "BAD-02",
            "course_duration": 4,
            "duration_unit": "weeks",
        },
    )
    assert empty_name.status_code == 422

    bad_unit = client.post(
        "/api/v1/courses",
        headers=admin_headers,
        json={
            "course_name": "Bad Unit",
            "course_code": "BAD-03",
            "course_duration": 4,
            "duration_unit": "years",
        },
    )
    assert bad_unit.status_code == 422


@pytest.mark.negative
def test_delete_course_with_enrolled_students_rejected(
    client: TestClient,
    admin_headers: dict[str, str],
    sample_course: Course,
    student_account: tuple[Student, User],
) -> None:
    resp = client.delete(
        f"/api/v1/courses/{sample_course.course_id}",
        headers=admin_headers,
    )
    assert resp.status_code == 409
    assert "enrolled" in resp.json()["error"]["message"].lower()


@pytest.mark.negative
def test_get_nonexistent_course_returns_404(
    client: TestClient, admin_headers: dict[str, str]
) -> None:
    resp = client.get("/api/v1/courses/999999", headers=admin_headers)
    assert resp.status_code == 404
