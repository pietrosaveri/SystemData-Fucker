"""Aggregator — runs all scanner modules and yields Domain objects.

Scanners run sequentially; each yields as it completes so the SSE
endpoint can stream results to the frontend progressively.
"""
from __future__ import annotations

import time
import traceback
from typing import Generator

from model import Domain

# ── Scanner registry — add new modules here as they are implemented ──
_SCANNERS = [
    ("xcode",       "scanner.categories.xcode",       "scan"),
    ("simulators",  "scanner.categories.simulators",   "scan"),
    ("android",     "scanner.categories.android",      "scan"),
    ("docker",      "scanner.categories.docker",       "scan"),
    ("caches",      "scanner.categories.caches",       "scan"),
    # Phase 3 scanners added below:
    ("apfs",        "scanner.categories.apfs",         "scan"),
    ("flutter",     "scanner.categories.flutter",      "scan"),
    ("gradle",      "scanner.categories.gradle",       "scan"),
    ("ollama",      "scanner.categories.ollama",       "scan"),
    ("node",        "scanner.categories.node",         "scan"),
    ("python_env",  "scanner.categories.python_env",   "scan"),
    ("homebrew",    "scanner.categories.homebrew",     "scan"),
    ("mobile_backup","scanner.categories.mobile_backup","scan"),
    ("build_tools", "scanner.categories.build_tools",  "scan"),
    ("logs",        "scanner.categories.logs",         "scan"),
]


def _ts() -> str:
    return time.strftime("%H:%M:%S")


def run_scan() -> Generator[Domain | dict[str, str], None, None]:
    """Yield Domain objects from every registered scanner.

    Yields a special sentinel dict ``{'__scanning__': name}`` before each
    scanner starts so the SSE endpoint can forward it to the frontend
    as a status update.
    """
    import importlib

    scan_start = time.monotonic()
    print(f"[{_ts()}] scan started ({len(_SCANNERS)} scanners queued)")

    for name, module_path, fn_name in _SCANNERS:
        print(f"[{_ts()}] starting scanner: {name}", flush=True)
        t0 = time.monotonic()
        # Sentinel — signals the SSE layer which scanner is running
        yield {"__scanning__": name}  # type: ignore[misc]
        try:
            mod = importlib.import_module(module_path)
            fn  = getattr(mod, fn_name)
            domains = fn()
            count = 0
            for domain in domains:
                count += 1
                yield domain
            elapsed = time.monotonic() - t0
            print(f"[{_ts()}] finished scanner: {name} — {count} domain(s) in {elapsed:.1f}s", flush=True)
        except ModuleNotFoundError:
            elapsed = time.monotonic() - t0
            print(f"[{_ts()}] skipped  scanner: {name} (module not found) {elapsed:.1f}s", flush=True)
        except Exception:
            elapsed = time.monotonic() - t0
            print(f"[{_ts()}] ERROR    scanner: {name} after {elapsed:.1f}s", flush=True)
            traceback.print_exc()

    total_elapsed = time.monotonic() - scan_start
    print(f"[{_ts()}] scan complete in {total_elapsed:.1f}s", flush=True)
