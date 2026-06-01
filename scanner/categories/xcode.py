"""Xcode scanner — DerivedData, Archives, DeviceSupport, DocumentationCache."""
from __future__ import annotations

from model import Domain, Entry, SafetyTag
from scanner.runner import du, du_children, path_exists, run_sync


BASE = "~/Library/Developer/Xcode"


def scan() -> list[Domain]:
    domains: list[Domain] = []

    # ── DerivedData ────────────────────────────────────────────────
    dd_path = f"{BASE}/DerivedData"
    dd_size = du(dd_path)
    if dd_size:
        children = du_children(dd_path)
        entries = [
            Entry(path=p, label=p.split("/")[-1], bytes=b)
            for p, b in sorted(children, key=lambda x: x[1], reverse=True)[:20]
        ]
        domains.append(Domain(
            id="xcode.derived_data",
            name="Xcode DerivedData",
            category="build_cache",
            total_bytes=dd_size,
            safety=SafetyTag.REGENERABLE,
            description="Xcode build artifacts and indexes — recreated on next build.",
            entries=entries,
            cleanup_command=f'rm -rf "{dd_path.replace("~", "$HOME")}"/*',
            cleanup_impact="Next Xcode build will be slower as it recreates build artifacts, indexes, and code completion data.",
        ))

    # ── Archives ──────────────────────────────────────────────────
    arch_path = f"{BASE}/Archives"
    arch_size = du(arch_path)
    if arch_size:
        children = du_children(arch_path)
        entries = [
            Entry(path=p, label=p.split("/")[-1], bytes=b)
            for p, b in sorted(children, key=lambda x: x[1], reverse=True)[:20]
        ]
        domains.append(Domain(
            id="xcode.archives",
            name="Xcode Archives",
            category="ios_dev",
            total_bytes=arch_size,
            safety=SafetyTag.SAFE_TO_DELETE,
            description=".xcarchive bundles from distribution builds. Cannot be regenerated — only delete old ones.",
            entries=entries,
            cleanup_command=None,  # user must decide per-archive
            cleanup_impact="Archives cannot be recreated without rebuilding. Only delete distribution builds you no longer need.",
        ))

    # ── iOS DeviceSupport ─────────────────────────────────────────
    ds_path = f"{BASE}/iOS DeviceSupport"
    ds_size = du(ds_path)
    if ds_size:
        children = du_children(ds_path)
        entries = [
            Entry(path=p, label=p.split("/")[-1], bytes=b, details="debug symbols")
            for p, b in sorted(children, key=lambda x: x[1], reverse=True)
        ]
        domains.append(Domain(
            id="xcode.device_support",
            name="iOS Device Support",
            category="ios_dev",
            total_bytes=ds_size,
            safety=SafetyTag.SAFE_TO_DELETE,
            description="Per-iOS-version debug symbol packages. Keep only the version you actively debug on.",
            entries=entries,
            cleanup_command=f'ls "$HOME/Library/Developer/Xcode/iOS DeviceSupport"',
            cleanup_impact="Xcode re-downloads debug symbol packages (~500 MB \u2013 2 GB each) next time you connect a device running that iOS version.",
        ))

    # ── DocumentationCache + DocumentationIndex ────────────────────
    doc_paths = [
        (f"{BASE}/DocumentationCache", "DocumentationCache"),
        (f"{BASE}/DocumentationIndex", "DocumentationIndex"),
    ]
    doc_total = 0
    doc_entries: list[Entry] = []
    for path, label in doc_paths:
        size = du(path)
        if size:
            doc_total += size
            doc_entries.append(Entry(path=path, label=label, bytes=size))

    if doc_total:
        domains.append(Domain(
            id="xcode.doc_cache",
            name="Xcode Documentation Cache",
            category="build_cache",
            total_bytes=doc_total,
            safety=SafetyTag.REGENERABLE,
            description="Xcode documentation cache and index — rebuilt automatically on next launch.",
            entries=doc_entries,
            cleanup_command=(
                'rm -rf "$HOME/Library/Developer/Xcode/DocumentationCache" '
                '"$HOME/Library/Developer/Xcode/DocumentationIndex"'
            ),
            cleanup_impact="Xcode documentation browser is empty until re-indexed on next launch (typically 1\u20132 min).",
        ))

    return domains
