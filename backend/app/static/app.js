const form = document.getElementById("reviewForm");
const input = document.getElementById("prUrlInput");
const analyzeBtn = document.getElementById("analyzeBtn");
const errorBox = document.getElementById("errorBox");
const loadingPanel = document.getElementById("loadingPanel");
const resultsPanel = document.getElementById("resultsPanel");
const prMeta = document.getElementById("prMeta");
const summaryLine = document.getElementById("summaryLine");
const fileList = document.getElementById("fileList");
const statusDot = document.getElementById("statusDot");
const statusText = document.getElementById("statusText");

function escapeHtml(str) {
  const div = document.createElement("div");
  div.textContent = str;
  return div.innerHTML;
}

async function checkHealth() {
  try {
    const resp = await fetch("/health");
    const data = await resp.json();
    if (data.ollama_reachable) {
      statusDot.className = "dot dot-ok";
      statusText.textContent = `Ollama ready (${data.ollama_model})`;
    } else {
      statusDot.className = "dot dot-bad";
      statusText.textContent = "Ollama not reachable — run `ollama serve`";
    }
  } catch {
    statusDot.className = "dot dot-bad";
    statusText.textContent = "Backend unreachable";
  }
}

function showError(message) {
  errorBox.textContent = message;
  errorBox.classList.remove("hidden");
}

function clearError() {
  errorBox.classList.add("hidden");
  errorBox.textContent = "";
}

function renderResults(data) {
  const pr = data.pull_request;
  prMeta.innerHTML = `
    <h2><a href="${pr.html_url}" target="_blank" rel="noopener">${escapeHtml(pr.title)}</a></h2>
    <div class="pr-meta-row">
      <span>by <strong>${escapeHtml(pr.author)}</strong></span>
      <span>${escapeHtml(pr.head_branch)} → ${escapeHtml(pr.base_branch)}</span>
      <span class="pill">${escapeHtml(pr.state)}</span>
      <span class="additions">+${pr.additions}</span>
      <span class="deletions">-${pr.deletions}</span>
      <span>${pr.changed_files} file(s) changed</span>
      <span>model: ${escapeHtml(data.model_used)}</span>
    </div>
  `;

  summaryLine.textContent = data.summary;

  fileList.innerHTML = "";
  for (const fr of data.file_reviews) {
    const card = document.createElement("div");
    card.className = "file-card" + (fr.skipped ? " skipped" : "");

    const body = fr.skipped
      ? `<div class="skip-reason">Skipped — ${escapeHtml(fr.skip_reason || "")}</div>`
      : `<div class="ai-suggestions">${escapeHtml(fr.ai_suggestions)}</div>`;

    card.innerHTML = `
      <div class="file-header">
        <span class="filename">${escapeHtml(fr.filename)}</span>
        <span class="file-stats"><span class="additions">+${fr.additions}</span> <span class="deletions">-${fr.deletions}</span></span>
      </div>
      <div class="file-status">${escapeHtml(fr.status)}</div>
      ${body}
    `;
    fileList.appendChild(card);
  }

  resultsPanel.classList.remove("hidden");
}

form.addEventListener("submit", async (e) => {
  e.preventDefault();
  clearError();
  resultsPanel.classList.add("hidden");

  const prUrl = input.value.trim();
  if (!prUrl) return;

  analyzeBtn.disabled = true;
  loadingPanel.classList.remove("hidden");

  try {
    const resp = await fetch("/review-by-url", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ pr_url: prUrl }),
    });

    const data = await resp.json();

    if (!resp.ok) {
      showError(data.detail || `Request failed with status ${resp.status}`);
      return;
    }

    renderResults(data);
  } catch (err) {
    showError(`Network error: ${err.message}`);
  } finally {
    analyzeBtn.disabled = false;
    loadingPanel.classList.add("hidden");
  }
});

checkHealth();
