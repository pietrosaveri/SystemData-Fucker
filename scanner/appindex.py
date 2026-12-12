"""Installed-software index — answers "is the app that owns this folder still installed?".

Built once per scan from:
  * every application bundle Spotlight knows about (``mdfind``), plus the
    standard Applications folders (in case Spotlight is disabled),
  * bundle IDs of helpers, login items, extensions and system extensions
    embedded inside those apps,
  * command-line tools found on PATH and in common tool directories.

Matching is deliberately conservative: a folder is only reported as an
orphan when neither its bundle ID, its vendor/product, nor its name matches
anything installed.
"""
from __future__ import annotations

import glob
import json
import os
import platform
import plistlib
import re
import threading
from dataclasses import dataclass

from scanner.runner import HOME, run_args

# Generic bundle-ID components that say nothing about the owning product.
_GENERIC = {
    "com", "org", "net", "io", "app", "apps", "co", "de", "it", "fr", "uk", "us", "me", "dev",
    "mac", "macos", "osx", "desktop", "helper", "helpers", "agent", "daemon", "service",
    "services", "extension", "extensions", "plugin", "launcher", "updater", "update",
    "installer", "group", "groups", "shared", "client", "main", "core", "ui", "xpc",
    "framework", "the", "inc", "ltd", "llc", "gmbh", "software", "studio", "pro", "free",
    "lite", "beta", "preview", "cloud", "mobile", "ios", "x", "v2", "v3",
    "autoupdate", "autoupdater", "sparkle", "install", "uninstall", "uninstaller", "setup",
    "crashreporter", "crashhandler", "notifications", "notificationcenter", "respawn",
    "loginitem", "launchagent", "smcwrite", "networkextension", "finder", "findersync",
}

# Generic app names (installers, updaters bundled by many apps) — never used as evidence.
_GENERIC_APP_NAMES = {norm_ for norm_ in (
    "install", "installer", "setup", "uninstall", "uninstaller", "uninstallproduct", "updater",
    "autoupdate", "helper", "launcher", "agent", "crashreporter", "crashhandler", "logtransport",
)}

# Vendors that ship many unrelated products: for these, a vendor match alone
# does not prove the product is installed (VS Code does not keep Teams data alive).
SPLIT_VENDORS = {"microsoft", "google", "apple", "amazon", "facebook", "meta", "jetbrains", "autodesk"}

# Shared components that belong to a *family* of products. Value: list of bundle-ID
# prefixes; the component is "installed" when any app with one of those prefixes is.
SHARED_VENDOR_COMPONENTS: dict[str, list[str]] = {
    "com.google.keystone": ["com.google."],
    "com.google.googleupdater": ["com.google."],
    "com.google.softwareupdate": ["com.google."],
    "com.adobe": ["com.adobe."],
    "com.microsoft.autoupdate": [
        "com.microsoft.word", "com.microsoft.excel", "com.microsoft.powerpoint",
        "com.microsoft.outlook", "com.microsoft.onenote", "com.microsoft.teams",
        "com.microsoft.edgemac", "com.microsoft.onedrive", "com.microsoft.rdc",
        "com.microsoft.skype", "com.microsoft.office", "com.microsoft.wdav",
    ],
    "com.microsoft.office": ["com.microsoft.word", "com.microsoft.excel", "com.microsoft.powerpoint",
                             "com.microsoft.outlook", "com.microsoft.onenote"],
    "office": ["com.microsoft.word", "com.microsoft.excel", "com.microsoft.powerpoint",
               "com.microsoft.outlook", "com.microsoft.onenote"],
    "com.microsoft.oneauth": ["com.microsoft.word", "com.microsoft.excel", "com.microsoft.powerpoint",
                              "com.microsoft.outlook", "com.microsoft.onenote", "com.microsoft.teams",
                              "com.microsoft.onedrive", "com.microsoft.edgemac"],
}

