"""Subprocess utilities shared by all scanner modules."""
from __future__ import annotations

import subprocess
from pathlib import Path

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
    global _sudo_pw
    use_sudo = "sudo " in cmd and bool(_sudo_pw)

    # Ensure -S flag so sudo reads password from stdin instead of a tty
    effective_cmd = cmd
    if use_sudo and "sudo -S" not in cmd and "sudo -n" not in cmd:
        effective_cmd = cmd.replace("sudo ", "sudo -S ", 1)

    try:
        result = subprocess.run(
            effective_cmd,
            shell=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            # PIPE+input feeds the password; DEVNULL prevents tty prompts
            stdin=subprocess.PIPE if use_sudo else subprocess.DEVNULL,
            input=(_sudo_pw + "\n") if use_sudo else None,
            text=True,
            timeout=timeout,
        )
        return result.stdout, result.stderr, result.returncode
    except subprocess.TimeoutExpired:
        return "", f"timed out: {cmd}", 1
    except Exception as exc:
        return "", str(exc), 1


def parse_du(size_str: str) -> int:
    """Parse ``du -sh`` output (e.g. '1.2G', '500M', '4.0K') into bytes."""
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


def du(path: str, timeout: int = 30) -> int:
    """Return size of *path* in bytes using ``du -sh``."""
    p = Path(path).expanduser()
    if not p.exists():
        return 0
    stdout, _, _ = run_sync(f'du -sh "{p}"', timeout=timeout)
    if stdout:
        size_part = stdout.split()[0]
        return parse_du(size_part)
    return 0


def du_children(path: str, timeout: int = 30) -> list[tuple[str, int]]:
    """Return list of (child_path, bytes) for first-level children of *path*."""
    p = Path(path).expanduser()
    if not p.exists():
        return []
    stdout, _, _ = run_sync(f'du -sh "{p}"/* 2>/dev/null', timeout=timeout)
    results: list[tuple[str, int]] = []
    for line in stdout.splitlines():
        parts = line.split(None, 1)
        if len(parts) == 2:
            results.append((parts[1].strip(), parse_du(parts[0])))
    return results


def path_exists(path: str) -> bool:
    return Path(path).expanduser().exists()
