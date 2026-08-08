"""Thin async wrapper around the GitHub REST API (free tier).

Uses only unauthenticated-friendly endpoints. Passing a personal access
token via GITHUB_TOKEN raises the rate limit from 60/hr to 5,000/hr but
is not required and costs nothing either way.
"""
from __future__ import annotations

import httpx

from app.config import Settings


class GitHubAPIError(RuntimeError):
    def __init__(self, status_code: int, message: str) -> None:
        super().__init__(f"GitHub API error {status_code}: {message}")
        self.status_code = status_code


class GitHubClient:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        headers = {"Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28"}
        if settings.github_token:
            headers["Authorization"] = f"Bearer {settings.github_token}"
        self._client = httpx.AsyncClient(base_url=settings.github_api_base_url, headers=headers, timeout=30.0)

    async def aclose(self) -> None:
        await self._client.aclose()

    async def get_pull_request(self, owner: str, repo: str, pull_number: int) -> dict:
        resp = await self._client.get(f"/repos/{owner}/{repo}/pulls/{pull_number}")
        self._raise_for_status(resp)
        return resp.json()

    async def get_pull_request_files(self, owner: str, repo: str, pull_number: int) -> list[dict]:
        files: list[dict] = []
        page = 1
        while True:
            resp = await self._client.get(
                f"/repos/{owner}/{repo}/pulls/{pull_number}/files",
                params={"per_page": 100, "page": page},
            )
            self._raise_for_status(resp)
            batch = resp.json()
            files.extend(batch)
            if len(batch) < 100:
                break
            page += 1
        return files

    @staticmethod
    def _raise_for_status(resp: httpx.Response) -> None:
        if resp.status_code >= 400:
            message = resp.json().get("message", resp.text) if resp.content else resp.text
            raise GitHubAPIError(resp.status_code, message)
