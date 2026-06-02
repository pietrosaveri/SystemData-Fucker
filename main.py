import atexit
import sys
import threading
import time

PORT = 7681


def _start_flask() -> None:
    from server import app
    app.run(
        host="127.0.0.1",
        port=PORT,
        debug=True,
        threaded=True,
        use_reloader=False,
    )


def _warmup_services() -> None:
    """Start Ollama in the background at app launch.

    Docker is intentionally not started here; the UI tells the user to start
    Docker Desktop manually if they want Docker data included in the scan.
    """
    time.sleep(1)  # let Flask bind first
    from scanner.services import ensure_ollama
    threading.Thread(target=ensure_ollama, daemon=True).start()


if __name__ == "__main__":
    try:
        import webview  # pywebview
    except ImportError:
        print("pywebview is required. Install with:")
        print("  pip3 install pywebview")
        sys.exit(1)

    # Register cleanup so it runs even if pywebview exits non-normally
    from scanner.services import stop_services as _stop
    atexit.register(_stop)

    print("System Data Finder — starting…")

    flask_thread = threading.Thread(target=_start_flask, daemon=True)
    flask_thread.start()
    time.sleep(0.9)  # give Flask time to bind

    # Kick off Ollama warmup in the background
    warmup_thread = threading.Thread(target=_warmup_services, daemon=True)
    warmup_thread.start()

    window = webview.create_window(
        "System Data Finder",
        f"http://127.0.0.1:{PORT}",
        width=880,
        height=580,
        resizable=True,
    )
    webview.start()

    # Window closed — stop any services this app started
    from scanner.services import stop_services
    stop_services()
