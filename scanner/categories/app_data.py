"""Data of installed apps — the biggest per-app folders in your Library.

Chat apps (WhatsApp, Telegram, Slack), editors, browsers and creative tools
quietly store many GB of media, history and offline data in Containers,
Group Containers and Application Support. This is *your* data, so the app
does not suggest deleting it — it shows where the space is and how to clean
it from inside each app. Runs after all specific scanners, so anything they
already reported is subtracted.
"""
from __future__ import annotations

import os

from model import Domain, Entry, SafetyTag
from scanner import claims
from scanner.appindex import clean_bundle_id, get_index, looks_like_bundle_id, norm
from scanner.categories.orphans import _container_identifier
from scanner.runner import du_children, fmt_age, last_activity, pretty

_ROOTS = [
    ("~/Library/Containers", "Container"),
    ("~/Library/Group Containers", "Group Container"),
    ("~/Library/Application Support", "Application Support"),
]
_MIN_APP_BYTES = 200 * 1024**2

# Where to clean inside well-known apps
_HOW_TO_CLEAN = {
    "whatsapp": "WhatsApp → Settings → Storage and Data → Manage storage",
    "telegram": "Telegram → Settings → Data and Storage → Storage Usage",
    "slack": "Slack → Help → Troubleshooting → Clear Cache and Restart",
    "discord": "quit Discord, then delete its Cache / Code Cache folders",
    "code": "close old workspaces; remove unused extensions; see 'Data of Deleted Projects'",
    "mail": "Mail → Mailbox → Erase Deleted Items; remove old attachments",
    "messages": "System Settings → General → Storage → Messages",
    "docker": "Docker Desktop → Troubleshoot → Clean / Purge data",
    "chrome": "Chrome → Settings → Privacy → Delete browsing data",
    "google": "Chrome → Settings → Privacy → Delete browsing data; remove unused Chrome profiles",
    "minecraft": "Minecraft Launcher → Installations: delete old versions; remove unused worlds/mods",
    "deviceservice": "see 'Leftover Temporary Files' for stuck iPhone restore images",
    "claude": "Claude → Settings; old local data is stored per conversation/extension",
    "notion": "Notion → Settings → Clear cache",
    "spotify": "Spotify → Settings → Storage → Clear cache",
    "teams": "Teams → Settings → clear cache",
}


def _app_label(kind: str, ident: str) -> str:
    ix = get_index()
    if kind == "id":
        b = clean_bundle_id(ident).lower()
        for app in ix.apps:
            aid = app.bundle_id.lower()
            if aid and (b == aid or b.startswith(aid + ".") or aid.startswith(b + ".")):
                return app.name
        parts = clean_bundle_id(ident).split(".")
        return parts[-2] if len(parts) >= 3 and parts[-1].lower() in ("shared", "private", "group") else parts[-1]
    return ident


def scan() -> list[Domain]:
    apps: dict[str, dict] = {}
    for root, root_label in _ROOTS:
        for path, size in du_children(root):
            size = claims.unclaimed_size(path, size)
            if size < 50 * 1024**2:
                continue
            name = os.path.basename(path)
            ident = _container_identifier(path) if root_label == "Container" else ""
            ident = ident or clean_bundle_id(name)
            kind = "id" if looks_like_bundle_id(ident) else "name"
            label = _app_label(kind, ident)
            key = norm(label)
            a = apps.setdefault(key, {"label": label, "items": []})
            a["items"].append((path, root_label, size))

    entries: list[Entry] = []
    claim_paths: list[str] = []
    for key, a in apps.items():
        total = sum(s for _, _, s in a["items"])
        if total < _MIN_APP_BYTES:
            continue
        newest = max(last_activity(p) for p, _, _ in a["items"])
        where = ", ".join(f"{rl}: {os.path.basename(p)}" for p, rl, _ in
                          sorted(a["items"], key=lambda x: x[2], reverse=True))
        hint = next((h for k, h in _HOW_TO_CLEAN.items() if k in key), None)
        details = f"{where} · last used {fmt_age(newest)}"
        if hint:
            details += f" · clean up: {hint}"
        biggest = max(a["items"], key=lambda x: x[2])[0]
        entries.append(Entry(path=pretty(biggest), label=a["label"], bytes=total, details=details))
        claim_paths += [p for p, _, _ in a["items"]]
    if not entries:
        return []
    entries.sort(key=lambda e: e.bytes, reverse=True)
    return [Domain(
        id="app_data.installed",
        name="Data Stored by Installed Apps",
        category="app_data",
        total_bytes=sum(e.bytes for e in entries),
        safety=SafetyTag.USER_DATA,
        description=("The biggest per-app data folders of apps that are still installed (chat media, offline "
                     "files, browser profiles, editor state). This is your data — clean it from inside each app."),
        entries=entries[:40],
        cleanup_command=None,
        cleanup_impact="Deleting these folders directly can log you out or lose chats, media and settings.",
        claims=claim_paths,
    )]
