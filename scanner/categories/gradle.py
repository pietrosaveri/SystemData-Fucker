"""Gradle cache scanner — dependency caches (per Gradle version) and daemon logs.

Wrapper distributions (one per Gradle version) are reported by the
toolchains scanner.
"""
from __future__ import annotations

import os

from model import Domain, Entry, SafetyTag
from scanner.runner import du_children, expand, fmt_age, last_activity, pretty


def _gradle_home() -> str:
    return expand(os.environ.get("GRADLE_USER_HOME", "~/.gradle"))


def scan() -> list[Domain]:
    home = _gradle_home()
    entries: list[Entry] = []
    for sub, what in (("caches", "dependency & build cache"), ("daemon", "daemon logs"),
                      ("native", "native libraries"), ("jdks", "auto-provisioned JDKs")):
        for path, size in du_children(os.path.join(home, sub)):
            if size < 1024 * 1024:
                continue
            entries.append(Entry(path=pretty(path), label=f"{sub}/{os.path.basename(path)}", bytes=size,
                                 details=f"{what} · last used {fmt_age(last_activity(path))}"))
    if not entries:
        return []
    entries.sort(key=lambda e: e.bytes, reverse=True)
    return [Domain(
        id="gradle.cache",
        name="Gradle Build Cache",
        category="gradle",
        total_bytes=sum(e.bytes for e in entries),
        safety=SafetyTag.REGENERABLE,
        description=("Gradle dependency cache, per-version build caches and daemon logs (Android, Kotlin, "
                     "Java projects). Folders for Gradle versions you no longer use are dead weight."),
        entries=entries,
        cleanup_command='rm -rf "$HOME/.gradle/caches" "$HOME/.gradle/daemon"',
        cleanup_impact="The next build re-downloads dependencies and is noticeably slower once.",
    )]
