"""Parse a pasted GitHub pull request URL into (owner, repo, pull_number).

Accepts the forms people actually paste, e.g.:
    https://github.com/owner/repo/pull/123
    https://github.com/owner/repo/pull/123/files
    http://github.com/owner/repo/pull/123#discussion_r123
    github.com/owner/repo/pull/123
    www.github.com/owner/repo/pull/123/
"""
from __future__ import annotations

import re

_PR_URL_RE = re.compile(
    r"^(?:https?://)?(?:www\.)?github\.com/"
    r"(?P<owner>[A-Za-z0-9](?:[A-Za-z0-9-]*[A-Za-z0-9])?)/"
    r"(?P<repo>[A-Za-z0-9_.-]+?)/"
    r"pull/(?P<pull_number>\d+)"
    r"(?:[/#?].*)?$"
)


class InvalidPullRequestUrlError(ValueError):
    pass


def parse_pull_request_url(url: str) -> tuple[str, str, int]:
    """Return (owner, repo, pull_number) or raise InvalidPullRequestUrlError."""
    match = _PR_URL_RE.match(url.strip())
    if not match:
        raise InvalidPullRequestUrlError(
            "That doesn't look like a GitHub pull request URL. Expected something like "
            "https://github.com/owner/repo/pull/123"
        )
    return match["owner"], match["repo"], int(match["pull_number"])
