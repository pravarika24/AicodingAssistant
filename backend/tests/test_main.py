"""Smoke tests for the FastAPI app's simple endpoints."""
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient

from app.main import app


def test_root_serves_frontend_page() -> None:
    with TestClient(app) as client:
        resp = client.get("/")
    assert resp.status_code == 200
    assert "text/html" in resp.headers["content-type"]
    assert "Smart Code Review Assistant" in resp.text


def test_api_info() -> None:
    with TestClient(app) as client:
        resp = client.get("/api")
    assert resp.status_code == 200
    body = resp.json()
    assert body["name"] == "Smart Code Review Assistant"
    assert "review_by_url_endpoint" in body


def test_health() -> None:
    with TestClient(app) as client:
        resp = client.get("/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert "ollama_reachable" in body


def test_review_by_url_rejects_non_pr_url() -> None:
    with TestClient(app) as client:
        resp = client.post("/review-by-url", json={"pr_url": "https://example.com/not-a-pr"})
    assert resp.status_code == 422
    assert "pull request" in resp.json()["detail"].lower()


def test_review_by_url_parses_and_delegates_to_service() -> None:
    fake_response = {
        "pull_request": {
            "title": "t",
            "author": "a",
            "base_branch": "main",
            "head_branch": "feature",
            "state": "open",
            "additions": 1,
            "deletions": 0,
            "changed_files": 1,
            "html_url": "https://github.com/octocat/Hello-World/pull/1",
        },
        "model_used": "phi3:mini",
        "file_reviews": [],
        "summary": "Reviewed 0 file(s), skipped 0 file(s) out of 0 total changed files.",
    }

    with patch("app.main.ReviewService.review_pull_request", new=AsyncMock(return_value=fake_response)):
        with TestClient(app) as client:
            resp = client.post(
                "/review-by-url",
                json={"pr_url": "https://github.com/octocat/Hello-World/pull/1"},
            )

    assert resp.status_code == 200
