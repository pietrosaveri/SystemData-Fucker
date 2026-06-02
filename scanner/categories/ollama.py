"""Ollama scanner — local LLM model blobs."""
from __future__ import annotations

import shlex

from model import Domain, Entry, SafetyTag
from scanner.runner import du, run_sync
from scanner.services import ensure_ollama, get_ollama_bin


def scan() -> list[Domain]:
    domains: list[Domain] = []

    # Start Ollama if installed but not running; wait until ready.
    if not ensure_ollama():
        return domains

    ollama_bin = get_ollama_bin()
    if not ollama_bin:
        return domains

    ollama_root = "~/.ollama/models"
    total = du(ollama_root) or du("~/.ollama")
    if not total:
        return domains

    entries: list[Entry] = []

    # List models via CLI
    stdout, _, rc = run_sync(f"{shlex.quote(ollama_bin)} list 2>/dev/null", timeout=15)
    if rc == 0 and stdout.strip():
        for line in stdout.strip().splitlines()[1:]:  # skip header
            parts = line.split()
            if len(parts) < 4:
                continue
            name = parts[0]
            size_val = parts[2]
            size_unit = parts[3] if len(parts) > 3 else "GB"
            # Skip cloud-backed (size == "-")
            if size_val == "-":
                continue
            from scanner.runner import parse_du
            size_bytes = parse_du(size_val + size_unit[0])
            if size_bytes == 0:
                try:
                    size_bytes = int(float(size_val) * (1024**3))  # assume GB
                except ValueError:
                    pass
            entries.append(Entry(
                path="~/.ollama/models",
                label=name,
                bytes=size_bytes,
                details=f"modified: {parts[-1] if len(parts) > 4 else '?'}",
            ))

    if not entries:
        entries.append(Entry(
            path="~/.ollama/models",
            label="Local models",
            bytes=total,
        ))

    domains.append(Domain(
        id="ollama.models",
        name="Ollama Local LLM Models",
        category="ai_models",
        total_bytes=total,
        safety=SafetyTag.SAFE_TO_DELETE,
        description="Locally cached LLM model weights. Re-downloadable via `ollama pull`.",
        entries=entries,
        cleanup_command="ollama list  # then: ollama rm <model-name>:<tag>",
    ))
    return domains
