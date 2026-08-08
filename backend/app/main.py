"""Smart Code Review Assistant — FastAPI app.

Analyzes GitHub pull requests and returns AI-generated code review
suggestions. GitHub access is free (optionally token-authenticated for a
higher rate limit); AI suggestions come from a locally-running Ollama
model, so this project has zero recurring API cost.
"""
from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.ai_review import AIReviewer
from app.config import Settings, get_settings
from app.github_client import GitHubAPIError, GitHubClient
from app.pr_url import InvalidPullRequestUrlError, parse_pull_request_url
from app.review_service import ReviewService
from app.schemas import HealthResponse, ReviewRequest, ReviewResponse, ReviewUrlRequest

_state: dict = {}
_STATIC_DIR = Path(__file__).parent / "static"


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    _state["github_client"] = GitHubClient(settings)
    _state["ai_reviewer"] = AIReviewer(settings)
    yield
    await _state["github_client"].aclose()
    await _state["ai_reviewer"].aclose()


app = FastAPI(
    title="Smart Code Review Assistant",
    description="AI-powered GitHub pull request review, using a free local LLM (Ollama).",
    version="0.1.0",
    lifespan=lifespan,
)

app.mount("/static", StaticFiles(directory=_STATIC_DIR), name="static")


def get_github_client() -> GitHubClient:
    return _state["github_client"]


def get_ai_reviewer() -> AIReviewer:
    return _state["ai_reviewer"]


def get_review_service(
    settings: Settings = Depends(get_settings),
    github_client: GitHubClient = Depends(get_github_client),
    ai_reviewer: AIReviewer = Depends(get_ai_reviewer),
) -> ReviewService:
    return ReviewService(settings, github_client, ai_reviewer)


@app.get("/health", response_model=HealthResponse)
async def health(
    settings: Settings = Depends(get_settings),
    ai_reviewer: AIReviewer = Depends(get_ai_reviewer),
) -> HealthResponse:
    reachable = await ai_reviewer.is_reachable()
    return HealthResponse(status="ok", ollama_reachable=reachable, ollama_model=settings.ollama_model)


@app.post("/review", response_model=ReviewResponse)
async def review_pull_request(
    request: ReviewRequest,
    service: ReviewService = Depends(get_review_service),
) -> ReviewResponse:
    try:
        return await service.review_pull_request(request.owner, request.repo, request.pull_number)
    except GitHubAPIError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc


@app.post("/review-by-url", response_model=ReviewResponse)
async def review_pull_request_by_url(
    request: ReviewUrlRequest,
    service: ReviewService = Depends(get_review_service),
) -> ReviewResponse:
    """Same as /review, but takes a pasted PR link instead of owner/repo/number."""
    try:
        owner, repo, pull_number = parse_pull_request_url(request.pr_url)
    except InvalidPullRequestUrlError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    try:
        return await service.review_pull_request(owner, repo, pull_number)
    except GitHubAPIError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc


@app.get("/api")
async def api_info() -> dict:
    return {
        "name": "Smart Code Review Assistant",
        "docs": "/docs",
        "health": "/health",
        "review_endpoint": "POST /review {owner, repo, pull_number}",
        "review_by_url_endpoint": "POST /review-by-url {pr_url}",
    }


@app.get("/")
async def root() -> FileResponse:
    return FileResponse(_STATIC_DIR / "index.html")
