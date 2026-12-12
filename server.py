import json
import logging
import os
import queue
import re
import subprocess
import threading

from flask import Flask, Response, jsonify, render_template, request, stream_with_context

# Silence werkzeug request logs — keep terminal clean
log = logging.getLogger("werkzeug")
log.setLevel(logging.ERROR)

app = Flask(__name__)

_state: dict = {"status": "idle", "domains": [], "total_bytes": 0}
_lock = threading.Lock()

# ── Filesystem watcher (watchdog) ─────────────────────────────────────
_watch_clients: list[queue.Queue] = []   # one Queue per connected /api/watch client
_watch_lock    = threading.Lock()
_observer      = None                    # watchdog Observer instance

try:
    from watchdog.observers import Observer
    from watchdog.events import FileSystemEventHandler

    class _ChangeHandler(FileSystemEventHandler):
        """Debounce directory create/delete events and broadcast to SSE clients."""

        def __init__(self) -> None:
            self._timer: threading.Timer | None = None
            self._timer_lock = threading.Lock()

        def _push(self) -> None:
            with _watch_lock:
                for q in list(_watch_clients):
                    try:
                        q.put_nowait("change")
                    except queue.Full:
                        pass

        def _schedule(self) -> None:
            with self._timer_lock:
                if self._timer:
                    self._timer.cancel()
                self._timer = threading.Timer(1.5, self._push)
                self._timer.daemon = True
                self._timer.start()

        def on_created(self, event):
            if event.is_directory:
                self._schedule()

        def on_deleted(self, event):
            if event.is_directory:
                self._schedule()

    _watchdog_available = True

except ImportError:
    _watchdog_available = False


def _start_watching(domains: list) -> None:
    """Watch parent dirs of all scanned entry paths for directory changes."""
    if not _watchdog_available:
        return

    global _observer

    # Stop any existing observer
    if _observer and _observer.is_alive():
        _observer.stop()
        _observer.join(timeout=2)
        _observer = None

    # Collect unique parent directories that actually exist
    watch_dirs: set[str] = set()
    for domain in domains:
        for entry in (domain.get("entries") or []):
            raw = entry.get("path", "")
            if raw:
                parent = os.path.dirname(os.path.abspath(os.path.expanduser(raw)))
                if os.path.isdir(parent):
                    watch_dirs.add(parent)

    if not watch_dirs:
        return

    handler  = _ChangeHandler()
    _observer = Observer()
    for d in watch_dirs:
        _observer.schedule(handler, d, recursive=False)
    _observer.daemon = True
    _observer.start()


def _stop_watching() -> None:
    global _observer
    if _observer and _observer.is_alive():
        _observer.stop()
        _observer.join(timeout=2)
        _observer = None


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/status")
def api_status():
    with _lock:
        return jsonify({"status": _state["status"]})


@app.route("/api/results")
def api_results():
    with _lock:
        return jsonify(
            {"total_bytes": _state["total_bytes"], "domains": list(_state["domains"])}
        )


@app.route("/api/open_finder")
def open_finder():
    """Open a path in macOS Finder. Only paths under $HOME or known system dirs."""
    raw = request.args.get("path", "").strip()
    if not raw:
        return jsonify({"ok": False}), 400

    expanded = os.path.abspath(os.path.expanduser(raw))
    home = os.path.expanduser("~")
    allowed_roots = [home, "/System/Volumes", "/var/db", "/private/var/folders",
                     "/Library", "/Applications", "/opt/homebrew", "/usr/local"]
    if not any(expanded.startswith(r) for r in allowed_roots):
        return jsonify({"ok": False, "error": "path not allowed"}), 403

    if os.path.isfile(expanded):
        subprocess.run(["open", "-R", expanded], check=False, timeout=5)
    elif os.path.isdir(expanded):
        subprocess.run(["open", expanded], check=False, timeout=5)
    else:
        parent = os.path.dirname(expanded)
        if os.path.isdir(parent):
            subprocess.run(["open", parent], check=False, timeout=5)
    return jsonify({"ok": True})


@app.route("/api/check_sudo")
def check_sudo():
    """Return whether sudo currently needs a password (passwordless = False)."""
    r = subprocess.run(
        ["sudo", "-n", "true"],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        timeout=5,
    )
    return jsonify({"needs_password": r.returncode != 0})


