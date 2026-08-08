import pytest

from app.pr_url import InvalidPullRequestUrlError, parse_pull_request_url


@pytest.mark.parametrize(
    "url,expected",
    [
        ("https://github.com/octocat/Hello-World/pull/1", ("octocat", "Hello-World", 1)),
        ("http://github.com/octocat/Hello-World/pull/1", ("octocat", "Hello-World", 1)),
        ("github.com/octocat/Hello-World/pull/1", ("octocat", "Hello-World", 1)),
        ("https://www.github.com/octocat/Hello-World/pull/1", ("octocat", "Hello-World", 1)),
        ("https://github.com/octocat/Hello-World/pull/42/files", ("octocat", "Hello-World", 42)),
        ("https://github.com/octocat/Hello-World/pull/42/", ("octocat", "Hello-World", 42)),
        (
            "https://github.com/pallets/flask/pull/5477#discussion_r123",
            ("pallets", "flask", 5477),
        ),
        ("  https://github.com/octocat/Hello-World/pull/1  ", ("octocat", "Hello-World", 1)),
    ],
)
def test_parse_valid_urls(url, expected):
    assert parse_pull_request_url(url) == expected


@pytest.mark.parametrize(
    "url",
    [
        "https://github.com/octocat/Hello-World",
        "https://github.com/octocat/Hello-World/issues/1",
        "not a url at all",
        "https://gitlab.com/octocat/Hello-World/pull/1",
        "",
    ],
)
def test_parse_invalid_urls_raise(url):
    with pytest.raises(InvalidPullRequestUrlError):
        parse_pull_request_url(url)
