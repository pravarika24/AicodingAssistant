# Smart Code Review Assistant

An AI-powered code review assistant that analyzes GitHub pull requests and
returns automated code-quality feedback per changed file.

> **Cost: $0.** Every component in this project is free. GitHub API access
> works with or without a token (a token just raises the rate limit). AI
> review suggestions come from a **local Ollama model** instead of the
> OpenAI API, so there is no per-request billing, no API key to buy, and no
> usage cap tied to money.

---

## 1. Tech stack

| Layer            | Choice                                   | Cost |
|-------------------|-------------------------------------------|------|
| API framework      | FastAPI + Uvicorn                        | Free |
| Source control API | GitHub REST API (`api.github.com`)       | Free (60 req/hr anonymous, 5,000 req/hr with a free personal access token) |
| AI review engine   | **Ollama**, running an open-source model locally (default: `phi3:mini`) | Free (runs on your own machine, no API key) |
| HTTP client        | `httpx` (async)                          | Free |
| Validation/config  | Pydantic v2 / pydantic-settings          | Free |
| Testing            | pytest, pytest-asyncio, respx            | Free |
| Linting            | ruff                                     | Free |
| CI                 | GitHub Actions (`.github/workflows/ci.yml`) | Free for public repos / within free minutes for private |

**Why not OpenAI?** OpenAI's API bills per token. This project originally
targeted it, but since this is a personal reference project, it's wired to
[Ollama](https://ollama.com) instead: an open-source local inference
server. You get the same "send code diff → get AI suggestions" workflow
with zero recurring cost. If you ever want cloud-hosted AI instead, see
[§7 Swapping the AI backend](#7-swapping-the-ai-backend-optional) for
free-tier alternatives (Groq, Google Gemini).

---

## 2. What it does

1. You paste a GitHub pull request **link** (or give `owner`/`repo`/`pull_number`
   directly via the API).
2. It calls the GitHub API to fetch:
   - PR metadata (title, author, branches, additions/deletions, state)
   - The list of changed files and their unified diffs (patches)
3. For each reviewable text file (up to a configurable limit), it sends the
   diff to a local Ollama model with a code-review prompt.
4. It returns a structured response: PR metadata + per-file AI
   suggestions + a summary — shown on a simple web page, or as JSON if you
   call the API directly.

Binary files, lockfiles, and files without a textual diff are skipped
automatically (they're listed in the response with `skipped: true` and a
reason) to avoid wasting time/tokens on files that don't benefit from
review.

### Web UI

Open the app in a browser and there's a single page: paste a PR link like
`https://github.com/owner/repo/pull/123`, click **Analyze**, and the page
shows the PR summary plus each file's AI suggestions once the local model
finishes (this can take anywhere from a few seconds to a few minutes,
depending on your hardware and diff size — see [§4.1](#41-install-ollama-the-free-ai-backend)).
A status badge in the top right shows whether Ollama is currently reachable.

---

## 3. Project structure

```
AicodingAssitant/
├── DOCUMENTATION.md            ← this file
├── .github/workflows/ci.yml    ← lint + test on push/PR to main
├── .claude/launch.json         ← dev-server launch config
└── backend/
    ├── requirements.txt        ← runtime dependencies
    ├── requirements-dev.txt    ← + test/lint dependencies
    ├── pyproject.toml          ← ruff config
    ├── pytest.ini              ← pytest config (asyncio mode)
    ├── .env.example            ← copy to .env and customize (all optional)
    ├── app/
    │   ├── main.py              FastAPI app + routes (/, /api, /health, /review, /review-by-url)
    │   ├── config.py            Settings (env vars, all free-tier defaults)
    │   ├── schemas.py           Pydantic request/response models
    │   ├── github_client.py     Async GitHub REST API wrapper
    │   ├── ai_review.py         Ollama-backed AI review calls
    │   ├── review_service.py    Orchestrates GitHub fetch + AI review
    │   ├── pr_url.py            Parses a pasted PR link into owner/repo/number
    │   └── static/              Web UI (index.html, styles.css, app.js) served at "/"
    └── tests/
        ├── test_main.py            Smoke tests for routes, incl. /review-by-url
        ├── test_review_service.py  Unit tests (GitHub + AI mocked, no network)
        └── test_pr_url.py          Unit tests for PR URL parsing
```

---

## 4. Setup

### 4.1 Install Ollama (the free AI backend)

```bash
# macOS
brew install ollama

# then pull a code-capable model (one-time, ~2.2GB download)
ollama pull phi3:mini

# start the local server (keep this running)
ollama serve
```

Ollama listens on `http://localhost:11434` by default — no account, no API
key, no billing.

`phi3:mini` (3.8B params) is the default because it's noticeably faster
than larger models on CPU-only hardware while still giving useful review
suggestions. If you have a GPU or want higher-quality (slower) reviews,
pull a bigger model (e.g. `ollama pull codellama`) and set
`OLLAMA_MODEL=codellama` in `.env`.

### 4.2 Install Python dependencies

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
```

### 4.3 Configure environment (optional)

```bash
cp .env.example .env
```

Everything in `.env` is optional:

- `GITHUB_TOKEN` — a free [personal access token](https://github.com/settings/tokens)
  (no scopes needed for public repos). Without it you're capped at 60
  GitHub API requests/hour, which is fine for occasional personal use.
- `OLLAMA_BASE_URL` / `OLLAMA_MODEL` — override if Ollama runs elsewhere or
  you prefer a different local model (e.g. `llama3`, `deepseek-coder`).

### 4.4 Run the API

```bash
uvicorn app.main:app --reload --port 8001 --app-dir backend
```

Or via the Claude Code launch config already in `.claude/launch.json`
(`smart-code-review-assistant`).

> Port **8001**, not 8000 — 8000 is used by the sibling `AIMeetingAssistant`
> project on this machine. Change `--port` (and `.claude/launch.json`) if
> that's not the case for you.

Open the app at **http://localhost:8001** (paste-a-link web UI) or
interactive API docs at **http://localhost:8001/docs**.

---

## 5. Using it

### Web UI (easiest)

Open **http://localhost:8001**, paste a PR link such as
`https://github.com/octocat/Hello-World/pull/1`, click **Analyze**, and
wait for the per-file AI suggestions to render.

### Health check

```bash
curl http://localhost:8001/health
```

Returns whether Ollama is currently reachable, so you know before you try
a review whether `ollama serve` needs to be started.

### Review a pull request by pasting its link

```bash
curl -X POST http://localhost:8001/review-by-url \
  -H "Content-Type: application/json" \
  -d '{"pr_url": "https://github.com/octocat/hello-world/pull/1"}'
```

Accepts the URL forms people actually paste (with or without `https://`,
trailing `/files`, a trailing slash, or a `#fragment`).

### Review a pull request by owner/repo/number

```bash
curl -X POST http://localhost:8001/review \
  -H "Content-Type: application/json" \
  -d '{"owner": "octocat", "repo": "hello-world", "pull_number": 1}'
```

Example (trimmed) response:

```json
{
  "pull_request": {
    "title": "Add feature X",
    "author": "octocat",
    "base_branch": "main",
    "head_branch": "feature-x",
    "state": "open",
    "additions": 42,
    "deletions": 5,
    "changed_files": 3,
    "html_url": "https://github.com/octocat/hello-world/pull/1"
  },
  "model_used": "phi3:mini",
  "file_reviews": [
    {
      "filename": "app/utils.py",
      "status": "modified",
      "additions": 12,
      "deletions": 1,
      "ai_suggestions": "- Missing null check on `user_id`\n- Consider extracting the loop into a helper function\n...",
      "skipped": false
    },
    {
      "filename": "assets/logo.png",
      "status": "added",
      "additions": 0,
      "deletions": 0,
      "ai_suggestions": "",
      "skipped": true,
      "skip_reason": "File type not reviewed (binary/generated/lockfile)"
    }
  ],
  "summary": "Reviewed 2 file(s), skipped 1 file(s) out of 3 total changed files."
}
```

---

## 6. Testing & linting

```bash
cd backend
source .venv/bin/activate
ruff check app tests
pytest -q
```

Tests mock both the GitHub client and the AI reviewer, so `pytest` runs
fully offline — no GitHub token and no running Ollama server required for
CI. GitHub Actions (`.github/workflows/ci.yml`) runs both on every push
and PR to `main`.

---

## 7. Swapping the AI backend (optional)

`app/ai_review.py` is the only file that talks to the LLM. To use a
different **free** backend instead of local Ollama, only that file needs
to change:

- **Groq free tier** — cloud-hosted Llama models, very fast, free API key
  from [console.groq.com](https://console.groq.com). Swap the `httpx`
  call to Groq's OpenAI-compatible `/openai/v1/chat/completions` endpoint.
- **Google Gemini free tier** — free API key from
  [aistudio.google.com](https://aistudio.google.com/apikey). Has its own
  free-tier request-per-minute limits.

Avoid anything billed per token (OpenAI, Anthropic, etc.) unless you
intentionally want to pay for this reference project.

---

## 8. Notes

- This is a personal reference/learning project, not a production service:
  there's no auth on the API itself, no rate limiting of your own, and
  local Ollama inference will be slower than a hosted GPU API.
- `GITHUB_TOKEN`, if set, should be a token with **no write scopes** — this
  project only reads PR data, it never comments on or modifies PRs.
