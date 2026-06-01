"""Aggregator — runs all scanner modules and yields Domain objects.

Scanners run sequentially; each yields as it completes so the SSE
endpoint can stream results to the frontend progressively.
"""
from __future__ import annotations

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


def run_scan() -> Generator[Domain, None, None]:
    """Yield Domain objects from every registered scanner."""
    import importlib

    for name, module_path, fn_name in _SCANNERS:
        try:
            mod = importlib.import_module(module_path)
            fn  = getattr(mod, fn_name)
            domains = fn()
            for domain in domains:
                yield domain
        except ModuleNotFoundError:
            # Scanner module not yet implemented — skip silently
            pass
        except Exception:
            # Surface errors without crashing the whole scan
            traceback.print_exc()

