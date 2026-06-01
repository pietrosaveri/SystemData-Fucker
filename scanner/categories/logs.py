"""Logs & diagnostics scanner — DiagnosticReports, system logs."""
from __future__ import annotations

from model import Domain, Entry, SafetyTag
from scanner.runner import du


def scan() -> list[Domain]:
    domains: list[Domain] = []

    paths = [
        (
            "~/Library/Logs/DiagnosticReports",
            "logs.diagnostic_reports",
            "Crash & Diagnostic Reports",
            "logs",
            "App crash reports and spin dumps. Safe to delete.",
            "rm -rf ~/Library/Logs/DiagnosticReports/*",
            SafetyTag.SAFE_TO_DELETE,
        ),
        (
            "~/Library/Logs",
            "logs.user_logs",
            "User Application Logs",
            "logs",
            "Per-application log files in ~/Library/Logs.",
            None,
            SafetyTag.SAFE_TO_DELETE,
        ),
    ]

    for path, domain_id, name, category, desc, cmd, safety in paths:
        size = du(path)
        if size:
            domains.append(Domain(
                id=domain_id,
                name=name,
                category=category,
                total_bytes=size,
                safety=safety,
                description=desc,
                entries=[Entry(path=path, label=path, bytes=size)],
                cleanup_command=cmd,
            ))

    return domains
