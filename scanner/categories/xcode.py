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

    # ── Other Xcode / simulator caches ────────────────────────────
    extra = [
        (f"{BASE}/watchOS DeviceSupport", "watchOS DeviceSupport", "debug symbols for Apple Watch"),
        (f"{BASE}/tvOS DeviceSupport", "tvOS DeviceSupport", "debug symbols for Apple TV"),
        (f"{BASE}/macOS DeviceSupport", "macOS DeviceSupport", "debug symbols for Macs"),
        (f"{BASE}/visionOS DeviceSupport", "visionOS DeviceSupport", "debug symbols for Vision Pro"),
        (f"{BASE}/Products", "Products", "build products of archived/exported apps"),
        (f"{BASE}/UserData/Previews", "SwiftUI Previews", "preview simulators and builds"),
        (f"{BASE}/iOS Device Logs", "iOS Device Logs", "logs pulled from connected devices"),
        (f"{BASE}/DeviceLogs", "Device Logs", "logs pulled from connected devices"),
        ("~/Library/Developer/CoreSimulator/Caches", "Simulator caches", "dyld shared caches for simulators"),
        ("~/Library/Developer/CoreSimulator/Temp", "Simulator temp files", "temporary simulator data"),
        ("~/Library/Developer/XCPGDevices", "Playground devices", "Swift Playground simulators"),
        ("~/Library/Developer/Xcode/Archives", None, None),
    ]
    x_entries = []
    for path, label, what in extra:
        if label is None:
            continue
        size = du(path)
        if size >= 1024 * 1024:
            x_entries.append(Entry(path=path, label=label, bytes=size, details=what))
    if x_entries:
        x_entries.sort(key=lambda e: e.bytes, reverse=True)
        domains.append(Domain(
            id="xcode.other_caches",
            name="Xcode & Simulator Caches",
            category="build_cache",
            total_bytes=sum(e.bytes for e in x_entries),
            safety=SafetyTag.REGENERABLE,
            description="Other Xcode caches: device symbols for watchOS/tvOS, SwiftUI preview data, simulator dyld caches, device logs.",
            entries=x_entries,
            cleanup_command=('xcrun simctl --set previews delete all\n'
                             'rm -rf "$HOME/Library/Developer/CoreSimulator/Caches"'),
            cleanup_impact="Xcode recreates these when needed; the next preview or simulator boot is slower once.",
        ))

    return domains
