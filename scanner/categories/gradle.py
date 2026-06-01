"""Gradle cache scanner — caches, daemon, wrapper."""
from __future__ import annotations

from model import Domain, Entry, SafetyTag
from scanner.runner import du


def scan() -> list[Domain]:
    domains: list[Domain] = []

    paths = [
        ("~/.gradle/caches",  "Gradle caches",  "rm -rf ~/.gradle/caches"),
        ("~/.gradle/daemon",  "Gradle daemon",  "rm -rf ~/.gradle/daemon"),
        ("~/.gradle/wrapper", "Gradle wrapper", None),
    ]

    entries: list[Entry] = []
    total = 0
    for path, label, _ in paths:
        size = du(path)
        if size:
            total += size
            entries.append(Entry(path=path, label=label, bytes=size))

    if not total:
        return domains

    domains.append(Domain(
        id="gradle.cache",
        name="Gradle Build Cache",
        category="gradle",
        total_bytes=total,
        safety=SafetyTag.REGENERABLE,
        description="Gradle dependency cache and daemon state. Re-downloaded on next build.",
        entries=entries,
        cleanup_command="rm -rf ~/.gradle/caches ~/.gradle/daemon",
    ))
    return domains
