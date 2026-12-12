"""Uninstalled-app leftovers — data that apps leave behind after you delete them.

Dragging an app to the Trash removes only the ``.app`` bundle. Its caches,
containers, settings, logs and support files stay in ``~/Library`` forever.
This scanner lists every Library folder whose owning app (or tool) is no
longer installed, grouped by app.

Detection
---------
* Folders named after a bundle ID (``com.vendor.product``) — Containers,
  Group Containers, Caches, Logs, HTTPStorages… — are matched against every
  installed app and its embedded helpers (high confidence).
* Plainly named folders (``~/Library/Application Support/Steam``) are matched
  by name against installed apps and command-line tools (medium confidence).
* Apple's own folders are never reported, except data of optional Apple apps
  (GarageBand, Logic, Final Cut, iWork…) when the app itself is gone.
"""
from __future__ import annotations

import os
import plistlib
import re

from model import Domain, Entry, SafetyTag
from scanner import claims
from scanner.appindex import (
    APPLE_OPTIONAL_APPS, KNOWN_FOLDER_OWNERS, SPLIT_VENDORS, _GENERIC, clean_bundle_id, get_index,
    is_apple_id, looks_like_bundle_id, norm, strip_digits,
)
from scanner.runner import (
    HOME, du_many, fmt_age, last_activity, list_children, pretty, shell_quote_path,
)

# (root, label, mode, primary)
#   mode    'id'    → only bundle-ID named items are considered
#           'mixed' → bundle IDs and plain names
#   primary → can create a new leftover group (secondary roots only attach
#             their small files to groups that already exist)
_ROOTS = [
    ("~/Library/Containers",             "Container",            "id",    True),
    ("~/Library/Group Containers",       "Group Container",      "mixed", True),
    ("~/Library/Application Support",    "Application Support",  "mixed", True),
    ("~/Library/Caches",                 "Cache",                "id",    True),
    ("~/Library/Logs",                   "Logs",                 "id",    True),
    ("~/Library",                        "Library",              "mixed", True),
    ("/Library/Application Support",     "Application Support (all users)", "mixed", True),
    ("~/Library/HTTPStorages",           "HTTP Storage",         "id",    False),
    ("~/Library/WebKit",                 "WebKit Data",          "id",    False),
    ("~/Library/Saved Application State", "Saved Window State",  "id",    False),
    ("~/Library/Application Scripts",    "App Scripts",          "id",    False),
    ("~/Library/Preferences",            "Preferences",          "id",    False),
    ("~/Library/Cookies",                "Cookies",              "id",    False),
]