@app.route("/api/sudo_auth", methods=["POST"])
def sudo_auth():
    """Receive and verify a sudo password from the frontend."""
    data = request.get_json(silent=True) or {}
    password = data.get("password", "")
    if not password:
        return jsonify({"ok": False, "error": "empty"}), 400

    # -k: invalidate cached creds; -S: read from stdin
    r = subprocess.run(
        "sudo -S -k true",
        shell=True,
        input=password + "\n",
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        timeout=10,
    )
    if r.returncode != 0:
        return jsonify({"ok": False, "error": "incorrect"}), 401

    from scanner import runner as _runner
    _runner.set_sudo_password(password)
    return jsonify({"ok": True})


@app.route("/api/ollama_rm", methods=["POST"])
def ollama_rm():
    """Remove a locally cached Ollama model via `ollama rm <model>`."""
    data = request.get_json(silent=True) or {}
    model = data.get("model", "").strip()
    if not model:
        return jsonify({"ok": False, "error": "no model specified"}), 400

    # Validate: only allow safe model-name characters (e.g. "llama3.2:3b")
    if not re.match(r'^[a-zA-Z0-9][a-zA-Z0-9:._/\-]*$', model):
        return jsonify({"ok": False, "error": "invalid model name"}), 400

    from scanner.services import ensure_ollama, get_ollama_bin

    if not ensure_ollama():
        return jsonify({"ok": False, "error": "ollama is not installed or did not start"}), 500

    ollama_bin = get_ollama_bin()
    if not ollama_bin:
        return jsonify({"ok": False, "error": "ollama not found"}), 500

    try:
        r = subprocess.run(
            [ollama_bin, "rm", model],
            capture_output=True,
            text=True,
            timeout=30,
        )
    except FileNotFoundError:
        return jsonify({"ok": False, "error": "ollama not found"}), 500

    if r.returncode == 0:
        return jsonify({"ok": True})
    return jsonify({"ok": False, "error": r.stderr.strip() or r.stdout.strip()}), 500


@app.route("/api/scan")
def api_scan():
    """SSE endpoint — streams Domain JSON objects as each scanner completes."""
    from scanner.aggregator import run_scan

    def generate():
        with _lock:
            _state["status"] = "scanning"
            _state["domains"] = []
            _state["total_bytes"] = 0

        total = 0
        try:
            for item in run_scan():
                # Sentinel dict emitted before each scanner starts
                if isinstance(item, dict) and "__scanning__" in item:
                    payload = {"scanning": item["__scanning__"], "i": item.get("i"), "n": item.get("n")}
                    yield f"data: {json.dumps(payload)}\n\n"
                    continue
                domain = item
                d = domain.to_dict()
                counted = domain.total_bytes if domain.counts_toward_total else 0
                with _lock:
                    _state["domains"].append(d)
                    _state["total_bytes"] += counted
                total += counted
                yield f"data: {json.dumps(d)}\n\n"
        finally:
            with _lock:
                _state["status"] = "complete"
                _state["total_bytes"] = total
            # Clear sudo password — don't keep it in memory after scan
            from scanner import runner as _runner
            _runner.clear_sudo_password()

        yield f"data: {json.dumps({'done': True, 'total_bytes': total})}\n\n"

        # Start watching paths from the completed scan
        with _lock:
            domains_snapshot = list(_state["domains"])
        _start_watching(domains_snapshot)

    return Response(
        stream_with_context(generate()),
        mimetype="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
            "Connection": "keep-alive",
        },
    )


@app.route("/api/watch")
def api_watch():
    """SSE endpoint — pushes a 'change' event when watched directories are modified."""

    def generate():
        q: queue.Queue = queue.Queue(maxsize=4)
        with _watch_lock:
            _watch_clients.append(q)
        try:
            while True:
                try:
                    msg = q.get(timeout=25)
                    yield f"data: {json.dumps({'type': msg})}\n\n"
                except queue.Empty:
                    # Keepalive comment — prevents proxies from closing the connection
                    yield ": keepalive\n\n"
        finally:
            with _watch_lock:
                try:
                    _watch_clients.remove(q)
                except ValueError:
                    pass

    return Response(
        stream_with_context(generate()),
        mimetype="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
            "Connection": "keep-alive",
        },
    )
