"""Cache scanners.

scan_specific  — runs early: IDE caches (JetBrains, Electron/Chromium apps,
                 VS Code-family workspace storage of deleted projects).
scan_generic   — runs late: everything else in ~/Library/Caches that no
                 other scanner has already reported.
"""
from __future__ import annotations

import json
import os
from urllib.parse import unquote, urlparse

from model import Domain, Entry, SafetyTag
from scanner import claims
from scanner.appindex import get_index
from scanner.runner import (
    du_children, du_many, expand, fmt_age, last_activity, list_children, pretty, shell_quote_path,
)

# Sub-folders of Electron / Chromium apps that are pure cache
_ELECTRON_CACHE_DIRS = [
    "Cache", "Code Cache", "GPUCache", "CachedData", "CachedExtensionVSIXs", "CachedProfilesData",
    "DawnCache", "DawnGraphiteCache", "DawnWebGPUCache", "ShaderCache", "GrShaderCache",
    "Service Worker/CacheStorage", "Service Worker/ScriptCache", "component_crx_cache", "Crashpad/completed",
    "logs",
]
_ELECTRON_MARKERS = ("Code Cache", "GPUCache", "Local Storage", "blob_storage", "DawnCache", "DawnGraphiteCache")

# VS Code family: (Application Support folder, display name)
_VSCODE_FAMILY = [
    ("Code", "VS Code"), ("Code - Insiders", "VS Code Insiders"), ("Cursor", "Cursor"),
    ("Windsurf", "Windsurf"), ("VSCodium", "VSCodium"), ("Antigravity", "Antigravity"),
    ("Trae", "Trae"), ("Kiro", "Kiro"), ("Positron", "Positron"),
]


# ── JetBrains ─────────────────────────────────────────────────────────

def _scan_jetbrains() -> list[Domain]:
    current = get_index().intellij_data_dirs()
    dirs: list[tuple[str, str]] = []
    for base, where in (("~/Library/Caches/JetBrains", "Caches"),
                        ("~/Library/Application Support/JetBrains", "Settings"),
                        ("~/Library/Logs/JetBrains", "Logs")):
        dirs += [(p, where) for p in list_children(base) if os.path.isdir(p)]
    if not dirs:
        return []
    sizes = du_many([p for p, _ in dirs])
    entries, old = [], []
    for p, where in dirs:
        name = os.path.basename(p)
        installed = name in current
        # Shared folders (e.g. 'consentOptions', 'acp-agents') are not per-version
        is_versioned = any(ch.isdigit() for ch in name)
        if is_versioned and not installed:
            old.append(p)
        status = "installed" if installed else ("version no longer installed" if is_versioned else "shared")
        entries.append(Entry(path=pretty(p), label=f"{name} ({where})", bytes=sizes.get(p, 0),
                             details=f"{status} · last used {fmt_age(last_activity(p))}"))
    entries = [e for e in entries if e.bytes]
    if not entries:
        return []
    entries.sort(key=lambda e: e.bytes, reverse=True)
    return [Domain(
        id="caches.jetbrains",
        name="JetBrains IDE Caches & Settings",
        category="caches",
        total_bytes=sum(e.bytes for e in entries),
        safety=SafetyTag.REGENERABLE,
        description=("IntelliJ, PyCharm, WebStorm, GoLand… keep caches, indexes, logs and settings per IDE "
                     "version. Folders of versions that are no longer installed are leftovers."),
        entries=entries,
        cleanup_command="\n".join(f"rm -rf {shell_quote_path(p)}" for p in old) if old else
                        'rm -rf "$HOME/Library/Caches/JetBrains"',
        cleanup_impact="Old-version folders are safe to delete. Deleting current caches only forces re-indexing.",
        summary=f"{len(old)} old version(s)" if old else None,
    )]


# ── Electron / Chromium apps ──────────────────────────────────────────

