"""Role-Based Access Control (RBAC) and student ownership tests."""

import pytest
from fastapi.testclient import TestClient

from app.models.course import Course
from app.models.student import Student
from app.models.user import User


@pytest.mark.authz
def test_student_can_view_own_profile_and_courses(
    client: TestClient,
    student_headers: dict[str, str],
    student_account: tuple[Student, User],
    sample_course: Course,
) -> None:
    student, _ = student_account

    own_resp = client.get(
        f"/api/v1/students/{student.student_id}",
        headers=student_headers,
    )
    assert own_resp.status_code == 200
    assert own_resp.json()["student_id"] == student.student_id

    courses_resp = client.get("/api/v1/courses", headers=student_headers)
    assert courses_resp.status_code == 200

    course_detail_resp = client.get(
        f"/api/v1/courses/{sample_course.course_id}",
        headers=student_headers,
    )
    assert course_detail_resp.status_code == 200


@pytest.mark.authz
def test_student_cannot_access_other_student_record(
    client: TestClient,
    student_headers: dict[str, str],
    other_student_account: tuple[Student, User],
) -> None:
    other_student, _ = other_student_account
    resp = client.get(
        f"/api/v1/students/{other_student.student_id}",
        headers=student_headers,
    )
    assert resp.status_code == 403


@pytest.mark.authz
def test_student_cannot_access_admin_endpoints(
    client: TestClient,
    student_headers: dict[str, str],
    student_account: tuple[Student, User],
    sample_course: Course,
    second_course: Course,
) -> None:
    student, _ = student_account

    assert client.get("/api/v1/students", headers=student_headers).status_code == 403
    assert (
        client.post(
            "/api/v1/students",
            headers=student_headers,
            json={
                "full_name": "Unauthorized Add",
                "email": "unauth@educore.example.com",
                "phone": "+919876543219",
                "course_id": sample_course.course_id,
            },
        ).status_code
        == 403
    )
    assert (
        client.put(
            f"/api/v1/students/{student.student_id}",
            headers=student_headers,
            json={"full_name": "Changed Name"},
        ).status_code
        == 403
    )
    assert (
        client.patch(
            f"/api/v1/students/{student.student_id}/course",
            headers=student_headers,
            json={"course_id": second_course.course_id},
        ).status_code
        == 403
    )
    assert (
        client.delete(
            f"/api/v1/students/{student.student_id}", headers=student_headers
        ).status_code
        == 403
    )

    assert (
        client.post(
            "/api/v1/courses",
            headers=student_headers,
            json={
                "course_name": "Unauthorized Course",
                "course_code": "UNAUTH-1",
                "course_duration": 4,
                "duration_unit": "weeks",
            },
        ).status_code
        == 403
    )
    assert (
        client.put(
            f"/api/v1/courses/{sample_course.course_id}",
            headers=student_headers,
            json={"course_name": "Hacked Course"},
        ).status_code
        == 403
    )
    assert (
        client.delete(
            f"/api/v1/courses/{sample_course.course_id}", headers=student_headers
        ).status_code
        == 403
    )
    assert (
        client.get(
            f"/api/v1/courses/{sample_course.course_id}/students",
            headers=student_headers,
        ).status_code
        == 403
    )
    assert (
        client.get("/api/v1/courses/stats/enrollment", headers=student_headers).status_code
        == 403
    )


@pytest.mark.authz
def test_unauthenticated_requests_return_401(
    client: TestClient,
    sample_course: Course,
    student_account: tuple[Student, User],
) -> None:
    student, _ = student_account

    protected_calls = [
        ("GET", "/api/v1/auth/me"),
        ("GET", "/api/v1/students"),
        ("GET", f"/api/v1/students/{student.student_id}"),
        ("DELETE", f"/api/v1/students/{student.student_id}"),
        ("GET", "/api/v1/courses"),
        ("GET", f"/api/v1/courses/{sample_course.course_id}"),
        ("GET", f"/api/v1/courses/{sample_course.course_id}/students"),
        ("GET", "/api/v1/courses/stats/enrollment"),
        ("DELETE", f"/api/v1/courses/{sample_course.course_id}"),
    ]
    for method, url in protected_calls:
        resp = client.request(method, url)
        assert resp.status_code == 401, f"Expected 401 for {method} {url}, got {resp.status_code}"
