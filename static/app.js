/* ── app.js — System Data Finder frontend ──────────────────────────── */
"use strict";

// ── Constants ──────────────────────────────────────────────────────────
const CATEGORY_META = {
  ios_dev:    { label: "iOS Dev",    order: 0 },
  android:    { label: "Android",    order: 1 },
  container:  { label: "Docker",     order: 2 },
  build:      { label: "Build",      order: 3 },
  caches:     { label: "Caches",     order: 4 },
  system:     { label: "System",     order: 5 },
  ai_models:  { label: "AI Models",  order: 6 },
  backups:    { label: "Backups",    order: 7 },
  node:       { label: "Node.js",    order: 8 },
  python:     { label: "Python",     order: 9 },
  other:      { label: "Other",      order: 10 },
};

const SAFETY_LABELS = {
  regenerable: "R",
  safe:        "S",
  critical:    "!",
};
const SAFETY_TITLES = {
  regenerable: "Regenerable — recreated automatically on next use",
  safe:        "Safe to delete — no rebuild needed",
  critical:    "System critical — do not delete without care",
};

const SAFETY_IMPACT_TEXT = {
  regenerable: "This data is recreated automatically on next use. No permanent data loss.",
  safe:        "This data will NOT be automatically recreated after deletion.",
  critical:    "⚠ System-critical data. Deleting may cause system instability or data loss.",
};

// Small monochrome folder-with-arrow icon (Mac System 1 aesthetic)
const FOLDER_ARROW_ICON =
  `<svg xmlns="http://www.w3.org/2000/svg" width="11" height="10" viewBox="0 0 11 10" aria-hidden="true">` +
  `<rect x="0" y="1" width="4" height="2" fill="currentColor"/>` +
  `<rect x="0" y="2" width="11" height="8" fill="currentColor"/>` +
  `<line x1="2" y1="6" x2="7.5" y2="6" stroke="#fff" stroke-width="1.5"/>` +
  `<polyline points="5.5,4.5 8,6 5.5,7.5" fill="none" stroke="#fff" stroke-width="1.5"/>` +
  `</svg>`;

// ── State ──────────────────────────────────────────────────────────────
let allDomains       = [];
let selectedCategory = null; // null = all
let scanSource       = null;
let watchSource      = null; // SSE connection for real-time folder changes
let scanTotal        = 0;
let pendingDomain    = null;

// ── Utility ────────────────────────────────────────────────────────────
function fmtBytes(b) {
  if (!b || b === 0) return "0 B";
  const units = ["B", "KB", "MB", "GB", "TB"];
  const i = Math.min(Math.floor(Math.log(b) / Math.log(1024)), units.length - 1);
  return (b / Math.pow(1024, i)).toFixed(1) + "\u00a0" + units[i];
}

