"""Pydantic request/response models."""
from pydantic import BaseModel, Field


class ReviewRequest(BaseModel):
    owner: str = Field(..., description="GitHub repository owner, e.g. 'octocat'")
    repo: str = Field(..., description="GitHub repository name, e.g. 'hello-world'")
    pull_number: int = Field(..., description="Pull request number to review")


class ReviewUrlRequest(BaseModel):
    pr_url: str = Field(
        ...,
        description="A GitHub pull request URL, e.g. https://github.com/owner/repo/pull/123",
    )


class PullRequestMeta(BaseModel):
    title: str
    author: str
    base_branch: str
    head_branch: str
    state: str
    additions: int
    deletions: int
    changed_files: int
    html_url: str


class FileReview(BaseModel):
    filename: str
    status: str
    additions: int
    deletions: int
    ai_suggestions: str
    skipped: bool = False
    skip_reason: str | None = None


class ReviewResponse(BaseModel):
    pull_request: PullRequestMeta
    model_used: str
    file_reviews: list[FileReview]
    summary: str


class HealthResponse(BaseModel):
    status: str
    ollama_reachable: bool
    ollama_model: str
