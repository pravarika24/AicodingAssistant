"""AI-powered code review suggestions via a local Ollama model.

This intentionally does NOT use OpenAI (paid, per-token billed). Ollama
runs an open-source model (e.g. codellama, llama3) entirely on your own
machine: no API key, no per-request cost, no usage caps.

Install once:
    https://ollama.com/download
    ollama pull codellama
    ollama serve   # starts the local API at http://localhost:11434
"""
from __future__ import annotations

import httpx

from app.config import Settings

REVIEW_SYSTEM_PROMPT = (
    "You are a senior software engineer performing a concise, constructive code review "
    "of a single file's diff from a GitHub pull request. Point out real bugs, security "
    "issues, readability problems, and missing edge cases. Suggest concrete improvements. "
    "Be brief: use short bullet points, no more than 6. If the diff looks fine, say so."
)


class OllamaUnavailableError(RuntimeError):
    pass


class AIReviewer:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._client = httpx.AsyncClient(
            base_url=settings.ollama_base_url, timeout=settings.ollama_timeout_seconds
        )

    async def aclose(self) -> None:
        await self._client.aclose()

    async def is_reachable(self) -> bool:
        try:
            resp = await self._client.get("/api/tags", timeout=3.0)
            return resp.status_code == 200
        except httpx.HTTPError:
            return False

    async def review_diff(self, filename: str, patch: str) -> str:
        prompt = (
            f"{REVIEW_SYSTEM_PROMPT}\n\n"
            f"File: {filename}\n"
            f"Diff (unified patch format):\n```diff\n{patch}\n```\n\n"
            "Review:"
        )
        try:
            resp = await self._client.post(
                "/api/generate",
                json={
                    "model": self._settings.ollama_model,
                    "prompt": prompt,
                    "stream": False,
                },
            )
        except httpx.ConnectError as exc:
            raise OllamaUnavailableError(
                "Could not reach Ollama. Is it running? Start it with `ollama serve` "
                f"(expected at {self._settings.ollama_base_url})."
            ) from exc
        except httpx.TimeoutException as exc:
            raise OllamaUnavailableError(
                f"Ollama did not respond within {self._settings.ollama_timeout_seconds}s. "
                "The model may be slow on this diff/hardware — try a smaller diff, a "
                "lighter model, or raise OLLAMA_TIMEOUT_SECONDS."
            ) from exc

        if resp.status_code != 200:
            raise OllamaUnavailableError(f"Ollama returned {resp.status_code}: {resp.text}")

        data = resp.json()
        return data.get("response", "").strip() or "(no suggestions returned by model)"
