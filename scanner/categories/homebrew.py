"""Homebrew scanner — download cache, outdated versions and installed formulae."""
from __future__ import annotations

import os
import re

from model import Domain, Entry, SafetyTag
from scanner.runner import du, du_children, parse_du, pretty, run_sync


def _brew() -> str | None:
    for candidate in ("/opt/homebrew/bin/brew", "/usr/local/bin/brew"):
        if os.path.isfile(candidate):
            return candidate
    out, _, rc = run_sync("command -v brew", timeout=5)
    return out.strip() if rc == 0 and out.strip() else None


def scan() -> list[Domain]:
    brew = _brew()
    if not brew:
        return []
    domains: list[Domain] = []
    env = "HOMEBREW_NO_AUTO_UPDATE=1 HOMEBREW_NO_ANALYTICS=1"

    # ── What `brew cleanup` would remove (old versions + cache) ─────
    out, _, rc = run_sync(f"{env} '{brew}' cleanup -n --prune=all 2>/dev/null", timeout=120)
    if rc == 0 and out:
        entries = []
        for line in out.splitlines():
            m = re.match(r"Would remove: (.+?) \((?:[\d,]+ files?, )?([\d.]+[KMGT]?B)\)", line)
            if not m:
                continue
            size = parse_du(m.group(2).replace("B", "") or "0")
            if size < 1024 * 1024:
                continue
            path = m.group(1)
            entries.append(Entry(path=pretty(path), label=os.path.basename(path.rstrip("/")) or path, bytes=size,
                                 details="old version / cached download"))
        if entries:
            entries.sort(key=lambda e: e.bytes, reverse=True)
            domains.append(Domain(
                id="homebrew.cleanup",
                name="Homebrew Old Versions & Downloads",
                category="build_cache",
                total_bytes=sum(e.bytes for e in entries),
                safety=SafetyTag.SAFE_TO_DELETE,
                description="Outdated formula versions and cached downloads that `brew cleanup` would remove.",
                entries=entries[:40],
                cleanup_command="brew cleanup --prune=all",
                cleanup_impact="Only versions you already upgraded past and cached downloads. Installed tools keep working.",
            ))

    # ── Installed formulae (Cellar) and casks (Caskroom) ────────────
    prefix_out, _, _ = run_sync(f"'{brew}' --prefix", timeout=10)
    prefix = prefix_out.strip() or "/opt/homebrew"
    entries = []
    for sub in ("Cellar", "Caskroom"):
        for path, size in du_children(os.path.join(prefix, sub)):
            if size >= 50 * 1024 * 1024:
                entries.append(Entry(path=path, label=f"{os.path.basename(path)} ({sub.lower()})", bytes=size))
    total = du(os.path.join(prefix, "Cellar")) + du(os.path.join(prefix, "Caskroom"))
    if total:
        entries.sort(key=lambda e: e.bytes, reverse=True)
        domains.append(Domain(
            id="homebrew.cellar",
            name="Homebrew Installed Packages",
            category="build_cache",
            total_bytes=total,
            safety=SafetyTag.USER_DATA,
            description="Command-line tools and apps installed with Homebrew. Remove the ones you no longer use.",
            entries=entries[:30],
            cleanup_command="brew leaves   # top-level formulae; then: brew uninstall <name> && brew autoremove",
            cleanup_impact="Uninstalled tools are no longer available in the terminal.",
        ))

    return domains