# Plain folder names whose owner is not obvious from the name.
# Value: evidence that the owner is installed (bundle-ID prefixes, app names or commands).
KNOWN_FOLDER_OWNERS: dict[str, list[str]] = {
    "kotlin": ["com.google.android.studio", "com.jetbrains.", "kotlinc", "kotlin", "gradle"],
    "jetbrains": ["com.jetbrains."],
    "arduino15": ["cc.arduino.", "arduino", "arduinoide", "arduino-cli"],
    "unity": ["com.unity3d.", "unityhub", "unity"],
    "ngl": ["com.adobe."],
    "osp": ["org.opensourcephysics", "tracker"],
    "mathworks": ["com.mathworks.", "matlab"],
    "steam": ["com.valvesoftware.steam", "steam"],
    "cef": [],  # Chromium Embedded Framework — shared by many apps, never flag
    # Developer-tool caches: owned by a command-line tool, not an app
    "homebrew": ["brew"],
    "pip": ["pip", "pip3", "python3"],
    "pypoetry": ["poetry"],
    "uv": ["uv"],
    "yarn": ["yarn"],
    "pnpm": ["pnpm"],
    "cocoapods": ["pod"],
    "typescript": ["tsc", "node"],
    "nodegyp": ["node", "npm"],
    "nextswc": ["next", "node"],
    "msplaywright": ["node", "npx", "playwright"],
    "msplaywrightgo": ["go"],
    "gobuild": ["go"],
    "orgswiftswiftpm": ["swift"],
    "deno": ["deno"],
    "bun": ["bun"],
    "gradle": ["gradle", "com.google.android.studio", "com.jetbrains."],
    "copilot": ["gh", "copilot", "com.microsoft.vscode", "com.github."],
    "vscodecpptools": ["com.microsoft.vscode"],
    "ollama": ["ollama"],
    "aws": ["aws"],
    "kitty": ["kitty", "net.kovidgoyal.kitty"],
    "zig": ["zig"],
    "rustup": ["rustup"],
    "golangcilint": ["golangci-lint"],
    "comamazonawsjsii": ["cdk", "npx", "node"],
    "jsii": ["cdk", "npx", "node"],
}

# Apple apps that are optional downloads (their data is fair game when the app is gone).
APPLE_OPTIONAL_APPS = {
    "com.apple.garageband10": "GarageBand",
    "com.apple.garageband": "GarageBand",
    "com.apple.logic10": "Logic Pro",
    "com.apple.finalcut": "Final Cut Pro",
    "com.apple.finalcutapp": "Final Cut Pro",
    "com.apple.imovieapp": "iMovie",
    "com.apple.motionapp": "Motion",
    "com.apple.compressor": "Compressor",
    "com.apple.mainstage3": "MainStage",
    "com.apple.iwork.pages": "Pages",
    "com.apple.iwork.keynote": "Keynote",
    "com.apple.iwork.numbers": "Numbers",
}

_TEAM_PREFIX = re.compile(r"^[A-Z0-9]{10}\.")
_BUNDLE_ID = re.compile(r"^[A-Za-z0-9-]+(\.[A-Za-z0-9_-]+){2,}$")

_EXTRA_BIN_DIRS = [
    "/opt/homebrew/bin", "/opt/homebrew/sbin", "/usr/local/bin", "/usr/local/sbin",
    "~/.local/bin", "~/.cargo/bin", "~/go/bin", "~/.bun/bin", "~/.deno/bin",
    "~/.volta/bin", "~/.npm-global/bin", "~/flutter/bin", "~/.pub-cache/bin",
    "~/.dotnet/tools", "~/.rd/bin", "~/.docker/bin", "/Applications/Docker.app/Contents/Resources/bin",
]


def norm(s: str) -> str:
    """Lower-case alphanumerics only: 'Visual Studio Code' -> 'visualstudiocode'."""
    return re.sub(r"[^a-z0-9]", "", s.lower())


def strip_digits(s: str) -> str:
    return re.sub(r"\d+$", "", s) or s


def looks_like_bundle_id(name: str) -> bool:
    return bool(_BUNDLE_ID.match(name))


def clean_bundle_id(name: str) -> str:
    """'UBF8T346G9.com.microsoft.teams' / 'group.net.whatsapp.x' -> 'com.microsoft.teams' / 'net.whatsapp.x'."""
    s = _TEAM_PREFIX.sub("", name)
    for prefix in ("group.", "groups."):
        if s.lower().startswith(prefix):
            s = s[len(prefix):]
    if s.lower().endswith(".savedstate"):
        s = s[: -len(".savedState")]
    return s


def is_apple_id(bid: str) -> bool:
    b = clean_bundle_id(bid).lower()
    return b.startswith("com.apple.") or b == "com.apple"


@dataclass
class AppInfo:
    path: str
    bundle_id: str
    name: str
    executable: str
    version: str