function escHtml(str) {
  return String(str)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

/** Map a raw domain.category string to one of the CATEGORY_META keys. */
function domainGroup(domain) {
  const c = domain.category || "";
  if (["ios_dev", "simulator", "xcode"].includes(c))            return "ios_dev";
  if (["android"].includes(c))                                   return "android";
  if (["container", "docker"].includes(c))                      return "container";
  if (["build_cache", "gradle", "flutter", "cocoapods",
       "swift_pm", "cargo", "go", "ruby", "maven"].includes(c)) return "build";
  if (["caches", "electron", "browser", "jetbrains"].includes(c)) return "caches";
  if (["system", "apfs", "spotlight", "logs"].includes(c))      return "system";
  if (["ai_models", "ollama"].includes(c))                      return "ai_models";
  if (["backups", "mobile_backup"].includes(c))                 return "backups";
  if (["node", "npm", "yarn", "pnpm"].includes(c))              return "node";
  if (["python", "pip", "venv"].includes(c))                    return "python";
  return "other";
}

// ── Category panel ─────────────────────────────────────────────────────
function buildCategoryGroups() {
  const groups = {};
  for (const d of allDomains) {
    const g = domainGroup(d);
    if (!groups[g]) groups[g] = { bytes: 0, count: 0 };
    groups[g].bytes += d.total_bytes;
    groups[g].count += 1;
  }
  return groups;
}

function renderCategories() {
  const list   = document.getElementById("category-list");
  const groups = buildCategoryGroups();
  list.innerHTML = "";

  // "All" row
  const allRow = makeEl("div", "cat-row" + (selectedCategory === null ? " selected" : ""));
  allRow.innerHTML = `<span>All</span><span class="cat-count">${fmtBytes(scanTotal)}</span>`;
  allRow.addEventListener("click", () => selectCategory(null));
  list.appendChild(allRow);

  const sorted = Object.entries(CATEGORY_META)
    .sort((a, b) => a[1].order - b[1].order);

  for (const [key, meta] of sorted) {
    if (!groups[key]) continue;
    const row = makeEl("div", "cat-row" + (selectedCategory === key ? " selected" : ""));
    row.innerHTML =
      `<span>${escHtml(meta.label)}</span>` +
      `<span class="cat-count">${fmtBytes(groups[key].bytes)}</span>`;
    row.addEventListener("click", () => selectCategory(key));
    list.appendChild(row);
  }
}

function selectCategory(key) {
  selectedCategory = key;
  renderCategories();
  renderDomains();
}

// ── Domain detail panel ────────────────────────────────────────────────
function renderDomains() {
  const list = document.getElementById("domain-list");
  list.innerHTML = "";

  let filtered = selectedCategory === null
    ? allDomains
    : allDomains.filter(d => domainGroup(d) === selectedCategory);

  filtered = [...filtered].sort((a, b) => b.total_bytes - a.total_bytes);

  if (filtered.length === 0) {
    const msg = makeEl("div", "");
    msg.id = "empty-state";
    msg.textContent = selectedCategory
      ? "No items in this category."
      : "Click Scan to begin analysis.";
    list.appendChild(msg);
    return;
  }

  for (const domain of filtered) {
    list.appendChild(buildDomainRow(domain));
  }
}

function buildDomainRow(domain) {
  const row = makeEl("div", "domain-row");
  row.dataset.id = domain.id;

  const badge  = SAFETY_LABELS[domain.safety]  ?? "?";
  const btitle = SAFETY_TITLES[domain.safety]  ?? "";

  // Header
  const header = makeEl("div", "domain-header");
  header.innerHTML =
    `<span class="expand-arrow">&#9654;</span>` +
    `<span class="domain-name">${escHtml(domain.name)}</span>` +
    `<span class="domain-size">${fmtBytes(domain.total_bytes)}</span>` +
    `<span class="safety-badge ${escHtml(domain.safety)}" title="${escHtml(btitle)}">[${badge}]</span>`;

  header.addEventListener("click", () => {
    row.classList.toggle("expanded");
    header.querySelector(".expand-arrow").innerHTML =
      row.classList.contains("expanded") ? "&#9660;" : "&#9654;";
  });

  // Entry list
  const entryList = makeEl("div", "entry-list");
  entryList.appendChild(buildEntries(domain));
  if (domain.cleanup_command) {
      entryList.appendChild(buildCleanupRow(domain));
  }

  row.appendChild(header);
  row.appendChild(entryList);
  return row;
}

function buildEntries(domain) {
  const frag = document.createDocumentFragment();

  if (!domain.entries || domain.entries.length === 0) {
    const row = makeEl("div", "entry-row");
    row.innerHTML = `<span class="entry-label">${escHtml(domain.description)}</span>`;
    frag.appendChild(row);
    return frag;
  }

  for (const e of domain.entries) {
    const row = makeEl("div", "entry-row" + (e.path ? " has-path" : ""));
    const lbl = makeEl("span", "entry-label");
    lbl.textContent = e.label;
    const sz = makeEl("span", "entry-size");
    sz.textContent = fmtBytes(e.bytes);
    row.appendChild(lbl);
    row.appendChild(sz);
    if (e.path) {
      const btn = makeEl("button", "btn-goto");
      btn.title = "Reveal in Finder";
      btn.innerHTML = FOLDER_ARROW_ICON;
      const p = e.path;
      btn.addEventListener("click", (ev) => {
        ev.stopPropagation();
        fetch("/api/open_finder?path=" + encodeURIComponent(p)).catch(() => {});
      });
      row.appendChild(btn);
      row.addEventListener("click", () => {
        fetch("/api/open_finder?path=" + encodeURIComponent(p)).catch(() => {});
      });
    }

    // Ollama models get an individual "Remove" button
    if (domain.id === "ollama.models" && e.label !== "Local models") {
      const btnRm = makeEl("button", "btn-rm-model");
      btnRm.textContent = "Remove";
      btnRm.title = `Delete ${e.label} from disk`;
      const modelName = e.label;
      const modelBytes = e.bytes;
      btnRm.addEventListener("click", async (ev) => {
        ev.stopPropagation();
        if (!confirm(`Remove model "${modelName}"?\n\nThis deletes the weights from disk. You can re-download with:\n  ollama pull ${modelName}`)) return;
        btnRm.disabled = true;
        btnRm.textContent = "Removing…";
        try {
          const r = await fetch("/api/ollama_rm", {
            method:  "POST",
            headers: { "Content-Type": "application/json" },
            body:    JSON.stringify({ model: modelName }),
          });
          const data = await r.json().catch(() => ({}));
          if (r.ok) {
            // Remove this entry from the in-memory domain and re-render
            const dom = allDomains.find(d => d.id === "ollama.models");
            if (dom) {
              dom.entries      = dom.entries.filter(x => x.label !== modelName);
              dom.total_bytes -= modelBytes || 0;
              scanTotal       -= modelBytes || 0;
            }
            renderCategories();
            renderDomains();
          } else {
            btnRm.disabled = false;
            btnRm.textContent = "Remove";
            alert(`Failed to remove model:\n${data.error || "unknown error"}`);
          }
        } catch (err) {
          btnRm.disabled = false;
          btnRm.textContent = "Remove";
          alert(`Error: ${err}`);
        }
      });
      row.appendChild(btnRm);
    }

    frag.appendChild(row);
    if (e.details) {
      const det = makeEl("div", "entry-details");
      det.textContent = e.details;
      frag.appendChild(det);
    }
  }
  return frag;
}

function buildCleanupRow(domain) {
  const cmd = domain.cleanup_command;
  const row = makeEl("div", "cleanup-row");

  const label = makeEl("span", "cleanup-label");
  label.textContent = "Cleanup:";

  const code = makeEl("code", "cleanup-cmd");
  code.title = cmd;
  code.textContent = cmd;

  const btnCopy = makeEl("button", "btn-copy");
  btnCopy.textContent = "Copy";
  btnCopy.addEventListener("click", () => {
    navigator.clipboard.writeText(cmd).catch(() => {});
    btnCopy.textContent = "Copied";
    setTimeout(() => { btnCopy.textContent = "Copy"; }, 1500);
  });

  const btnRun = makeEl("button", "btn-run");
  btnRun.textContent = "Run…";
  btnRun.addEventListener("click", () => showCleanDialog(domain));

  row.appendChild(label);
  row.appendChild(code);
  row.appendChild(btnCopy);
  row.appendChild(btnRun);
  return row;
}

// ── Legend banner ─────────────────────────────────────────────────────
function toggleLegend() {
  document.getElementById("legend-banner").classList.toggle("hidden");
}

// ── Sudo password dialog ──────────────────────────────────────────
function showSudoDialog() {
  document.getElementById("sudo-input").value = "";
  document.getElementById("sudo-error").classList.add("hidden");
  document.getElementById("sudo-overlay").classList.remove("hidden");
  setTimeout(() => document.getElementById("sudo-input").focus(), 50);
}

function hideSudoDialog() {
  document.getElementById("sudo-overlay").classList.add("hidden");
}

async function submitSudoPassword() {
  const pw    = document.getElementById("sudo-input").value;
  const errEl = document.getElementById("sudo-error");
  errEl.classList.add("hidden");
  if (!pw) { errEl.classList.remove("hidden"); return; }

  try {
    const r = await fetch("/api/sudo_auth", {
      method:  "POST",
      headers: { "Content-Type": "application/json" },
      body:    JSON.stringify({ password: pw }),
    });
    if (r.ok) {
      hideSudoDialog();
      doStartScan();
    } else {
      errEl.classList.remove("hidden");
      document.getElementById("sudo-input").value = "";
      document.getElementById("sudo-input").focus();
    }
  } catch (_) {
    errEl.classList.remove("hidden");
  }
}

// ── Scan ───────────────────────────────────────────────────────────────
async function startScan() {
  document.getElementById("legend-banner").classList.add("hidden");
  try {
    const r = await fetch("/api/check_sudo");
    const d = await r.json();
    if (d.needs_password) { showSudoDialog(); return; }
  } catch (_) { /* proceed without sudo */ }
  doStartScan();
}

function doStartScan() {
  if (scanSource) { scanSource.close(); scanSource = null; }
  stopWatching();

  allDomains       = [];
  scanTotal        = 0;
  selectedCategory = null;

  const btnScan    = document.getElementById("btn-scan");
  const statusText = document.getElementById("status-text");
  const fill       = document.getElementById("progress-fill");
  const pct        = document.getElementById("progress-pct");

  btnScan.disabled = true;
  fill.style.width = "0%";
  pct.textContent  = "0%";
  statusText.textContent = "Scanning\u2026";

  renderCategories();
  renderDomains();

  scanSource = new EventSource("/api/scan");

  // Expected scanner count for progress estimation
  const EXPECTED_DOMAINS = 30;

  scanSource.onmessage = (evt) => {
    const data = JSON.parse(evt.data);

    if (data.done) {
      scanTotal = data.total_bytes;
      scanSource.close();
      scanSource       = null;
      btnScan.disabled = false;
      fill.style.width = "100%";
      pct.textContent  = "100%";
      const count = allDomains.length;
      statusText.textContent =
        `${count}\u00a0item${count !== 1 ? "s" : ""}\u00a0\u00a0\u00a0Total:\u00a0${fmtBytes(scanTotal)}`;
      renderCategories();
      renderDomains();
      startWatching();
      return;
    }

    allDomains.push(data);
    scanTotal += data.total_bytes;

    // Incremental progress (capped at 95% until done)
    const est = Math.min(95, Math.round((allDomains.length / EXPECTED_DOMAINS) * 95));
    fill.style.width = est + "%";
    pct.textContent  = est + "%";

    statusText.textContent = `Scanning\u2026 ${allDomains.length} item${allDomains.length !== 1 ? "s" : ""}`;
    renderCategories();
    renderDomains();
  };

  scanSource.onerror = () => {
    if (scanSource) { scanSource.close(); scanSource = null; }
    btnScan.disabled     = false;
    statusText.textContent = "Scan error — check terminal output.";
    fill.style.width     = "0%";
    pct.textContent      = "—";
  };
}

// ── Alert dialog ───────────────────────────────────────────────────────
function showCleanDialog(domain) {
  pendingDomain = domain;
  const cmd = domain.cleanup_command || "(no cleanup command)";

  document.getElementById("dialog-domain-name").textContent = domain.name;
  document.getElementById("dialog-cmd-text").textContent = cmd;

  // Build entries list
  const entriesList = document.getElementById("dialog-entries-list");
  entriesList.innerHTML = "";
  const entries = domain.entries || [];
  const PAGE = 12;
  let shown = 0;

  function addDialogEntries(upTo) {
    const end = Math.min(upTo, entries.length);
    for (let i = shown; i < end; i++) {
      const e = entries[i];
      const row = makeEl("div", "dialog-entry-row" + (e.path ? " has-path" : ""));
      const lbl = makeEl("span", "dialog-entry-label");
      lbl.textContent = e.label;
      const sz = makeEl("span", "dialog-entry-size");
      sz.textContent = fmtBytes(e.bytes);
      row.appendChild(lbl);
      row.appendChild(sz);
      if (e.path) {
        const btn = makeEl("button", "btn-goto");
        btn.title = "Reveal in Finder";
        btn.innerHTML = FOLDER_ARROW_ICON;
        const p = e.path;
        btn.addEventListener("click", (ev) => {
          ev.stopPropagation();
          fetch("/api/open_finder?path=" + encodeURIComponent(p)).catch(() => {});
        });
        row.appendChild(btn);
        row.addEventListener("click", () => {
          fetch("/api/open_finder?path=" + encodeURIComponent(p)).catch(() => {});
        });
      }
      entriesList.appendChild(row);
    }
    shown = end;
    const existingMore = entriesList.querySelector(".dialog-load-more");
    if (existingMore) existingMore.remove();
    if (shown < entries.length) {
      const more = makeEl("button", "dialog-load-more");
      more.textContent = `Load ${Math.min(PAGE, entries.length - shown)} more\u2026`;
      more.addEventListener("click", () => addDialogEntries(shown + PAGE));
      entriesList.appendChild(more);
    }
  }
  addDialogEntries(PAGE);

  // Impact text
  const impact = domain.cleanup_impact || SAFETY_IMPACT_TEXT[domain.safety] || "";
  document.getElementById("dialog-impact-text").textContent = impact;

  // Collapse details on open
  document.getElementById("dialog-details-panel").classList.add("hidden");
  document.getElementById("dialog-details-toggle").innerHTML = "\u25b6 Details";

  // Go to Files button
  const primaryPath = entries.length > 0 ? entries[0].path : "";
  const btnGoFiles = document.getElementById("dialog-go-files");
  btnGoFiles.style.display = primaryPath ? "" : "none";
  btnGoFiles.dataset.path = primaryPath;

  document.getElementById("alert-overlay").classList.remove("hidden");
}

function toggleDetails() {
  const panel  = document.getElementById("dialog-details-panel");
  const toggle = document.getElementById("dialog-details-toggle");
  if (panel.classList.contains("hidden")) {
    panel.classList.remove("hidden");
    toggle.innerHTML = "\u25bc Details";
  } else {
    panel.classList.add("hidden");
    toggle.innerHTML = "\u25b6 Details";
  }
}

function goToFiles() {
  const path = document.getElementById("dialog-go-files").dataset.path || "";
  if (!path) return;
  fetch("/api/open_finder?path=" + encodeURIComponent(path)).catch(() => {});
}

function hideCleanDialog() {
  pendingDomain = null;
  document.getElementById("alert-overlay").classList.add("hidden");
}

function confirmClean() {
  if (pendingDomain && pendingDomain.cleanup_command) {
    navigator.clipboard.writeText(pendingDomain.cleanup_command).catch(() => {});
  }
  hideCleanDialog();
}

// ── Menu bar (no-op — menu removed; pywebview provides native chrome) ──
function setupMenuBar() {}

// ── Real-time folder watching ──────────────────────────────────────────
function startWatching() {
  if (watchSource) { watchSource.close(); watchSource = null; }
  watchSource = new EventSource("/api/watch");
  watchSource.onmessage = (evt) => {
    const data = JSON.parse(evt.data);
    if (data.type === "change") {
      showChangeBanner();
    }
  };
  watchSource.onerror = () => {
    // Silently ignore watch errors — non-critical feature
    if (watchSource) { watchSource.close(); watchSource = null; }
  };
}

function stopWatching() {
  if (watchSource) { watchSource.close(); watchSource = null; }
  hideChangeBanner();
}

function showChangeBanner() {
  document.getElementById("change-banner").classList.remove("hidden");
}

function hideChangeBanner() {
  document.getElementById("change-banner").classList.add("hidden");
}


// ── Helpers ────────────────────────────────────────────────────────────
function makeEl(tag, className) {
  const el = document.createElement(tag);
  if (className) el.className = className;
  return el;
}

// ── Init ───────────────────────────────────────────────────────────────
document.addEventListener("DOMContentLoaded", () => {
  setupMenuBar();

  // Scan
  document.getElementById("btn-scan").addEventListener("click", startScan);

  // Legend
  document.getElementById("btn-legend").addEventListener("click", toggleLegend);

  // Change notification banner
  document.getElementById("btn-rescan-change").addEventListener("click", () => {
    hideChangeBanner();
    startScan();
  });
  document.getElementById("btn-change-dismiss").addEventListener("click", hideChangeBanner);

  // Sudo dialog
  document.getElementById("sudo-confirm").addEventListener("click", submitSudoPassword);
  document.getElementById("sudo-skip").addEventListener("click", () => { hideSudoDialog(); doStartScan(); });
  document.getElementById("sudo-input").addEventListener("keydown", (e) => {
    if (e.key === "Enter")  submitSudoPassword();
    if (e.key === "Escape") hideSudoDialog();
  });

  // Clean dialog
  document.getElementById("dialog-cancel").addEventListener("click", hideCleanDialog);
  document.getElementById("dialog-confirm").addEventListener("click", confirmClean);
  document.getElementById("dialog-details-toggle").addEventListener("click", toggleDetails);
  document.getElementById("dialog-go-files").addEventListener("click", goToFiles);
  document.getElementById("dialog-copy-cmd").addEventListener("click", () => {
    if (pendingDomain && pendingDomain.cleanup_command) {
      navigator.clipboard.writeText(pendingDomain.cleanup_command).catch(() => {});
      const btn = document.getElementById("dialog-copy-cmd");
      const orig = btn.textContent;
      btn.textContent = "Copied!";
      setTimeout(() => { btn.textContent = orig; }, 1500);
    }
  });

  // Keyboard: Cmd+R / Ctrl+R → rescan
  document.addEventListener("keydown", (e) => {
    if ((e.metaKey || e.ctrlKey) && e.key === "r") {
      e.preventDefault();
      startScan();
    }
    if (e.key === "Escape") {
      hideSudoDialog();
      hideCleanDialog();
      document.getElementById("legend-banner").classList.add("hidden");
    }
    if (e.key === "Enter" &&
        !document.getElementById("alert-overlay").classList.contains("hidden")) {
      confirmClean();
    }
  });

  // Click outside dialog closes it
  document.getElementById("alert-overlay").addEventListener("click", (e) => {
    if (e.target === e.currentTarget) hideCleanDialog();
  });

  // Click anywhere outside legend banner closes it
  document.addEventListener("click", (e) => {
    const banner = document.getElementById("legend-banner");
    const btn    = document.getElementById("btn-legend");
    if (!banner.classList.contains("hidden") &&
        !banner.contains(e.target) && e.target !== btn) {
      banner.classList.add("hidden");
    }
  });

  renderCategories();
  renderDomains();
});
