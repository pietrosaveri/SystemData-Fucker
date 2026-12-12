"""Aggregator — runs all scanner modules and yields Domain objects.

Order matters: specific scanners run first and *claim* the paths they report;
the uninstalled-app detector and the generic overviews (~/Library/Caches,
~/.cache, app data, home clutter) run last and skip or subtract anything
already claimed, so no byte is counted twice.
"""
from __future__ import annotations

import importlib
import time
import traceback
from typing import Generator

from model import Domain
from scanner import claims
from scanner.appindex import get_index, reset_index
from scanner.runner import reset_cache

# (display name, module, function)
_SCANNERS = [
    # ── specific developer tools ──────────────────────────────────
    ("Xcode",                 "scanner.categories.xcode",              "scan"),
    ("iOS Simulators",        "scanner.categories.simulators",         "scan"),
    ("Android",               "scanner.categories.android",            "scan"),
    ("Docker",                "scanner.categories.docker",             "scan"),
    ("APFS snapshots",        "scanner.categories.apfs",               "scan"),
    ("Flutter",               "scanner.categories.flutter",            "scan"),
    ("Toolchain versions",    "scanner.categories.toolchains",         "scan"),
    ("Gradle",                "scanner.categories.gradle",             "scan"),
    ("Ollama",                "scanner.categories.ollama",             "scan"),
    ("AI models",             "scanner.categories.ai_models",          "scan"),
    ("Test browsers",         "scanner.categories.browser_automation", "scan"),
    ("Node.js",               "scanner.categories.node",               "scan"),
    ("Python",                "scanner.categories.python_env",         "scan"),
    ("Homebrew",              "scanner.categories.homebrew",           "scan"),
    ("iOS backups",           "scanner.categories.mobile_backup",      "scan"),
    ("Build tools",           "scanner.categories.build_tools",        "scan"),
    ("IDE caches",            "scanner.categories.caches",             "scan_specific"),
    ("Temporary files",       "scanner.categories.temp_leftovers",     "scan"),
    # ── leftovers of uninstalled apps ─────────────────────────────
    ("Uninstalled apps",      "scanner.categories.orphans",            "scan"),
    ("Home tool folders",     "scanner.categories.home",               "scan_orphan_tools"),
    ("Background items",      "scanner.categories.background_items",   "scan"),
    ("Security",              "scanner.categories.security",           "scan"),
    # ── generic overviews (subtract everything claimed above) ─────
    ("Logs",                  "scanner.categories.logs",               "scan"),
    ("App data",              "scanner.categories.app_data",           "scan"),
    ("Library caches",        "scanner.categories.caches",             "scan_generic"),
    ("~/.cache",              "scanner.categories.xdg_cache",          "scan"),
    ("Home clutter",          "scanner.categories.home",               "scan_clutter"),
]


def _ts() -> str:
    return time.strftime("%H:%M:%S")


def _claim_domain(domain: Domain) -> None:
    paths = domain.claims if domain.claims is not None else [e.path for e in domain.entries]
    for p in paths:
        if p and (p.startswith("/") or p.startswith("~")):
            claims.claim(p)


def run_scan() -> Generator[Domain | dict, None, None]:
    """Yield Domain objects from every registered scanner.

    Before each scanner a sentinel ``{'__scanning__': name, 'i': n, 'n': total}``
    is yielded so the SSE endpoint can report progress.
    """
    scan_start = time.monotonic()
    total = len(_SCANNERS) + 1
    print(f"[{_ts()}] scan started ({len(_SCANNERS)} scanners queued)", flush=True)

    reset_cache()
    claims.reset()
    reset_index()
    yield {"__scanning__": "Indexing installed apps", "i": 0, "n": total}
    try:
        get_index()
    except Exception:
        traceback.print_exc()

    for idx, (name, module_path, fn_name) in enumerate(_SCANNERS, start=1):
        print(f"[{_ts()}] starting scanner: {name}", flush=True)
        t0 = time.monotonic()
        yield {"__scanning__": name, "i": idx, "n": total}
        try:
            fn = getattr(importlib.import_module(module_path), fn_name)
            domains = fn()
            for domain in domains:
                _claim_domain(domain)
                yield domain
            print(f"[{_ts()}] finished scanner: {name} — {len(domains)} domain(s) in "
                  f"{time.monotonic() - t0:.1f}s", flush=True)
        except Exception:
            print(f"[{_ts()}] ERROR    scanner: {name} after {time.monotonic() - t0:.1f}s", flush=True)
            traceback.print_exc()

    print(f"[{_ts()}] scan complete in {time.monotonic() - scan_start:.1f}s", flush=True)