# macOS-owned folder names that are not prefixed with com.apple
_SYSTEM_NAMES = {norm(n) for n in (
    # ~/Library root
    "Accessibility", "Accounts", "AppleMediaServices", "Application Scripts", "Application Support",
    "Assistant", "Assistants", "Audio", "Autosave Information", "Biome", "Caches", "Calendars",
    "CallServices", "ColorPickers", "ColorSync", "Colors", "Compositions", "Contacts",
    "ContainerManager", "Containers", "Cookies", "CoreFollowUp", "DES", "Daemon Containers",
    "DataAccess", "DataDeliveryServices", "Developer", "DoNotDisturb", "DuetExpertCenter",
    "Favorites", "Finance", "FinanceBackup", "FontCollections", "Fonts", "FrontBoard", "GameKit",
    "Group Containers", "HTTPStorages", "HomeKit", "IdentityServices", "Input Methods",
    "IntelligencePlatform", "Intents", "Internet Plug-Ins", "Keyboard", "Keyboard Layouts",
    "KeyboardServices", "Keychains", "LanguageModeling", "LaunchAgents", "LockdownMode", "Logs",
    "Mail", "Maps", "Messages", "Metadata", "Mobile Documents", "MobileDevice", "News", "Passes",
    "PersonalizationPortrait", "Photos", "PreferencePanes", "Preferences", "Printers",
    "PrivateCloudCompute", "Reminders", "ResponseKit", "Safari", "Safari Shared Data",
    "SafariSafeBrowsing", "SafariSandboxBroker", "Saved Application State", "Screen Savers",
    "ScreenRecordings", "Services", "Sharing", "Shortcuts", "Sounds", "Spelling", "Spotlight",
    "Staging", "StatusKit", "Suggestions", "SyncedPreferences", "Translation", "Trial",
    "UnifiedAssetFramework", "Weather", "WebKit", "iTunes", "Python", "Jupyter", "Google",
    "Android", "Group Containers", "Movies", "Music", "Pictures", "Application Scripts",
    "CloudStorage", "PDF Services", "Workflows", "QuickLook", "Frameworks", "Extensions",
    "Filters", "Image Capture", "Scripts", "Speech", "Voices", "Widgets", "Sync Services",
    "studentd", "homeenergyd", "Cloud Storage", "Group Containers",
    # ~/Library/Application Support
    "AddressBook", "Animoji", "App Store", "Automator", "CallHistoryDB", "CallHistoryTransactions",
    "CloudDocs", "ConfigurationProfiles", "ControlCenter", "CrashReporter", "DifferentialPrivacy",
    "DiskImages", "Dock", "FaceTime", "FileProvider", "Knowledge", "MobileSync", "SyncServices",
    "iCloud", "Caches", "default.store", "default.store-shm", "default.store-wal", "Quick Look",
    "StickiesDatabase", "SESStorage", "Apple", "AppleAccount", "accountsd", "networkserviceproxy",
    "Siri", "Wallpaper", "icdd", "icloudmailagent", "identityservicesd", "contactsd",
    "videosubscriptionsd", "locationaccessstored", "appplaceholdersyncd", "tipsd", "AppleSpell",
    "CoreParsec", "Mobile Documents", "Ubiquity", "ScreenTime", "Family", "TemporaryItems",
    "Xcode", "iMovie", "GarageBand_", "Logic_",
    # libraries / SDKs that write here on behalf of many apps
    "CEF", "IsolatedStorage", "JREInstaller", "io.sentry", "io.branch", "google-heartbeat-storage",
    "firestore", "Electron", "Symbols", "RefSrcSymbols", "SymbolSourceSymbols",
    # /Library/Application Support
    "Apple", "Script Editor", "CrashReporter", "Printers", "iLifeMediaBrowser", "Developer",
    "AppStoreContent", "ApplePushService", "Audio", "BTM", "Extensions", "MessageTracer",
    "Retail", "Satellites", "SystemPolicyConfiguration", "Universal Access",
)}

_UUID = re.compile(r"^[0-9A-F]{8}-[0-9A-F]{4}-[0-9A-F]{4}-[0-9A-F]{4}-[0-9A-F]{12}$", re.I)
_DAEMON = re.compile(r"^[a-z]+d$")  # 'contactsd', 'homeenergyd' — macOS daemons

_MIN_GROUP_BYTES = 1 * 1024 * 1024       # bundle-ID evidence
_MIN_NAMED_GROUP_BYTES = 5 * 1024 * 1024  # name-only evidence


def _container_identifier(path: str) -> str:
    meta = os.path.join(path, ".com.apple.containermanagerd.metadata.plist")
    try:
        with open(meta, "rb") as fh:
            data = plistlib.load(fh)
        return str(data.get("MCMMetadataIdentifier", "") or "")
    except Exception:
        return ""


def _identity(name: str, path: str, root_label: str) -> tuple[str, str] | None:
    """Return (kind, ident) where kind is 'id' or 'name'; None to skip."""
    base = name
    if base.endswith(".plist"):
        base = base[: -len(".plist")]
    if base.endswith(".savedState"):
        base = base[: -len(".savedState")]
    if base.endswith(".binarycookies"):
        base = base[: -len(".binarycookies")]
    if root_label.startswith("Container") and _UUID.match(base):
        ident = _container_identifier(path)
        return ("id", ident) if ident else None
    cleaned = clean_bundle_id(base)
    if looks_like_bundle_id(cleaned):
        return ("id", cleaned)
    return ("name", cleaned)


