"""Service lifecycle — auto-start Docker Desktop and Ollama, clean up on exit.

Thread-safe: multiple scanner threads can call ensure_docker() / ensure_ollama()
concurrently; only the first caller does the real work, the rest wait for the
result.
"""
from __future__ import annotations

import os
import shutil
import subprocess
import threading
import time

# ── Internal state ─────────────────────────────────────────────────────
_started: set[str] = set()          # services WE launched (not already-running ones)
_ollama_proc: subprocess.Popen | None = None

# Docker coordination
_docker_lock   = threading.Lock()
_docker_done   = False
_docker_result = False

# Ollama coordination
_ollama_lock   = threading.Lock()
_ollama_done   = False
_ollama_result = False


# ── Docker ─────────────────────────────────────────────────────────────

def ensure_docker() -> bool:
    """Return True when the Docker daemon is reachable.

    If Docker Desktop is installed but not running, launch it and wait up
    to 60 s for the daemon to become ready.  Thread-safe: at most one
    launch attempt; concurrent callers wait for the first one to finish.
    """
    global _docker_done, _docker_result

    # Fast path — already resolved
    if _docker_done:
        return _docker_result

    with _docker_lock:
        # Re-check under the lock (another thread may have finished while we waited)
        if _docker_done:
            return _docker_result

        _docker_result = _launch_docker()
        _docker_done   = True
        return _docker_result


def _launch_docker() -> bool:
    if not shutil.which("docker"):
        return False

    # Daemon already running?
    if _docker_info():
        return True

    # Docker Desktop installed?
    if not os.path.exists("/Applications/Docker.app"):
        return False

    subprocess.run(["open", "-a", "Docker"], check=False)
    _started.add("docker")

    # Poll up to 60 s
    for _ in range(30):
        time.sleep(2)
        if _docker_info():
            return True

    return False   # timed out


def _docker_info() -> bool:
    try:
        r = subprocess.run(
            ["docker", "info"],
            capture_output=True,
            timeout=5,
        )
        return r.returncode == 0
    except Exception:
        return False


# ── Ollama ─────────────────────────────────────────────────────────────

def ensure_ollama() -> bool:
    """Return True when `ollama list` succeeds.

    If the ollama binary is present but the server is not running, start
    it and wait up to 10 s.  Thread-safe.
    """
    global _ollama_done, _ollama_result

    if _ollama_done:
        return _ollama_result

    with _ollama_lock:
        if _ollama_done:
            return _ollama_result

        _ollama_result = _launch_ollama()
        _ollama_done   = True
        return _ollama_result


def _launch_ollama() -> bool:
    global _ollama_proc

    if not shutil.which("ollama"):
        return False

    # Server already running?
    if _ollama_list():
        return True

    # Start `ollama serve` in the background
    _ollama_proc = subprocess.Popen(
        ["ollama", "serve"],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    _started.add("ollama")

    # Wait up to 10 s for the server to bind
    for _ in range(10):
        time.sleep(1)
        if _ollama_list():
            return True

    return False   # timed out


def _ollama_list() -> bool:
    try:
        r = subprocess.run(
            ["ollama", "list"],
            capture_output=True,
            timeout=5,
        )
        return r.returncode == 0
    except Exception:
        return False


# ── Cleanup ────────────────────────────────────────────────────────────

def stop_services() -> None:
    """Shut down services that *this app* started (not ones already running)."""
    global _ollama_proc

    if "docker" in _started:
        subprocess.run(
            ["osascript", "-e", 'quit app "Docker"'],
            capture_output=True,
            timeout=10,
        )

    if "ollama" in _started and _ollama_proc is not None:
        if _ollama_proc.poll() is None:
            _ollama_proc.terminate()
            try:
                _ollama_proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                _ollama_proc.kill()
        _ollama_proc = None