def _scan_electron() -> list[Domain]:
    app_support = expand("~/Library/Application Support")
    per_app: list[tuple[str, str, list[str]]] = []
    ix = get_index()
    for app_dir in list_children(app_support):
        if not os.path.isdir(app_dir):
            continue
        if ix.name_status(os.path.basename(app_dir)) == "missing" and \
                ix.bundle_status(os.path.basename(app_dir)) == "missing":
            continue  # app is gone: the whole folder is reported under Uninstalled Apps
        roots = [app_dir]
        # Chromium browsers keep caches per profile ("Default", "Profile 1"…)
        roots += [p for p in list_children(app_dir) if os.path.isdir(os.path.join(p, "Code Cache"))
                  or os.path.isdir(os.path.join(p, "GPUCache"))]
        if not any(os.path.exists(os.path.join(r, m)) for r in roots for m in _ELECTRON_MARKERS):
            continue
        cache_paths = [os.path.join(r, c) for r in roots for c in _ELECTRON_CACHE_DIRS
                       if os.path.isdir(os.path.join(r, c))]
        if cache_paths:
            per_app.append((os.path.basename(app_dir), app_dir, cache_paths))

    sizes = du_many([p for _, _, paths in per_app for p in paths])
    entries, claim_paths = [], []
    for name, app_dir, paths in per_app:
        total = sum(claims.unclaimed_size(p, sizes.get(p, 0)) for p in paths)
        if total < 1024 * 1024:
            continue
        claim_paths += paths
        parts = ", ".join(sorted({os.path.basename(p) for p in paths if sizes.get(p, 0) > 1024 * 1024}))
        entries.append(Entry(path=pretty(app_dir), label=name, bytes=total, details=f"cache folders: {parts}"))
    if not entries:
        return []
    entries.sort(key=lambda e: e.bytes, reverse=True)
    return [Domain(
        id="caches.electron",
        name="Electron & Chromium App Caches",
        category="caches",
        total_bytes=sum(e.bytes for e in entries),
        safety=SafetyTag.REGENERABLE,
        description=("Browser-style caches inside Electron apps (VS Code, Slack, Discord, Notion, Teams…) and "
                     "Chromium browsers. Found automatically for every app that embeds Chromium."),
        entries=entries,
        cleanup_command=("# Quit the apps first, then for each app folder:\n"
                         'cd "$HOME/Library/Application Support/<App>" && rm -rf Cache "Code Cache" GPUCache '
                         "CachedData CachedExtensionVSIXs DawnCache DawnGraphiteCache"),
        cleanup_impact="Apps rebuild these caches on next launch (first start is slower). Logins and settings are kept.",
        claims=claim_paths,
    )]


# ── VS Code family: workspace storage of projects that no longer exist ─

def _workspace_target(ws_dir: str) -> str | None:
    try:
        with open(os.path.join(ws_dir, "workspace.json"), encoding="utf-8") as fh:
            data = json.load(fh)
    except Exception:
        return None
    uri = data.get("folder") or data.get("workspace") or data.get("configuration") or ""
    if not isinstance(uri, str) or not uri.startswith("file://"):
        return None  # remote / virtual workspace: cannot verify
    return unquote(urlparse(uri).path)


def _scan_workspace_storage() -> list[Domain]:
    domains = []
    ix = get_index()
    for folder, label in _VSCODE_FAMILY:
        if ix.name_status(folder) == "missing" and ix.name_status(label) == "missing":
            continue  # editor uninstalled: reported under Uninstalled Apps
        ws_root = expand(f"~/Library/Application Support/{folder}/User/workspaceStorage")
        workspaces = [p for p in list_children(ws_root) if os.path.isdir(p)]
        if not workspaces:
            continue
        sizes = du_many(workspaces)
        stale, live_bytes = [], 0
        for ws in workspaces:
            target = _workspace_target(ws)
            if target and not os.path.exists(target):
                stale.append((ws, target))
            else:
                live_bytes += sizes.get(ws, 0)
        entries = [Entry(path=pretty(ws), label=pretty(target), bytes=sizes.get(ws, 0),
                         details=f"project folder no longer exists · last opened {fmt_age(last_activity(ws))}")
                   for ws, target in stale if sizes.get(ws, 0)]
        if not entries:
            continue
        entries.sort(key=lambda e: e.bytes, reverse=True)
        domains.append(Domain(
            id=f"caches.workspace_storage.{folder.lower().replace(' ', '_')}",
            name=f"{label}: Data of Deleted Projects",
            category="caches",
            total_bytes=sum(e.bytes for e in entries),
            safety=SafetyTag.SAFE_TO_DELETE,
            description=(f"{label} keeps per-project state (indexes, AI chat history, extension data) in "
                         f"workspaceStorage forever. {len(entries)} of {len(workspaces)} entries belong to "
                         f"project folders that no longer exist (the other {len(workspaces) - len(entries)} use "
                         f"{live_bytes / 1024**3:.1f} GB)."),
            entries=entries,
            cleanup_command="\n".join(f"rm -rf {shell_quote_path(e.path)}" for e in entries),
            cleanup_impact="Only state of projects that were deleted or moved. If you moved a project, its editor state is recreated when you reopen it.",
        ))
    return domains


def scan_specific() -> list[Domain]:
    return _scan_jetbrains() + _scan_workspace_storage() + _scan_electron()


# ── Generic ~/Library/Caches overview (runs late) ─────────────────────

def scan_generic() -> list[Domain]:
    children = du_children("~/Library/Caches")
    entries = []
    for path, size in children:
        size = claims.unclaimed_size(path, size)
        if size < 1024 * 1024:
            continue
        entries.append(Entry(path=pretty(path), label=os.path.basename(path), bytes=size,
                             details=f"last modified {fmt_age(last_activity(path))}"))
    if not entries:
        return []
    entries.sort(key=lambda e: e.bytes, reverse=True)
    return [Domain(
        id="caches.library",
        name="Other App Caches (~/Library/Caches)",
        category="caches",
        total_bytes=sum(e.bytes for e in entries),
        safety=SafetyTag.REGENERABLE,
        description=("Per-application caches not covered by a more specific category above. Apps recreate "
                     "them on demand; clear browser caches from inside the browser."),
        entries=entries[:40],
        cleanup_command=None,
    )]