def _owner_status(kind: str, ident: str) -> str:
    ix = get_index()
    key = norm(ident)
    if key in KNOWN_FOLDER_OWNERS:
        hints = KNOWN_FOLDER_OWNERS[key]
        if not hints:
            return "installed"
        return "installed" if ix.evidence_present(hints) else "missing"
    if kind == "id":
        return ix.bundle_status(ident)
    return ix.name_status(ident)


def _group_key_and_label(kind: str, ident: str) -> tuple[str, str]:
    if kind == "id":
        cleaned = clean_bundle_id(ident)
        lower = cleaned.lower()
        if lower in APPLE_OPTIONAL_APPS:
            label = APPLE_OPTIONAL_APPS[lower]
            return norm(label), f"{label} (Apple)"
        parts = cleaned.split(".")
        vendor = parts[1] if len(parts) > 1 else parts[0]
        products = [p for p in parts[2:] if len(norm(p)) >= 2 and norm(p) not in _GENERIC]
        product = products[0] if products else vendor
        key = strip_digits(norm(product))
        label = _pretty_name(product)
        if norm(vendor) not in norm(product) and (len(norm(product)) <= 4 or norm(vendor) in SPLIT_VENDORS):
            label = f"{_pretty_name(vendor)} {label}"
        return key, label
    return strip_digits(norm(ident)), ident


def _pretty_name(s: str) -> str:
    s = re.sub(r"\d+$", "", s) or s
    words = re.split(r"[-_ ]+", s)
    return " ".join(w if any(c.isupper() for c in w) else w.capitalize() for w in words if w)


def _skip_name(name: str, root: str) -> bool:
    n = norm(name)
    if not n or name.startswith("."):
        return True
    if n in _SYSTEM_NAMES or name.lower().startswith(("com.apple", "apple")):
        return True
    if _DAEMON.match(name) and len(name) <= 30:
        return True
    return False