class AppIndex:
    def __init__(self) -> None:
        self.apps: list[AppInfo] = []
        self.bundle_ids: set[str] = set()        # lower-case
        self.name_tokens: set[str] = set()       # normalised app names / executables
        self.id_tokens: set[str] = set()         # normalised non-generic bundle-ID parts
        self.vendors: set[str] = set()           # second bundle-ID component
        self.vendor_products: set[tuple[str, str]] = set()
        self.commands: set[str] = set()
        self.ext_publishers: set[str] = set()     # editor-extension publishers ('openai', 'ms-python')
        self.ext_tokens: set[str] = set()
        self.host_arch = platform.machine()      # 'arm64' or 'x86_64'
        self._build()

    # ── construction ────────────────────────────────────────────────
    def _app_paths(self) -> list[str]:
        paths: set[str] = set()
        out, rc = run_args(["mdfind", 'kMDItemContentType == "com.apple.application-bundle"'], timeout=20)
        if rc == 0:
            paths.update(p for p in out.splitlines() if p.endswith(".app"))
        patterns = [
            "/Applications/*.app", "/Applications/*/*.app", "/Applications/Setapp/*.app",
            "/System/Applications/*.app", "/System/Applications/Utilities/*.app",
            f"{HOME}/Applications/*.app", f"{HOME}/Applications/*/*.app",
        ]
        for pat in patterns:
            paths.update(glob.glob(pat))
        return sorted(p for p in paths if "/.Trash/" not in p and "/.Trashes/" not in p)

    @staticmethod
    def _read_plist(path: str) -> dict:
        try:
            with open(path, "rb") as fh:
                data = plistlib.load(fh)
            return data if isinstance(data, dict) else {}
        except Exception:
            return {}

    def _add_bundle_id(self, bid: str) -> None:
        if not bid:
            return
        b = bid.lower()
        self.bundle_ids.add(b)
        parts = b.split(".")
        if len(parts) >= 2:
            vendor = norm(parts[1])
            self.vendors.add(vendor)
            for part in parts[2:]:
                p = norm(part)
                if len(p) >= 3 and p not in _GENERIC:
                    self.id_tokens.add(p)
                    self.vendor_products.add((vendor, strip_digits(p)))

    def _add_name(self, name: str) -> None:
        n = norm(name)
        if len(n) >= 3 and n not in _GENERIC_APP_NAMES:
            self.name_tokens.add(n)
            self.name_tokens.add(strip_digits(n))

    def _build(self) -> None:
        for app_path in self._app_paths():
            info = self._read_plist(os.path.join(app_path, "Contents", "Info.plist"))
            bid = str(info.get("CFBundleIdentifier", "") or "")
            name = str(info.get("CFBundleDisplayName") or info.get("CFBundleName") or "")
            name = re.sub(r"[\u200e\u200f\u202a-\u202e\u2066-\u2069]", "", name).strip()
            exe = str(info.get("CFBundleExecutable", "") or "")
            stem = os.path.basename(app_path)[:-4]
            self.apps.append(AppInfo(app_path, bid, name or stem, exe,
                                     str(info.get("CFBundleShortVersionString", "") or "")))
            self._add_bundle_id(bid)
            nested = ".app/" in app_path[: -len(os.path.basename(app_path))]
            if not nested:
                for n in (name, stem, exe):
                    self._add_name(n)
            # Embedded helpers / extensions / launch services
            contents = os.path.join(app_path, "Contents")
            for pat in ("Library/LoginItems/*.app", "PlugIns/*.appex", "XPCServices/*.xpc",
                        "Library/SystemExtensions/*.systemextension", "Library/LaunchServices/*"):
                for sub in glob.glob(os.path.join(contents, pat)):
                    if sub.endswith((".app", ".appex", ".xpc", ".systemextension")):
                        sub_info = self._read_plist(os.path.join(sub, "Contents", "Info.plist"))
                        self._add_bundle_id(str(sub_info.get("CFBundleIdentifier", "") or ""))
                    else:
                        self._add_bundle_id(os.path.basename(sub))

        # Editor extensions (VS Code, Cursor, Windsurf…) also own Library folders
        for ext_root in ("~/.vscode/extensions", "~/.vscode-insiders/extensions", "~/.cursor/extensions",
                         "~/.windsurf/extensions", "~/.vscode-oss/extensions", "~/.antigravity/extensions"):
            root = os.path.expanduser(ext_root)
            if not os.path.isdir(root):
                continue
            for name in os.listdir(root):
                m = re.match(r"^([^.]+)\.(.+?)-\d+\.\d+", name)
                if not m:
                    continue
                publisher, ext = m.group(1), m.group(2)
                self._add_name(ext)
                self.ext_publishers.add(norm(publisher))
                for part in re.split(r"[-_.]", ext):
                    if len(part) >= 4:
                        self.ext_tokens.add(norm(part))

        bin_dirs = os.environ.get("PATH", "").split(":") + [os.path.expanduser(d) for d in _EXTRA_BIN_DIRS]
        for d in dict.fromkeys(bin_dirs):
            if not d or not os.path.isdir(d):
                continue
            try:
                for entry in os.scandir(d):
                    if entry.name.startswith("."):
                        continue
                    self.commands.add(entry.name.lower())
            except OSError:
                continue

    # ── queries ─────────────────────────────────────────────────────
    def has_command(self, name: str) -> bool:
        return name.lower() in self.commands

    def find_apps(self, predicate) -> list[AppInfo]:
        return [a for a in self.apps if predicate(a)]

    def bundle_status(self, raw_id: str) -> str:
        """Return 'system', 'installed', 'vendor' (same vendor installed) or 'missing'."""
        bid = clean_bundle_id(raw_id)
        b = bid.lower()
        if b.startswith("com.apple."):
            return "installed" if b not in APPLE_OPTIONAL_APPS or self._apple_app_present(b) else "missing"

        # Exact / parent / child bundle-ID relation
        if b in self.bundle_ids:
            return "installed"
        for iid in self.bundle_ids:
            if b.startswith(iid + ".") or iid.startswith(b + "."):
                return "installed"

        parts = b.split(".")
        if len(parts) < 2:
            return "missing"
        vendor = norm(parts[1])

        for prefix, owners in SHARED_VENDOR_COMPONENTS.items():
            if b == prefix or b.startswith(prefix + ".") or (prefix == "com.adobe" and b.startswith("com.adobe")):
                return "installed" if self._any_id_prefix(owners) else "missing"

        products = [strip_digits(norm(p)) for p in parts[2:]]
        products = [p for p in products if len(p) >= 3 and p not in _GENERIC]
        for p in products:
            if (vendor, p) in self.vendor_products:
                return "installed"
            if p in self.name_tokens:
                return "installed"
        if vendor in SPLIT_VENDORS:
            return "missing"  # a different product of a big vendor does not count
        if vendor in self.ext_publishers:
            return "installed"  # e.g. com.openai.chat used by the openai.chatgpt editor extension
        if not products and vendor in self.vendors:
            return "installed"
        # Some apps use the vendor as the product name (e.g. 'com.spotify.client')
        if vendor in self.name_tokens:
            return "installed"
        if vendor in self.vendors:
            return "vendor"
        return "missing"

    def _any_id_prefix(self, prefixes: list[str]) -> bool:
        return any(iid.startswith(p.lower()) for p in prefixes for iid in self.bundle_ids)

    def evidence_present(self, hints: list[str]) -> bool:
        """True if any hint (bundle-ID prefix ending in '.', bundle ID, app name or command) is installed."""
        for h in hints:
            hl = h.lower()
            if "." in hl and self._any_id_prefix([hl]):
                return True
            if norm(hl) in self.name_tokens or hl in self.commands:
                return True
        return False

    def _apple_app_present(self, b: str) -> bool:
        if b in self.bundle_ids:
            return True
        return any(iid.startswith(b) or b.startswith(iid) for iid in self.bundle_ids if iid.startswith("com.apple."))

    def name_status(self, name: str) -> str:
        """Match a plain folder name ('Steam', 'MathWorks', 'Docker Desktop') against installed software.

        Returns 'installed', 'vendor' or 'missing'.
        """
        n = norm(name)
        if n in KNOWN_FOLDER_OWNERS:
            hints = KNOWN_FOLDER_OWNERS[n]
            if not hints:
                return "installed"
            return "installed" if self.evidence_present(hints) else "missing"
        if len(n) < 3:
            return "installed"  # too short to judge — never flag
        words = [norm(w) for w in re.split(r"[\s_\-.]+", name) if norm(w)]

        # Vendor-split names: "Microsoft Edge" needs Edge, not just any Microsoft app.
        if len(words) >= 2 and words[0] in SPLIT_VENDORS and words[0] in self.vendors:
            rest = "".join(words[1:])
            if self._token_match(rest) or self._token_match(n):
                return "installed"
            return "missing"

        if self._token_match(n) or self._token_match(strip_digits(n)):
            return "installed"
        if n in self.vendors:
            return "installed"
        if words and words[0] in self.vendors and words[0] not in SPLIT_VENDORS and len(words[0]) >= 4:
            return "installed"
        return "missing"

    def _token_match(self, n: str) -> bool:
        if not n:
            return False
        if n in self.name_tokens or n in self.id_tokens or n in self.commands:
            return True
        if len(n) >= 4:
            for t in self.name_tokens | self.id_tokens:
                if len(t) >= 4 and (t.startswith(n) or n.startswith(t)):
                    return True
            for c in self.commands:
                if len(c) >= 4 and n.startswith(norm(c)) and len(norm(c)) >= 4:
                    return True
        return False

    def intellij_data_dirs(self) -> set[str]:
        """dataDirectoryName of every installed JetBrains/IntelliJ-based IDE (incl. Android Studio)."""
        names: set[str] = set()
        for app in self.apps:
            pi = os.path.join(app.path, "Contents", "Resources", "product-info.json")
            if not os.path.isfile(pi):
                continue
            try:
                with open(pi, encoding="utf-8") as fh:
                    data = json.load(fh)
                d = data.get("dataDirectoryName")
                if d:
                    names.add(str(d))
            except Exception:
                continue
        return names


_index: AppIndex | None = None
_index_lock = threading.Lock()


def get_index() -> AppIndex:
    global _index
    with _index_lock:
        if _index is None:
            _index = AppIndex()
        return _index


def reset_index() -> None:
    global _index
    with _index_lock:
        _index = None
