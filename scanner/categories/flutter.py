"""Flutter / Dart pub cache scanner."""
from __future__ import annotations

from model import Domain, Entry, SafetyTag
from scanner.runner import du, du_children


def scan() -> list[Domain]:
    domains: list[Domain] = []

    pub_root = "~/.pub-cache"
    total = du(pub_root)
    if not total:
        return domains

    children = du_children(pub_root)
    entries = [
        Entry(path=p, label=p.split("/")[-1], bytes=b)
        for p, b in sorted(children, key=lambda x: x[1], reverse=True)[:20]
    ]

    domains.append(Domain(
        id="flutter.pub_cache",
        name="Flutter / Dart Pub Cache",
        category="flutter",
        total_bytes=total,
        safety=SafetyTag.REGENERABLE,
        description="Dart package cache shared across all Flutter projects. Rebuilt on next `flutter pub get`.",
        entries=entries,
        cleanup_command="rm -rf ~/.pub-cache",
    ))
    return domains
