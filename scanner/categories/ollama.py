"""Ollama scanner — local LLM models, read straight from Ollama's manifests.

No Ollama server is needed (and none is started): each manifest lists the
blobs (layers) a model uses, so sizes come from the files on disk. Blobs shared
by several models are counted once in the total.
"""
from __future__ import annotations

import json
import os

from model import Domain, Entry, SafetyTag
from scanner.runner import du, expand, fmt_age


def _models_dir() -> str:
    return expand(os.environ.get("OLLAMA_MODELS", "~/.ollama/models"))


def scan() -> list[Domain]:
    root = _models_dir()
    total = du(root)
    if not total:
        return []

    manifests = os.path.join(root, "manifests")
    blobs = os.path.join(root, "blobs")
    entries: list[Entry] = []
    for dirpath, _dirs, files in os.walk(manifests):
        for tag in files:
            if tag.startswith("."):
                continue
            path = os.path.join(dirpath, tag)
            try:
                with open(path, encoding="utf-8") as fh:
                    manifest = json.load(fh)
            except Exception:
                continue
            size = 0
            for layer in (manifest.get("layers") or []) + [manifest.get("config") or {}]:
                digest = str(layer.get("digest", "")).replace(":", "-")
                blob = os.path.join(blobs, digest)
                if digest and os.path.isfile(blob):
                    size += os.path.getsize(blob)
            rel = os.path.relpath(dirpath, manifests).split(os.sep)
            # registry.ollama.ai/library/<model>/<tag>  ->  <model>:<tag>
            if len(rel) >= 3 and rel[1] == "library":
                name = f"{'/'.join(rel[2:])}:{tag}"
            else:
                name = f"{'/'.join(rel[1:])}:{tag}" if len(rel) > 1 else f"{rel[0]}:{tag}"
            cloud = size < 1024 * 1024
            entries.append(Entry(
                path="~/.ollama/models",
                label=name,
                bytes=size,
                details=("cloud model (runs remotely, nothing downloaded)" if cloud else
                         f"pulled {fmt_age(os.path.getmtime(path))}"),
            ))

    local = [e for e in entries if e.bytes >= 1024 * 1024]
    local.sort(key=lambda e: e.bytes, reverse=True)
    if not local and total < 50 * 1024 * 1024:
        return []
    if not local:
        local = [Entry(path="~/.ollama/models", label="Local models", bytes=total)]

    return [Domain(
        id="ollama.models",
        name="Ollama Local LLM Models",
        category="ai_models",
        total_bytes=total,
        safety=SafetyTag.SAFE_TO_DELETE,
        description=f"{len(local)} locally downloaded model(s). Re-downloadable via `ollama pull`.",
        entries=local,
        cleanup_command="ollama list  # then: ollama rm <model-name>:<tag>",
    )]
