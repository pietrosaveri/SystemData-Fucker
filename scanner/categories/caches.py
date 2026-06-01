"""Caches scanner — ~/Library/Caches, Electron app caches, JetBrains."""
from __future__ import annotations

from model import Domain, Entry, SafetyTag
from scanner.runner import du, du_children, path_exists


def scan() -> list[Domain]:
    domains: list[Domain] = []

    # ── ~/Library/Caches (top-level buckets) ───────────────────────
    caches_root = "~/Library/Caches"
    children = du_children(caches_root)
    all_entries = sorted(
        [Entry(path=p, label=p.split("/")[-1], bytes=b) for p, b in children if b > 0],
        key=lambda e: e.bytes,
        reverse=True,
    )
    total_caches = sum(e.bytes for e in all_entries)

    # JetBrains entries split out separately
    jb_entries = [e for e in all_entries if "JetBrains" in e.label]
    jb_total   = sum(e.bytes for e in jb_entries)

    other_entries = [e for e in all_entries if "JetBrains" not in e.label]
    other_total   = sum(e.bytes for e in other_entries)

    if other_total:
        domains.append(Domain(
            id="caches.library",
            name="App Caches (~/Library/Caches)",
            category="caches",
            total_bytes=other_total,
            safety=SafetyTag.REGENERABLE,
            description="Per-application caches — browser, Electron apps, Xcode, etc. All regenerable.",
            entries=other_entries[:30],
            cleanup_command=None,
        ))

    if jb_total:
        jb_supp = du("~/Library/Application Support/JetBrains")
        all_jb = list(jb_entries)
        if jb_supp:
            all_jb.append(Entry(
                path="~/Library/Application Support/JetBrains",
                label="JetBrains AppSupport",
                bytes=jb_supp,
            ))
        domains.append(Domain(
            id="caches.jetbrains",
            name="JetBrains IDE Caches",
            category="caches",
            total_bytes=jb_total + (jb_supp or 0),
            safety=SafetyTag.REGENERABLE,
            description="IntelliJ, GoLand, AppCode etc. caches and state. Rebuilt on next IDE launch.",
            entries=all_jb,
            cleanup_command='rm -rf "$HOME/Library/Caches/JetBrains"',
        ))

    # ── Electron app support dirs (Slack, Discord, Code, Notion…) ─
    electron_names = [
        "Slack", "discord", "Code", "Notion", "Figma",
        "Microsoft Teams", "Spotify", "Zoom",
    ]
    el_entries: list[Entry] = []
    app_support = "~/Library/Application Support"
    for name in electron_names:
        cache_path = f"{app_support}/{name}/Cache"
        size = du(cache_path)
        if size:
            el_entries.append(Entry(path=cache_path, label=f"{name} Cache", bytes=size))
        # also check top-level size
        app_size = du(f"{app_support}/{name}")
        if app_size and not size:
            el_entries.append(Entry(
                path=f"{app_support}/{name}",
                label=name,
                bytes=app_size,
            ))

    el_entries.sort(key=lambda e: e.bytes, reverse=True)
    el_total = sum(e.bytes for e in el_entries)
    if el_total:
        domains.append(Domain(
            id="caches.electron",
            name="Electron App Caches",
            category="electron",
            total_bytes=el_total,
            safety=SafetyTag.REGENERABLE,
            description="Slack, Discord, VS Code, Notion and other Electron app caches.",
            entries=el_entries,
            cleanup_command='du -sh "$HOME/Library/Application Support/*/Cache" 2>/dev/null | sort -h',
        ))

    return domains
