"""Browsers downloaded by test/automation tools (Puppeteer, Playwright, Selenium…).

Every upgrade of these libraries downloads a new ~300–600 MB browser build
and keeps the old one. Older revisions — and Intel builds on Apple Silicon —
are flagged as outdated.
"""
from __future__ import annotations

import glob
import os
import re

from model import Domain, Entry, SafetyTag
from scanner.appindex import get_index
from scanner.runner import du_many, expand, fmt_age, last_activity, list_children, pretty, shell_quote_path


def _version_key(s: str) -> tuple:
    return tuple(int(x) for x in re.findall(r"\d+", s)) or (0,)


def _collect() -> list[tuple[str, str, str]]:
    """Return [(path, tool, group)] — entries in the same group are versions of the same thing."""
    items: list[tuple[str, str, str]] = []
    # Puppeteer: ~/.cache/puppeteer/<browser>/<platform>-<version>
    for browser_dir in list_children("~/.cache/puppeteer"):
        for v in list_children(browser_dir):
            items.append((v, "Puppeteer", f"puppeteer/{os.path.basename(browser_dir)}"))
    # Playwright (Node/Python): ~/Library/Caches/ms-playwright/<browser>-<revision>
    for root in ("~/Library/Caches/ms-playwright", os.environ.get("PLAYWRIGHT_BROWSERS_PATH", "")):
        if not root:
            continue
        for v in list_children(root):
            name = os.path.basename(v)
            if name.startswith("."):
                continue
            items.append((v, "Playwright", "playwright/" + re.sub(r"-\d+$", "", name)))
    for v in list_children("~/Library/Caches/ms-playwright-go"):
        items.append((v, "Playwright (Go)", "playwright-go"))
    # Selenium Manager & webdriver-manager
    for v in glob.glob(expand("~/.cache/selenium/*/*/*")):
        parts = v.split(os.sep)
        items.append((v, "Selenium", f"selenium/{parts[-3]}/{parts[-2]}"))
    for v in glob.glob(expand("~/.wdm/drivers/*/*/*")):
        parts = v.split(os.sep)
        items.append((v, "webdriver-manager", f"wdm/{parts[-3]}/{parts[-2]}"))
    # Chrome for Testing / headless shells kept by Google tooling
    for base in ("~/Library/Caches/Google", "~/Library/Application Support/Google"):
        for v in list_children(base):
            name = os.path.basename(v)
            if name.startswith(("Chrome for Testing", "Chrome-headless")):
                items.append((v, "Chrome for Testing", f"cft/{name}"))
    return [(p, t, g) for p, t, g in items if os.path.isdir(p)]


def scan() -> list[Domain]:
    items = _collect()
    if not items:
        return []
    sizes = du_many([p for p, _, _ in items])
    host_arm = get_index().host_arch == "arm64"

    by_group: dict[str, list[str]] = {}
    for p, _, g in items:
        by_group.setdefault(g, []).append(p)
    newest = {g: max(ps, key=lambda p: _version_key(os.path.basename(p))) for g, ps in by_group.items()}

    entries, outdated = [], []
    for p, tool, g in items:
        size = sizes.get(p, 0)
        if not size:
            continue
        name = os.path.basename(p)
        notes = [tool]
        stale = False
        if len(by_group[g]) > 1 and p != newest[g]:
            notes.append(f"outdated — newer {os.path.basename(newest[g])} installed")
            stale = True
        if host_arm and re.search(r"(^|/)mac-(\d|x64)|x86_64|intel", f"{g}/{name}".lower()):
            notes.append("Intel build — not used on Apple Silicon")
            stale = True
        notes.append(f"downloaded {fmt_age(last_activity(p))}")
        if stale:
            outdated.append(p)
        entries.append(Entry(path=pretty(p), label=f"{g.split('/', 1)[-1]} · {name}" if "/" in g else name,
                             bytes=size, details=" · ".join(notes)))
    if not entries:
        return []
    entries.sort(key=lambda e: e.bytes, reverse=True)
    outdated_bytes = sum(sizes.get(p, 0) for p in outdated)
    return [Domain(
        id="browsers.automation",
        name="Test & Automation Browsers",
        category="dev_browsers",
        total_bytes=sum(e.bytes for e in entries),
        safety=SafetyTag.REGENERABLE,
        description=("Chrome/Chromium/Firefox/WebKit builds downloaded by Puppeteer, Playwright, Selenium and "
                     f"Chrome for Testing. {len(outdated)} outdated build(s) use {outdated_bytes / 1024**3:.1f} GB."),
        entries=entries,
        cleanup_command=("\n".join(f"rm -rf {shell_quote_path(p)}" for p in outdated) if outdated
                         else "npx playwright uninstall --all   # Playwright; Puppeteer: rm -rf ~/.cache/puppeteer"),
        cleanup_impact="Outdated builds are never used again. Current ones are re-downloaded by the tool when needed.",
        summary=f"{len(outdated)} outdated" if outdated else None,
    )]
