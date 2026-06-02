"""Service lifecycle — check Docker status, auto-start Ollama, clean up on exit.

Thread-safe: multiple scanner threads can call ensure_ollama(); only the first
caller does the real work, the rest wait for the result.
"""
from __future__ import annotations

import os
import shutil
import signal
import subprocess
import threading
import time

# ── Internal state ─────────────────────────────────────────────────────
_started: set[str] = set()          # services WE launched (not already-running ones)
_ollama_pgid: int | None = None     # process group id of the ollama serve we launched

# Ollama coordination
_ollama_lock   = threading.Lock()
_ollama_done   = False
_ollama_result = False

# Common locations for docker CLI on macOS (Homebrew Intel + Apple Silicon)
_DOCKER_CANDIDATES = [
    "/usr/local/bin/docker",
    "/opt/homebrew/bin/docker",
    "/Applications/Docker.app/Contents/Resources/bin/docker",
]

_OLLAMA_CANDIDATES = [
    "/usr/local/bin/ollama",
    "/opt/homebrew/bin/ollama",
    "/Applications/Ollama.app/Contents/Resources/ollama",
]


# ── Docker ─────────────────────────────────────────────────────────────

def is_docker_ready() -> bool:
    """Quick non-blocking check: is the Docker daemon reachable right now?

    Used by the scanner; never launches Docker or waits.
    """
    docker_bin = _find_docker()
    if not docker_bin:
        return False
    return _docker_info(docker_bin)


def get_docker_bin() -> str | None:
    """Return the Docker CLI path this app should use, if installed."""
    return _find_docker()


def _find_docker() -> str | None:
    """Return path to the docker binary, checking PATH and common macOS locations."""
    found = shutil.which("docker")
    if found:
        return found
    for candidate in _DOCKER_CANDIDATES:
        if os.path.isfile(candidate) and os.access(candidate, os.X_OK):
            return candidate
    return None


def _docker_info(docker_bin: str) -> bool:
    try:
        r = subprocess.run(
            [docker_bin, "info"],
            capture_output=True,
            timeout=10,
        )
        return r.returncode == 0
    except Exception:
        return False


# ── Ollama ─────────────────────────────────────────────────────────────

def is_ollama_ready() -> bool:
    """Quick non-blocking check: does `ollama list` succeed right now?

    Used by the scanner; never launches Ollama or waits.
    Returns the cached result immediately if ensure_ollama() already ran.
    """
    if _ollama_done:
        return _ollama_result
    return _ollama_list()


def get_ollama_bin() -> str | None:
    """Return the Ollama CLI path this app should use, if installed."""
    return _find_ollama()


def ensure_ollama() -> bool:
    """Start Ollama if needed and wait until `ollama list` works.

    Intended for the background warmup thread only.  Thread-safe.
    """
    global _ollama_done, _ollama_result

    if _ollama_done:
        return _ollama_result

    with _ollama_lock:
        if _ollama_done:
            return _ollama_result

        _ollama_result = _launch_ollama()
        _ollama_done   = _ollama_result
        return _ollama_result


def _find_ollama() -> str | None:
    found = shutil.which("ollama")
    if found:
        return found
    for candidate in _OLLAMA_CANDIDATES:
        if os.path.isfile(candidate) and os.access(candidate, os.X_OK):
            return candidate
    return None


def _launch_ollama() -> bool:
    global _ollama_pgid

    ollama_bin = _find_ollama()
    if not ollama_bin:
        return False

    # Server already running?
    if _ollama_list():
        return True

    if os.path.exists("/Applications/Ollama.app"):
        subprocess.run(["open", "/Applications/Ollama.app"], check=False)
        _started.add("ollama_app")
        for _ in range(30):
            time.sleep(1)
            if _ollama_list():
                return True
        # Fall through to `ollama serve`; some installs have a usable CLI even
        # when the app does not finish starting its background service.

    # Start `ollama serve` in its own process group so we can kill the
    # entire group (including any children) on cleanup.
    proc = subprocess.Popen(
        [ollama_bin, "serve"],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        preexec_fn=os.setsid,  # new process group
    )
    try:
        _ollama_pgid = os.getpgid(proc.pid)
    except OSError:
        _ollama_pgid = None
    _started.add("ollama_serve")

    # Wait up to 15 s for the server to bind
    for _ in range(15):
        time.sleep(1)
        if _ollama_list():
            return True

    return False   # timed out


def _ollama_list() -> bool:
    ollama_bin = _find_ollama()
    if not ollama_bin:
        return False

    try:
        r = subprocess.run(
            [ollama_bin, "list"],
            capture_output=True,
            timeout=5,
        )
        return r.returncode == 0
    except Exception:
        return False


# ── Cleanup ────────────────────────────────────────────────────────────

def stop_services() -> None:
    """Shut down services that *this app* started (not ones already running)."""
    global _ollama_pgid

    if "ollama_app" in _started:
        try:
            subprocess.run(
                ["osascript", "-e", 'quit app "Ollama"'],
                capture_output=True,
                timeout=10,
            )
        except Exception:
            pass
        finally:
            _started.discard("ollama_app")

    if "ollama_serve" in _started and _ollama_pgid is not None:
        try:
            # Kill the entire process group — catches any children spawned by serve
            os.killpg(_ollama_pgid, signal.SIGTERM)
        except ProcessLookupError:
            pass  # already gone
        except Exception:
            pass
        finally:
            _ollama_pgid = None
            _started.discard("ollama_serve")
