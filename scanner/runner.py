"""Subprocess and filesystem utilities shared by all scanner modules.

Sizes are measured with ``du -sk`` (kilobyte precision) and cached for the
duration of one scan, so several scanners can look at the same folder without
walking it twice. Call :func:`reset_cache` at the start of every scan.
"""
from __future__ import annotations

import os
import subprocess
import threading
import time
from pathlib import Path

HOME = str(Path.home())

# ── Optional sudo password (set by server before scan, cleared after) ──
_sudo_pw: str = ""


def set_sudo_password(pw: str) -> None:
    global _sudo_pw
    _sudo_pw = pw


def clear_sudo_password() -> None:
    global _sudo_pw
    _sudo_pw = ""


def run_sync(cmd: str, timeout: int = 60) -> tuple[str, str, int]:
    """Run a shell command synchronously.

    Returns (stdout, stderr, returncode).
    If a sudo password has been stored, commands containing 'sudo' are
    run with 'sudo -S' and the password is passed via stdin so no
    terminal prompt ever appears.
    """
    use_sudo = "sudo " in cmd and bool(_sudo_pw)

    effective_cmd = cmd
    if use_sudo and "sudo -S" not in cmd and "sudo -n" not in cmd:
        effective_cmd = cmd.replace("sudo ", "sudo -S ", 1)

    try:
        result = subprocess.run(
            effective_cmd,
            shell=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            stdin=subprocess.PIPE if use_sudo else subprocess.DEVNULL,
            input=(_sudo_pw + "\n") if use_sudo else None,
            text=True,
            timeout=timeout,
        )
        return result.stdout, result.stderr, result.returncode
    except subprocess.TimeoutExpired:
        return "", f"timed out: {cmd}", 1
    except Exception as exc:  # pragma: no cover - defensive
        return "", str(exc), 1


def run_args(args: list[str], timeout: int = 60) -> tuple[str, int]:
    """Run a command given as an argument list (no shell). Returns (stdout, rc)."""
    try:
        r = subprocess.run(
            args,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            stdin=subprocess.DEVNULL,
            text=True,
            timeout=timeout,
        )
        return r.stdout, r.returncode
    except Exception:
        return "", 1


# ── Path helpers ───────────────────────────────────────────────────────

def expand(path: str) -> str:
    """Expand ~ and return an absolute, normalised path."""
    return os.path.abspath(os.path.expanduser(path))


def pretty(path: str) -> str:
    """Show a path with the home directory abbreviated to ~."""
    p = expand(path)
    if p == HOME:
        return "~"
    if p.startswith(HOME + "/"):
        return "~" + p[len(HOME):]
    return p


def path_exists(path: str) -> bool:
    return os.path.lexists(expand(path))


def shell_quote_path(path: str) -> str:
    """Quote a path for a copy-paste shell command, keeping $HOME readable."""
    p = expand(path)
    if p.startswith(HOME + "/"):
        rest = p[len(HOME):].replace("\\", "\\\\").replace('"', '\\"').replace("$", "\\$").replace("`", "\\`")
        return f'"$HOME{rest}"'
    return "'" + p.replace("'", "'\\''") + "'"


# ── Size measurement (cached per scan) ─────────────────────────────────

_du_cache: dict[str, int] = {}
_du_lock = threading.Lock()


def reset_cache() -> None:
    with _du_lock:
        _du_cache.clear()


def du_many(paths: list[str], timeout: int = 120) -> dict[str, int]:
    """Return {absolute_path: bytes} for many paths using as few ``du`` calls as possible.

    Missing paths map to 0. Results are cached for the current scan.
    """
    wanted = [expand(p) for p in paths]
    out: dict[str, int] = {}
    todo: list[str] = []
    with _du_lock:
        for p in wanted:
            if p in _du_cache:
                out[p] = _du_cache[p]
            elif not os.path.lexists(p):
                out[p] = 0
            else:
                todo.append(p)

    # De-duplicate while preserving order
    todo = list(dict.fromkeys(todo))
    for i in range(0, len(todo), 200):
        chunk = todo[i:i + 200]
        stdout, _ = run_args(["du", "-sk", "--", *chunk], timeout=timeout)
        found: dict[str, int] = {}
        for line in stdout.splitlines():
            parts = line.split("\t", 1)
            if len(parts) != 2:
                continue
            try:
                found[parts[1]] = int(parts[0]) * 1024
            except ValueError:
                continue
        with _du_lock:
            for p in chunk:
                size = found.get(p, 0)
                _du_cache[p] = size
                out[p] = size
    return out


def du(path: str, timeout: int = 120) -> int:
    """Return the size of *path* in bytes (0 if missing or unreadable)."""
    p = expand(path)
    return du_many([p], timeout=timeout).get(p, 0)


def list_children(path: str, include_hidden: bool = False) -> list[str]:
    """Absolute paths of the direct children of *path* (no symlinks followed)."""
    p = expand(path)
    try:
        with os.scandir(p) as it:
            names = [e.name for e in it]
    except OSError:
        return []
    if not include_hidden:
        names = [n for n in names if not n.startswith(".")]
    return [os.path.join(p, n) for n in sorted(names)]


def du_children(path: str, timeout: int = 120, include_hidden: bool = False) -> list[tuple[str, int]]:
    """Return [(absolute_child_path, bytes)] for the first-level children of *path*."""
    children = list_children(path, include_hidden=include_hidden)
    sizes = du_many(children, timeout=timeout)
    return [(c, sizes.get(c, 0)) for c in children]


def parse_du(size_str: str) -> int:
    """Parse ``du -sh`` style output (e.g. '1.2G', '500M', '4.0K') into bytes."""
    size_str = size_str.strip()
    if not size_str or size_str in ("-", "0"):
        return 0

    units = {"B": 1, "K": 1_024, "M": 1_024**2, "G": 1_024**3, "T": 1_024**4}
    upper = size_str.upper()
    for suffix, mult in units.items():
        if upper.endswith(suffix):
            try:
                return int(float(size_str[: -len(suffix)]) * mult)
            except ValueError:
                return 0

    try:
        return int(size_str)
    except ValueError:
        return 0


# ── Dates ──────────────────────────────────────────────────────────────

def last_activity(path: str) -> float:
    """Best-effort "last used" timestamp: newest mtime of the folder and its direct children."""
    p = expand(path)
    newest = 0.0
    try:
        newest = os.lstat(p).st_mtime
    except OSError:
        return 0.0
    try:
        with os.scandir(p) as it:
            for e in it:
                if e.name == ".DS_Store":
                    continue
                try:
                    m = e.stat(follow_symlinks=False).st_mtime
                except OSError:
                    continue
                if m > newest:
                    newest = m
    except (NotADirectoryError, OSError):
        pass
    return newest


def fmt_age(ts: float) -> str:
    """Format a timestamp as '2023-05-22 (2y ago)'."""
    if not ts:
        return "unknown"
    date = time.strftime("%Y-%m-%d", time.localtime(ts))
    days = max(0, int((time.time() - ts) // 86400))
    if days < 1:
        ago = "today"
    elif days < 31:
        ago = f"{days}d ago"
    elif days < 365:
        ago = f"{days // 30}mo ago"
    else:
        years = days / 365
        ago = f"{years:.1f}y ago".replace(".0y", "y")
    return f"{date} ({ago})"


def days_since(ts: float) -> int:
    if not ts:
        return 0
    return max(0, int((time.time() - ts) // 86400))
