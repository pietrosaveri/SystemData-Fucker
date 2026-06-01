"""Homebrew scanner — download cache and cellar."""
from __future__ import annotations

from model import Domain, Entry, SafetyTag
from scanner.runner import du, run_sync


def scan() -> list[Domain]:
    domains: list[Domain] = []

    # Locate brew cache and cellar paths
    cache_out, _, _ = run_sync("brew --cache 2>/dev/null", timeout=10)
    cellar_out, _, _ = run_sync("brew --cellar 2>/dev/null", timeout=10)

    cache_path  = cache_out.strip()  or "~/Library/Caches/Homebrew"
    cellar_path = cellar_out.strip() or "/usr/local/Cellar"

    # ── Download cache ────────────────────────────────────────────
    cache_size = du(cache_path)
    if cache_size:
        domains.append(Domain(
            id="homebrew.cache",
            name="Homebrew Download Cache",
            category="build_cache",
            total_bytes=cache_size,
            safety=SafetyTag.REGENERABLE,
            description="Homebrew source/bottle download cache. Cleared with `brew cleanup`.",
            entries=[Entry(path=cache_path, label="Homebrew cache", bytes=cache_size)],
            cleanup_command="brew cleanup --prune=all",
        ))

    # ── Cellar (installed formulae) ───────────────────────────────
    cellar_size = du(cellar_path)
    if cellar_size:
        from scanner.runner import du_children
        children = du_children(cellar_path)
        entries = [
            Entry(path=p, label=p.split("/")[-1], bytes=b)
            for p, b in sorted(children, key=lambda x: x[1], reverse=True)[:20]
        ]
        # Formula/cask counts
        formula_out, _, _ = run_sync("brew list --formula 2>/dev/null | wc -l", timeout=10)
        cask_out,    _, _ = run_sync("brew list --cask    2>/dev/null | wc -l", timeout=10)
        formula_count = formula_out.strip()
        cask_count    = cask_out.strip()
        domains.append(Domain(
            id="homebrew.cellar",
            name="Homebrew Cellar",
            category="build_cache",
            total_bytes=cellar_size,
            safety=SafetyTag.SAFE_TO_DELETE,
            description=(
                f"{formula_count} formulae, {cask_count} casks installed. "
                "Remove old formula versions with `brew cleanup`."
            ),
            entries=entries,
            cleanup_command="brew cleanup --prune=all",
        ))

    return domains
