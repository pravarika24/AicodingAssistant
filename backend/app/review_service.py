"""Orchestrates: fetch PR from GitHub -> run each changed file through the
local AI reviewer -> assemble a structured response.
"""
from __future__ import annotations

from app.ai_review import AIReviewer, OllamaUnavailableError
from app.config import Settings
from app.github_client import GitHubClient
from app.schemas import FileReview, PullRequestMeta, ReviewResponse

# File extensions we bother sending to the model. Binary / lockfiles / generated
# files waste tokens and rarely benefit from review.
REVIEWABLE_EXTENSIONS = {
    ".py", ".js", ".jsx", ".ts", ".tsx", ".java", ".go", ".rb", ".php",
    ".c", ".cpp", ".h", ".hpp", ".cs", ".rs", ".swift", ".kt", ".sql",
    ".sh", ".yml", ".yaml", ".json", ".html", ".css",
}


class ReviewService:
    def __init__(self, settings: Settings, github_client: GitHubClient, ai_reviewer: AIReviewer) -> None:
        self._settings = settings
        self._github = github_client
        self._ai = ai_reviewer

    async def review_pull_request(self, owner: str, repo: str, pull_number: int) -> ReviewResponse:
        pr = await self._github.get_pull_request(owner, repo, pull_number)
        files = await self._github.get_pull_request_files(owner, repo, pull_number)

        pr_meta = PullRequestMeta(
            title=pr["title"],
            author=pr["user"]["login"],
            base_branch=pr["base"]["ref"],
            head_branch=pr["head"]["ref"],
            state=pr["state"],
            additions=pr["additions"],
            deletions=pr["deletions"],
            changed_files=pr["changed_files"],
            html_url=pr["html_url"],
        )

        file_reviews: list[FileReview] = []
        reviewed_count = 0
        for f in files:
            filename = f["filename"]
            patch = f.get("patch")

            if reviewed_count >= self._settings.max_files_per_review:
                file_reviews.append(self._skipped(f, "Review file limit reached for this run"))
                continue
            if not self._is_reviewable(filename):
                file_reviews.append(self._skipped(f, "File type not reviewed (binary/generated/lockfile)"))
                continue
            if not patch:
                reason = "No textual diff available (e.g. binary or renamed-only)"
                file_reviews.append(self._skipped(f, reason))
                continue

            truncated_patch = patch[: self._settings.max_diff_chars_per_file]
            try:
                suggestions = await self._ai.review_diff(filename, truncated_patch)
            except OllamaUnavailableError as exc:
                suggestions = f"AI review unavailable: {exc}"

            file_reviews.append(
                FileReview(
                    filename=filename,
                    status=f["status"],
                    additions=f["additions"],
                    deletions=f["deletions"],
                    ai_suggestions=suggestions,
                )
            )
            reviewed_count += 1

        summary = self._build_summary(file_reviews)

        return ReviewResponse(
            pull_request=pr_meta,
            model_used=self._settings.ollama_model,
            file_reviews=file_reviews,
            summary=summary,
        )

    @staticmethod
    def _is_reviewable(filename: str) -> bool:
        return any(filename.endswith(ext) for ext in REVIEWABLE_EXTENSIONS)

    @staticmethod
    def _skipped(f: dict, reason: str) -> FileReview:
        return FileReview(
            filename=f["filename"],
            status=f["status"],
            additions=f["additions"],
            deletions=f["deletions"],
            ai_suggestions="",
            skipped=True,
            skip_reason=reason,
        )

    @staticmethod
    def _build_summary(file_reviews: list[FileReview]) -> str:
        reviewed = [r for r in file_reviews if not r.skipped]
        skipped = [r for r in file_reviews if r.skipped]
        return (
            f"Reviewed {len(reviewed)} file(s), skipped {len(skipped)} file(s) "
            f"out of {len(file_reviews)} total changed files."
        )
