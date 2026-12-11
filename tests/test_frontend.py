"""Tests for serving the self-contained EduCore frontend and static assets."""

from fastapi.testclient import TestClient


def test_frontend_index_served(client: TestClient) -> None:
    """GET / should serve the frontend HTML entrypoint."""
    response = client.get("/")
    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]
    assert "EduCore" in response.text
    assert "/static/styles.css" in response.text
    assert "/static/app.js" in response.text


def test_frontend_styles_served(client: TestClient) -> None:
    """GET /static/styles.css should serve the local stylesheet."""
    response = client.get("/static/styles.css")
    assert response.status_code == 200
    assert "text/css" in response.headers["content-type"]
    assert "--bg-page" in response.text
    assert ".topbar" in response.text


def test_frontend_script_served(client: TestClient) -> None:
    """GET /static/app.js should serve the local ES6 application script."""
    response = client.get("/static/app.js")
    assert response.status_code == 200
    assert "javascript" in response.headers["content-type"]
    assert "/api/v1/auth/login" in response.text
    assert "/api/v1/courses/stats/enrollment" in response.text


def test_api_docs_and_health_remain_intact(client: TestClient) -> None:
    """Existing /health, /docs, /redoc, and /openapi.json routes remain untouched."""
    health = client.get("/health")
    assert health.status_code == 200
    assert health.json()["status"] == "healthy"

    assert client.get("/docs").status_code == 200
    assert client.get("/redoc").status_code == 200
    assert client.get("/openapi.json").status_code == 200
