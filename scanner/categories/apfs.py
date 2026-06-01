"""APFS snapshots scanner — Time Machine local snapshots + update blobs."""
from __future__ import annotations

from model import Domain, Entry, SafetyTag
from scanner.runner import run_sync


def scan() -> list[Domain]:
    domains: list[Domain] = []

    # ── List local snapshots ───────────────────────────────────────
    stdout, _, rc = run_sync("tmutil listlocalsnapshots / 2>/dev/null", timeout=20)
    snapshots: list[str] = []
    if rc == 0:
        for line in stdout.strip().splitlines():
            line = line.strip()
            if line.startswith("com.apple."):
                snapshots.append(line)

    # ── diskutil to get snapshot details ─────────────────────────
    entries: list[Entry] = []
    total_bytes = 0

    for snap in snapshots:
        is_update = "os.update" in snap or "update" in snap.lower()
        # Size from snapshot names is hard to get without sudo; approximate 0
        entries.append(Entry(
            path=snap,
            label=snap,
            bytes=0,
            details="OS update snapshot (non-purgeable)" if is_update else "Time Machine local snapshot",
        ))

    # Try diskutil apfs listSnapshots for size info
    du_out, _, rc2 = run_sync(
        "diskutil apfs listSnapshots / 2>/dev/null", timeout=20
    )
    if rc2 == 0 and du_out:
        # Parse "Snapshot Disk Usage:" lines if present
        import re
        for m in re.finditer(r"XID\s+(\d+).*?Purgeable:\s*(No|Yes)", du_out, re.DOTALL | re.I):
            pass  # detailed parsing not reliable without sudo — entries already added

    # Estimate via Spotlight — /System/Volumes/Data snapshot dir size
    stdout2, _, _ = run_sync(
        "sudo du -sh /System/Volumes/Data/.Snapshots 2>/dev/null || "
        "sudo du -sh /.MobileBackups 2>/dev/null",
        timeout=15,
    )
    if stdout2:
        parts = stdout2.split()
        if parts:
            from scanner.runner import parse_du
            total_bytes = parse_du(parts[0])

    if not snapshots and not total_bytes:
        return domains

    if not total_bytes and snapshots:
        # Unknown size — report count only
        total_bytes = 0

    domains.append(Domain(
        id="system.apfs_snapshots",
        name="APFS Local Snapshots",
        category="system",
        total_bytes=total_bytes,
        safety=SafetyTag.SYSTEM_CRITICAL,
        description=(
            f"{len(snapshots)} local snapshot(s) found. Includes Time Machine backups and "
            "OS update blobs. macOS auto-purges purgeable snapshots under disk pressure."
        ),
        entries=entries,
        cleanup_command="sudo tmutil thinlocalsnapshots / 999999999999 4",
        cleanup_impact="\u26a0 APFS snapshots are used for Time Machine point-in-time recovery. Thinning reduces restore points available. macOS auto-purges purgeable snapshots under disk pressure.",
    ))

    # ── Spotlight index ────────────────────────────────────────────
    from scanner.runner import du
    spot_size = du("/System/Volumes/Data/.Spotlight-V100")
    if spot_size:
        domains.append(Domain(
            id="system.spotlight",
            name="Spotlight Index",
            category="system",
            total_bytes=spot_size,
            safety=SafetyTag.REGENERABLE,
            description="Spotlight search index. Automatically rebuilt after deletion. Can reach 5–10 GB on large volumes.",
            entries=[Entry(
                path="/System/Volumes/Data/.Spotlight-V100",
                label=".Spotlight-V100",
                bytes=spot_size,
            )],
            cleanup_command="sudo mdutil -E /",
        ))

    return domains
