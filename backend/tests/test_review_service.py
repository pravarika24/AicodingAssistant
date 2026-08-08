"""Unit tests for ReviewService, with GitHub and Ollama both mocked out
(no network calls, no cost, no dependency on a running Ollama instance).
"""
from unittest.mock import AsyncMock

import pytest

from app.config import Settings
from app.review_service import ReviewService


def make_settings(**overrides) -> Settings:
    return Settings(**{"max_files_per_review": 15, "max_diff_chars_per_file": 6000, **overrides})


@pytest.fixture
def fake_pr() -> dict:
    return {
        "title": "Add feature X",
        "user": {"login": "octocat"},
        "base": {"ref": "main"},
        "head": {"ref": "feature-x"},
        "state": "open",
        "additions": 10,
        "deletions": 2,
        "changed_files": 2,
        "html_url": "https://github.com/octocat/hello-world/pull/1",
    }


@pytest.fixture
def fake_files() -> list[dict]:
    return [
        {
            "filename": "app/main.py",
            "status": "modified",
            "additions": 8,
            "deletions": 1,
            "patch": "@@ -1,3 +1,4 @@\n+print('hi')",
        },
        {
            "filename": "assets/logo.png",
            "status": "added",
            "additions": 0,
            "deletions": 0,
            "patch": None,
        },
    ]


@pytest.mark.asyncio
async def test_review_pull_request_reviews_text_files_and_skips_binaries(fake_pr, fake_files):
    github_client = AsyncMock()
    github_client.get_pull_request.return_value = fake_pr
    github_client.get_pull_request_files.return_value = fake_files

    ai_reviewer = AsyncMock()
    ai_reviewer.review_diff.return_value = "- Looks good overall."

    service = ReviewService(make_settings(), github_client, ai_reviewer)
    result = await service.review_pull_request("octocat", "hello-world", 1)

    assert result.pull_request.title == "Add feature X"
    assert len(result.file_reviews) == 2

    reviewed = next(f for f in result.file_reviews if f.filename == "app/main.py")
    assert reviewed.skipped is False
    assert reviewed.ai_suggestions == "- Looks good overall."

    skipped = next(f for f in result.file_reviews if f.filename == "assets/logo.png")
    assert skipped.skipped is True
    assert "not reviewed" in skipped.skip_reason.lower()

    ai_reviewer.review_diff.assert_awaited_once()


@pytest.mark.asyncio
async def test_review_pull_request_respects_max_files_limit(fake_pr, fake_files):
    github_client = AsyncMock()
    github_client.get_pull_request.return_value = fake_pr
    github_client.get_pull_request_files.return_value = fake_files

    ai_reviewer = AsyncMock()
    ai_reviewer.review_diff.return_value = "ok"

    service = ReviewService(make_settings(max_files_per_review=0), github_client, ai_reviewer)
    result = await service.review_pull_request("octocat", "hello-world", 1)

    assert all(f.skipped for f in result.file_reviews)
    ai_reviewer.review_diff.assert_not_awaited()
