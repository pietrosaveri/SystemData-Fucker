"""Node.js scanner — npm cache, node_modules, yarn, pnpm."""
from __future__ import annotations

from model import Domain, Entry, SafetyTag
from scanner.runner import du, run_sync


def scan() -> list[Domain]:
    domains: list[Domain] = []

    # ── npm cache ──────────────────────────────────────────────────
    npm_size = du("~/.npm")
    if npm_size:
        domains.append(Domain(
            id="node.npm_cache",
            name="npm Cache",
            category="npm",
            total_bytes=npm_size,
            safety=SafetyTag.REGENERABLE,
            description="npm package download cache. Fully regenerable.",
            entries=[Entry(path="~/.npm", label="npm cache", bytes=npm_size)],
            cleanup_command="npm cache clean --force",
        ))

    # ── node_modules across home dir ──────────────────────────────
    stdout, _, _ = run_sync(
        "find ~ -name 'node_modules' -type d -prune 2>/dev/null "
        "| xargs du -sh 2>/dev/null | sort -rh | head -30",
        timeout=60,
    )
    nm_entries: list[Entry] = []
    nm_total = 0
    for line in stdout.strip().splitlines():
        parts = line.split(None, 1)
        if len(parts) == 2:
            from scanner.runner import parse_du
            size = parse_du(parts[0])
            path = parts[1].strip()
            nm_entries.append(Entry(path=path, label=path.replace("/node_modules", ""), bytes=size))
            nm_total += size
    if nm_total:
        domains.append(Domain(
            id="node.node_modules",
            name="node_modules Directories",
            category="node",
            total_bytes=nm_total,
            safety=SafetyTag.REGENERABLE,
            description="node_modules found across projects. Restored with `npm install` / `yarn` in each project.",
            entries=nm_entries,
            cleanup_command="find ~ -name 'node_modules' -type d -prune -exec rm -rf '{}' +",
        ))

    # ── Yarn caches ────────────────────────────────────────────────
    yarn_paths = [
        ("~/.yarn/cache",        "Yarn classic cache"),
        ("~/.yarn/berry/cache",  "Yarn Berry cache"),
    ]
    yarn_entries: list[Entry] = []
    yarn_total = 0
    for path, label in yarn_paths:
        size = du(path)
        if size:
            yarn_total += size
            yarn_entries.append(Entry(path=path, label=label, bytes=size))
    if yarn_total:
        domains.append(Domain(
            id="node.yarn",
            name="Yarn Package Cache",
            category="yarn",
            total_bytes=yarn_total,
            safety=SafetyTag.REGENERABLE,
            description="Yarn package download cache (classic and Berry). Regenerable.",
            entries=yarn_entries,
            cleanup_command="yarn cache clean",
        ))

    # ── pnpm store ────────────────────────────────────────────────
    pnpm_paths = ["~/.pnpm-store", "~/Library/pnpm/store"]
    pnpm_total = 0
    pnpm_entries: list[Entry] = []
    for path in pnpm_paths:
        size = du(path)
        if size:
            pnpm_total += size
            pnpm_entries.append(Entry(path=path, label=path, bytes=size))
    if pnpm_total:
        domains.append(Domain(
            id="node.pnpm",
            name="pnpm Content Store",
            category="pnpm",
            total_bytes=pnpm_total,
            safety=SafetyTag.REGENERABLE,
            description="pnpm global package store. Regenerable via `pnpm store prune`.",
            entries=pnpm_entries,
            cleanup_command="pnpm store prune",
        ))

    return domains
