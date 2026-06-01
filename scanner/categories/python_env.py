"""Python environment scanner — venv/.venv dirs, pip cache."""
from __future__ import annotations

from model import Domain, Entry, SafetyTag
from scanner.runner import du, parse_du, run_sync


def scan() -> list[Domain]:
    domains: list[Domain] = []

    # ── pip cache ──────────────────────────────────────────────────
    pip_paths = ["~/Library/Caches/pip", "~/.cache/pip"]
    pip_total = 0
    pip_entries: list[Entry] = []
    for path in pip_paths:
        size = du(path)
        if size:
            pip_total += size
            pip_entries.append(Entry(path=path, label=path, bytes=size))
    if pip_total:
        domains.append(Domain(
            id="python.pip_cache",
            name="pip Download Cache",
            category="python",
            total_bytes=pip_total,
            safety=SafetyTag.REGENERABLE,
            description="Cached pip wheel downloads. Cleared safely with `pip cache purge`.",
            entries=pip_entries,
            cleanup_command="pip cache purge",
        ))

    # ── venv / .venv directories ──────────────────────────────────
    stdout, _, _ = run_sync(
        r"find ~ \( -name 'venv' -o -name '.venv' \) -type d -prune 2>/dev/null "
        "| xargs du -sh 2>/dev/null | sort -rh | head -30",
        timeout=60,
    )
    venv_entries: list[Entry] = []
    venv_total = 0
    for line in stdout.strip().splitlines():
        parts = line.split(None, 1)
        if len(parts) == 2:
            size = parse_du(parts[0])
            path = parts[1].strip()
            venv_entries.append(Entry(
                path=path,
                label=path,
                bytes=size,
                details="virtual environment",
            ))
            venv_total += size
    if venv_total:
        domains.append(Domain(
            id="python.venvs",
            name="Python Virtual Environments",
            category="python",
            total_bytes=venv_total,
            safety=SafetyTag.REGENERABLE,
            description="venv/.venv directories found across projects. Restored via `python -m venv` + pip install.",
            entries=venv_entries,
            cleanup_command=r"find ~ \( -name 'venv' -o -name '.venv' \) -type d -prune -exec du -sh {} \;",
        ))

    return domains
