"""Path claims — prevents the same bytes from being reported twice.

Every path reported by a scanner is *claimed* (the aggregator does this
automatically after each scanner). Generic scanners that run later — e.g. the
``~/Library/Caches`` or ``~/.cache`` overviews — skip claimed folders and
subtract claimed sub-folders from the folders they measure.
"""
from __future__ import annotations

import threading

from scanner.runner import HOME, du_many, expand

_claims: set[str] = set()
_lock = threading.Lock()

# Never claim these roots: claiming them would hide everything below.
_NEVER_CLAIM = {"/", HOME, expand("~/Library"), expand("~/Library/Caches"),
                expand("~/Library/Application Support"), expand("~/Library/Containers"),
                expand("~/Library/Group Containers"), expand("~/.cache"), expand("~/Library/Logs")}


def reset() -> None:
    with _lock:
        _claims.clear()


def _inside(child: str, parent: str) -> bool:
    return child == parent or child.startswith(parent.rstrip("/") + "/")


def claim(path: str) -> None:
    """Claim *path* (and implicitly everything inside it)."""
    if not path:
        return
    p = expand(path)
    if p in _NEVER_CLAIM:
        return
    with _lock:
        if any(_inside(p, c) for c in _claims):
            return  # already covered by a parent claim
        for c in [c for c in _claims if _inside(c, p)]:
            _claims.discard(c)  # the new claim covers these
        _claims.add(p)


def is_claimed(path: str) -> bool:
    """True if *path* or one of its parents has been claimed."""
    p = expand(path)
    with _lock:
        return any(_inside(p, c) for c in _claims)


def claimed_inside(path: str) -> int:
    """Bytes already reported by other scanners somewhere strictly inside *path*."""
    p = expand(path).rstrip("/") + "/"
    with _lock:
        inner = [c for c in _claims if c.startswith(p)]
    if not inner:
        return 0
    return sum(du_many(inner).values())


def unclaimed_size(path: str, size: int) -> int:
    """*size* of *path* minus whatever other scanners already reported inside it."""
    if is_claimed(path):
        return 0
    return max(0, size - claimed_inside(path))
