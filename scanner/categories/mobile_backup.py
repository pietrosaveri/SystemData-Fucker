"""iOS device backups scanner — MobileSync/Backup."""
from __future__ import annotations

from model import Domain, Entry, SafetyTag
from scanner.runner import du, du_children


def scan() -> list[Domain]:
    domains: list[Domain] = []

    backup_root = "~/Library/Application Support/MobileSync/Backup"
    total = du(backup_root)
    if not total:
        return domains

    children = du_children(backup_root)
    entries = [
        Entry(
            path=p,
            label=p.split("/")[-1][:20] + "…",
            bytes=b,
            details="iOS device backup",
        )
        for p, b in sorted(children, key=lambda x: x[1], reverse=True)
    ]

    domains.append(Domain(
        id="backups.mobile_sync",
        name="iOS Device Backups",
        category="backups",
        total_bytes=total,
        safety=SafetyTag.SAFE_TO_DELETE,
        description=(
            f"{len(entries)} backup(s) found. Each backup can be 10–50 GB. "
            "Manage in Finder → iPhone → Manage Backups."
        ),
        entries=entries,
        cleanup_command=(
            'du -sh "$HOME/Library/Application Support/MobileSync/Backup/"* 2>/dev/null | sort -h'
        ),
        cleanup_impact="\u26a0 iOS device backup data is permanently deleted. You will not be able to restore your iPhone or iPad from these backups. Only delete if you have iCloud Backup enabled.",
    ))
    return domains