def scan() -> list[Domain]:
    ix = get_index()

    # group key -> {"label", "items": [(path, root_label, kind)], "has_id": bool}
    groups: dict[str, dict] = {}
    secondary: list[tuple[str, str, str, str]] = []  # (key, path, root_label, kind)

    for root, root_label, mode, primary in _ROOTS:
        children = list_children(root)
        for path in children:
            name = os.path.basename(path)
            if root_label == "Library" and not os.path.isdir(path):
                continue
            if claims.is_claimed(path):
                continue
            ident = _identity(name, path, root_label)
            if ident is None:
                continue
            kind, value = ident
            if kind == "id":
                if is_apple_id(value) and value.lower() not in APPLE_OPTIONAL_APPS:
                    continue
            else:
                if mode == "id" and norm(value) not in KNOWN_FOLDER_OWNERS:
                    continue
                if _skip_name(value, root):
                    continue
            if _owner_status(kind, value) != "missing":
                continue

            key, label = _group_key_and_label(kind, value)
            if not key:
                continue
            if primary:
                g = groups.setdefault(key, {"label": label, "items": [], "has_id": False})
                g["items"].append((path, root_label, kind))
                if kind == "id":
                    g["has_id"] = True
                elif not g.get("named_label"):
                    g["named_label"] = label  # nicer human capitalisation from folder names
            else:
                secondary.append((key, path, root_label, kind))

    # Optional Apple music apps keep huge sound libraries outside ~/Library
    if not ix.evidence_present(["com.apple.garageband10", "com.apple.logic10", "com.apple.mainstage3"]):
        for p in ("/Library/Application Support/GarageBand", "/Library/Application Support/Logic",
                  "/Library/Audio/Apple Loops", "~/Library/Application Support/GarageBand",
                  "~/Library/Audio/Apple Loops"):
            if os.path.isdir(os.path.expanduser(p)):
                g = groups.setdefault("garageband", {"label": "GarageBand / Logic sound library (Apple)",
                                                     "items": [], "has_id": True})
                g["items"].append((os.path.expanduser(p), "Sound library", "id"))

    # Merge groups whose keys are prefixes of each other ('unity' + 'unityhubupdater')
    for key in sorted(groups, key=len):
        if key not in groups or len(key) < 5:
            continue
        for other in [k for k in groups if k != key and k.startswith(key)]:
            groups[key]["items"].extend(groups[other]["items"])
            groups[key]["has_id"] = groups[key]["has_id"] or groups[other]["has_id"]
            groups[key].setdefault("named_label", groups[other].get("named_label"))
            del groups[other]

    # Attach secondary (small) items to existing groups only
    for key, path, root_label, kind in secondary:
        target = key if key in groups else next(
            (k for k in groups if len(k) >= 5 and (key.startswith(k) or k.startswith(key))), None)
        if target:
            groups[target]["items"].append((path, root_label, kind))

    all_paths = [p for g in groups.values() for p, _, _ in g["items"]]
    sizes = du_many(all_paths)

    domains: list[Domain] = []
    small_entries: list[Entry] = []
    for key, g in groups.items():
        entries: list[Entry] = []
        newest = 0.0
        total = 0
        for path, root_label, kind in g["items"]:
            size = claims.unclaimed_size(path, sizes.get(path, 0))
            ts = last_activity(path)
            newest = max(newest, ts)
            total += size
            entries.append(Entry(
                path=pretty(path),
                label=f"{root_label}: {os.path.basename(path)}",
                bytes=size,
                details=f"last modified {fmt_age(ts)}",
            ))
        entries.sort(key=lambda e: e.bytes, reverse=True)
        label = g.get("named_label") or g["label"]
        confidence = "high" if g["has_id"] else "medium"
        threshold = _MIN_GROUP_BYTES if g["has_id"] else _MIN_NAMED_GROUP_BYTES
        if total < threshold:
            for e in entries:
                e.label = f"{label} — {e.label}"
            small_entries.extend(entries)
            continue

        needs_sudo = any(not p.startswith(HOME + "/") for p, _, _ in g["items"])
        rm_lines = [
            ("sudo rm -rf " if not p.startswith(HOME + "/") else "rm -rf ") + shell_quote_path(p)
            for p, _, _ in sorted(g["items"], key=lambda it: sizes.get(it[0], 0), reverse=True)
        ]
        domains.append(Domain(
            id=f"orphans.{key}",
            name=f"{label}",
            category="orphans",
            total_bytes=total,
            safety=SafetyTag.SAFE_TO_DELETE,
            description=(
                f"Left behind by an app or tool that is no longer installed "
                f"({len(entries)} location{'s' if len(entries) != 1 else ''}, "
                f"last activity {fmt_age(newest)}). Match confidence: {confidence}"
                + (" — matched by bundle ID." if confidence == "high" else
                   " — matched by folder name only; check the app is really gone.")
            ),
            entries=entries,
            cleanup_command="\n".join(rm_lines),
            cleanup_impact=(
                "Removes settings, caches and data of an app that is no longer installed. "
                "If you reinstall the app later it starts fresh (logins, preferences and any "
                "documents stored inside its container are lost — check for files you want to keep)."
                + (" Some paths are outside your home folder and need an administrator password."
                   if needs_sudo else "")
            ),
            summary="not installed",
        ))

    small_total = sum(e.bytes for e in small_entries)
    if small_entries and small_total >= 1024 * 1024:
        small_entries.sort(key=lambda e: e.bytes, reverse=True)
        domains.append(Domain(
            id="orphans.small",
            name="Small leftovers (many uninstalled apps)",
            category="orphans",
            total_bytes=small_total,
            safety=SafetyTag.SAFE_TO_DELETE,
            description=(f"{len(small_entries)} small folders from apps that are no longer installed. "
                         "Individually tiny, but they add up."),
            entries=small_entries[:80],
            cleanup_command=None,
            cleanup_impact="Removes settings and caches of apps that are no longer installed.",
        ))

    domains.sort(key=lambda d: d.total_bytes, reverse=True)
    return domains
