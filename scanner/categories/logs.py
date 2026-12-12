"""Logs & diagnostics scanner — crash reports and per-app logs."""
from __future__ import annotations

import os

from model import Domain, Entry, SafetyTag
from scanner import claims
from scanner.runner import du, du_children, fmt_age, last_activity, pretty


def scan() -> list[Domain]:
    domains: list[Domain] = []

    reports = "~/Library/Logs/DiagnosticReports"
    size = du(reports)
    if size:
        domains.append(Domain(
            id="logs.diagnostic_reports",
            name="Crash & Diagnostic Reports",
            category="logs",
            total_bytes=size,
            safety=SafetyTag.SAFE_TO_DELETE,
            description="App crash reports and spin dumps. Safe to delete.",
            entries=[Entry(path=reports, label=reports, bytes=size)],
            cleanup_command="rm -rf ~/Library/Logs/DiagnosticReports/*",
        ))

    entries = []
    for path, size in du_children("~/Library/Logs"):
        if os.path.basename(path) == "DiagnosticReports":
            continue
        size = claims.unclaimed_size(path, size)
        if size < 1024 * 1024:
            continue
        entries.append(Entry(path=pretty(path), label=os.path.basename(path), bytes=size,
                             details=f"last written {fmt_age(last_activity(path))}"))
    if entries:
        entries.sort(key=lambda e: e.bytes, reverse=True)
        domains.append(Domain(
            id="logs.user_logs",
            name="User Application Logs",
            category="logs",
            total_bytes=sum(e.bytes for e in entries),
            safety=SafetyTag.SAFE_TO_DELETE,
            description="Per-application log files in ~/Library/Logs.",
            entries=entries,
            cleanup_command=None,
        ))

    return domains
