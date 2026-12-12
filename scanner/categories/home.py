"""Home-folder scanners.

* Hidden tool folders (~/.something) — with a check that the owning tool or
  app is still installed; folders whose owner is gone are reported as
  uninstalled-app leftovers.
* Stray files — things that ended up in ~ by accident: Redis dumps, Vim swap
  files, Java heap dumps, shell-config backups, Windows recycle bins…
* Old installers and disk images lying around in Downloads / Desktop.
"""
from __future__ import annotations

import fnmatch
import os
import time

from model import Domain, Entry, SafetyTag
from scanner import claims
from scanner.appindex import get_index
from scanner.runner import (
    HOME, du_many, fmt_age, last_activity, list_children, pretty, shell_quote_path,
)

# ~/.folder -> (what it is, evidence that its owner is installed). None = owner cannot be checked.
_DOT_OWNERS: dict[str, tuple[str, list[str] | None]] = {
    ".cursor": ("Cursor editor extensions & settings", ["com.todesktop.230313mzl4w4u92", "cursor"]),
    ".cursor-tutor": ("Cursor tutorial project", ["com.todesktop.230313mzl4w4u92", "cursor"]),
    ".vscode": ("VS Code extensions", ["com.microsoft.vscode", "code"]),
    ".vscode-insiders": ("VS Code Insiders extensions", ["com.microsoft.vscodeinsiders", "code-insiders"]),
    ".vscode-oss": ("VSCodium extensions", ["com.vscodium", "codium"]),
    ".windsurf": ("Windsurf editor data", ["com.exafunction.windsurf", "windsurf"]),
    ".antigravity": ("Antigravity editor data", ["com.google.antigravity", "antigravity"]),
    ".matlab": ("MATLAB settings & add-ons", ["com.mathworks.", "matlab"]),
    ".codon": ("Codon Python compiler", ["codon"]),
    ".android": ("Android emulators & adb keys", ["com.google.android.studio", "adb", "emulator"]),
    ".gradle": ("Gradle caches & wrappers", ["gradle", "com.google.android.studio", "com.jetbrains.", "flutter"]),
    ".m2": ("Maven repository", ["mvn", "com.jetbrains.", "com.google.android.studio"]),
    ".cargo": ("Rust packages & tools", ["cargo", "rustup"]),
    ".rustup": ("Rust toolchains", ["rustup", "cargo"]),
    ".npm": ("npm cache", ["npm", "node"]),
    ".pub-cache": ("Dart/Flutter packages", ["flutter", "dart"]),
    ".dartServer": ("Dart analysis server cache", ["flutter", "dart"]),
    ".dart-tool": ("Dart tooling cache", ["flutter", "dart"]),
    ".flutter-devtools": ("Flutter DevTools", ["flutter", "dart"]),
    ".docker": ("Docker CLI config & plugins", ["com.docker.docker", "docker", "orbstack", "colima"]),
    ".kube": ("Kubernetes config", ["kubectl", "com.docker.docker"]),
    ".minikube": ("minikube VMs & images", ["minikube"]),
    ".lmstudio": ("LM Studio models & data", ["ai.elementlabs.lmstudio", "lmstudio", "lms"]),
    ".ollama": ("Ollama models", ["ollama", "com.electron.ollama"]),
    ".gemini": ("Gemini CLI data", ["gemini"]),
    ".codex": ("OpenAI Codex CLI data", ["codex", "openai"]),
    ".copilot": ("GitHub Copilot CLI data", ["copilot", "gh", "com.microsoft.vscode"]),
    ".continue": ("Continue AI extension data", ["continue"]),
    ".expo": ("Expo CLI data", ["expo", "node"]),
    ".cocoapods": ("CocoaPods specs repo", ["pod"]),
    ".gem": ("Ruby gems", ["gem", "ruby"]),
    ".swiftpm": ("Swift Package Manager data", ["swift"]),
    ".nuget": (".NET NuGet packages", ["dotnet", "nuget", "mono"]),
    ".dotnet": (".NET SDK tools & telemetry", ["dotnet"]),
    ".templateengine": (".NET template cache", ["dotnet"]),
    ".aspnet": ("ASP.NET dev certificates", ["dotnet"]),
    ".mono": ("Mono .NET runtime settings", ["mono", "com.unity3d."]),
    ".plastic4": ("Unity Plastic SCM logs", ["com.unity3d.", "plastic", "cm"]),
    ".arduinoIDE": ("Arduino IDE settings", ["cc.arduino.", "arduino ide", "arduino-cli"]),
    ".arduino15": ("Arduino boards & libraries", ["cc.arduino.", "arduino ide", "arduino-cli"]),
    ".nrfconnect-apps": ("nRF Connect apps", ["com.nordicsemi.", "nrfconnect", "nrf connect for desktop"]),
    ".dbvis": ("DbVisualizer settings", ["com.dbvis.", "dbvisualizer"]),
    ".pgadmin": ("pgAdmin data", ["org.pgadmin.", "pgadmin4", "pgadmin 4"]),
    ".BurpSuite": ("Burp Suite data", ["com.portswigger.", "burpsuite", "burp suite"]),
    ".anydesk": ("AnyDesk settings", ["com.philandro.anydesk", "anydesk"]),
    ".Protege": ("Protégé ontology editor", ["protege"]),
    ".sooperlooper": ("SooperLooper settings", ["sooperlooper"]),
    ".ipatool": ("ipatool data", ["ipatool"]),
    ".frida": ("Frida tools data", ["frida"]),
    ".streamlit": ("Streamlit settings", ["streamlit", "python3"]),
    ".vibe-kanban": ("Vibe Kanban data", ["vibe-kanban", "npx"]),
    ".idlerc": ("Python IDLE settings", ["idle3", "python3"]),
    ".bun": ("Bun runtime & cache", ["bun"]),
    ".deno": ("Deno runtime & cache", ["deno"]),
    ".dropbox": ("Dropbox data", ["com.getdropbox.dropbox", "dropbox"]),
    ".zoomus": ("Zoom data", ["us.zoom.xos", "zoom.us"]),
    ".kivy": ("Kivy framework settings", None),
    ".wdm": ("webdriver-manager browser drivers", None),
    ".matplotlib": ("Matplotlib font cache", None),
    ".jupyter": ("Jupyter settings", None),
    ".ipython": ("IPython history", None),
    ".thumbnails": ("Thumbnail cache (Linux-style apps)", None),
    ".oh-my-zsh": ("Oh My Zsh", None),
    ".local": ("Tools installed with pipx / uv tool / others", None),
    ".config": ("Settings of command-line tools", None),
}

# Never report these
_DOT_SKIP = {".Trash", ".ssh", ".gnupg", ".cache", ".git", ".zsh_sessions", ".DS_Store", ".CFUserTextEncoding",
             ".claude", ".config", ".local", ".oh-my-zsh"}

_STANDARD_HOME = {"Applications", "Desktop", "Documents", "Downloads", "Library", "Movies", "Music",
                  "Pictures", "Public", "Sites"}
# Folders created by sync clients — they recreate them, so never report them as clutter
_SYNC_FOLDER_PREFIXES = ("Creative Cloud Files", "Dropbox", "Google Drive", "OneDrive", "iCloud Drive",
                         "Box", "pCloud Drive", "Nextcloud", "Sync", "MEGA", "Proton Drive")

# (glob pattern, what it is) for stray files directly in ~
_STRAY_PATTERNS = [
    ("dump.rdb", "Redis database dump — written to whatever folder redis-server was started from"),
    ("*.rdb", "Redis database dump"),
    ("appendonly.aof", "Redis append-only file"),
    ("*.hprof", "Java/Android heap dump"),
    ("core", "process core dump"),
    ("core.*", "process core dump"),
    ("nohup.out", "output of a command started with nohup"),
    ("*.swp", "Vim swap file (left by a crashed or killed Vim)"),
    ("*.swo", "Vim swap file"),
    (".*.swp", "Vim swap file"),
    (".*.swo", "Vim swap file"),
    (".viminfo.tmp", "Vim temporary file"),
    (".viminf?.tmp", "Vim temporary file"),
    (".*rc.save", "shell config backup"),
    (".*rc.backup", "shell config backup"),
    (".*rc.bak", "shell config backup"),
    (".*rc.orig", "shell config backup"),
    (".*rc.pre-oh-my-zsh", "shell config backup made by Oh My Zsh"),
    (".zshrc.omz-uninstalled-*", "shell config backup made by Oh My Zsh uninstall"),
    (".*profile.save", "shell config backup"),
    (".*profile.pysave", "shell config backup made by a Python installer"),
    ("*.log", "log file"),
    ("npm-debug.log*", "npm crash log"),
    ("yarn-error.log", "Yarn crash log"),
    ("hs_err_pid*.log", "Java crash log"),
    ("java_pid*.hprof", "Java heap dump"),
]
_WINDOWS_ARTIFACTS = {"$RECYCLE.BIN", "System Volume Information", "Thumbs.db", "desktop.ini", "$Recycle.Bin"}

_INSTALLER_EXT = (".dmg", ".pkg", ".mpkg", ".iso", ".ipsw", ".xip", ".apk", ".msi", ".exe")


def _scan_dot_folders() -> list[Domain]:
    ix = get_index()
    dots = [p for p in list_children("~", include_hidden=True)
            if os.path.basename(p).startswith(".") and os.path.isdir(p) and not os.path.islink(p)
            and os.path.basename(p) not in _DOT_SKIP and not claims.is_claimed(p)]
    sizes = du_many(dots)
    orphan_entries, other_entries, orphan_paths = [], [], []
    for p in dots:
        name = os.path.basename(p)
        size = claims.unclaimed_size(p, sizes.get(p, 0))
        if not size:
            continue
        key = name if name in _DOT_OWNERS else next(
            (k for k in _DOT_OWNERS if name.startswith(k + "-")), None)
        what, hints = _DOT_OWNERS.get(key, ("", None)) if key else ("", None)
        ts = last_activity(p)
        if hints is not None and not ix.evidence_present(hints):
            if size >= 100 * 1024:
                orphan_entries.append(Entry(path=pretty(p), label=name, bytes=size,
                                            details=f"{what} · owner not installed · last modified {fmt_age(ts)}"))
                orphan_paths.append(p)
        elif size >= 50 * 1024 * 1024:
            notes = [what] if what else ["unknown owner"]
            notes.append(f"last modified {fmt_age(ts)}")
            other_entries.append(Entry(path=pretty(p), label=name, bytes=size, details=" · ".join(notes)))

    domains = []
    if orphan_entries:
        orphan_entries.sort(key=lambda e: e.bytes, reverse=True)
        domains.append(Domain(
            id="orphans.home_tools",
            name="Leftover Tool Folders in Home (~/.*)",
            category="orphans",
            total_bytes=sum(e.bytes for e in orphan_entries),
            safety=SafetyTag.SAFE_TO_DELETE,
            description=("Hidden folders in your home folder created by apps or developer tools that are no "
                         "longer installed. Finder hides them, so they are usually forgotten."),
            entries=orphan_entries,
            cleanup_command="\n".join(f"rm -rf {shell_quote_path(p)}" for p in orphan_paths),
            cleanup_impact="Removes settings/data of tools that are gone. Reinstalling the tool starts from scratch.",
            summary="not installed",
        ))
    if other_entries:
        other_entries.sort(key=lambda e: e.bytes, reverse=True)
        domains.append(Domain(
            id="home.dot_folders",
            name="Hidden Folders in Home (~/.*)",
            category="home",
            total_bytes=sum(e.bytes for e in other_entries),
            safety=SafetyTag.USER_DATA,
            description=("Large hidden folders not covered by another category. Their owners are installed (or "
                         "cannot be determined) — check the last-modified date before deleting anything."),
            entries=other_entries,
            cleanup_command=None,
        ))
    return domains


def _scan_stray_files() -> list[Domain]:
    entries: list[Entry] = []
    paths: list[str] = []
    seen: set[str] = set()

    def add(path: str, what: str, size: int | None = None) -> None:
        if path in seen or claims.is_claimed(path):
            return
        seen.add(path)
        try:
            st = os.lstat(path)
        except OSError:
            return
        if size is None:
            size = du_many([path]).get(path, 0) if os.path.isdir(path) else st.st_size
        entries.append(Entry(path=pretty(path), label=os.path.basename(path) or path, bytes=size,
                             details=f"{what} · modified {fmt_age(st.st_mtime)}"))
        paths.append(path)

    for path in list_children("~", include_hidden=True):
        name = os.path.basename(path)
        if os.path.isfile(path) and not os.path.islink(path):
            for pattern, what in _STRAY_PATTERNS:
                if fnmatch.fnmatch(name, pattern):
                    add(path, what)
                    break
        elif os.path.isdir(path) and not os.path.islink(path):
            if name.startswith("$") or name in _WINDOWS_ARTIFACTS:
                add(path, "Windows recycle-bin / system folder — usually copied over from a USB drive")
            elif name not in _STANDARD_HOME and not name.startswith(".") and not name.startswith(_SYNC_FOLDER_PREFIXES):
                try:
                    if not any(n for n in os.listdir(path) if n != ".DS_Store"):
                        add(path, "empty folder", 0)
                except OSError:
                    pass
            if name == "node_modules" and not os.path.exists(os.path.join(HOME, "package.json")):
                add(path, "npm packages installed in the home folder by mistake (no package.json next to it)")

    # Windows artifacts and heap dumps a few levels down (not inside Library)
    for top in ("~/Desktop", "~/Documents", "~/Downloads"):
        root = os.path.expanduser(top)
        base_depth = root.rstrip("/").count("/")
        for dirpath, dirnames, filenames in os.walk(root):
            depth = dirpath.count("/") - base_depth
            dirnames[:] = [d for d in dirnames if not d.startswith(".") and d != "node_modules"
                           and not d.endswith((".app", ".photoslibrary", ".xcarchive"))]
            for d in list(dirnames):
                if d in _WINDOWS_ARTIFACTS:
                    add(os.path.join(dirpath, d), "Windows system folder copied from a USB drive / Windows PC")
                    dirnames.remove(d)
            for f in filenames:
                if f.endswith(".hprof") or f in ("Thumbs.db", "desktop.ini"):
                    add(os.path.join(dirpath, f), "Java heap dump" if f.endswith(".hprof") else "Windows metadata file")
            if depth >= 3:
                dirnames[:] = []

    if not entries:
        return []
    entries.sort(key=lambda e: e.bytes, reverse=True)
    return [Domain(
        id="home.stray_files",
        name="Stray Files in Your Home Folder",
        category="home",
        total_bytes=sum(e.bytes for e in entries),
        safety=SafetyTag.SAFE_TO_DELETE,
        description=("Files and folders that ended up in your home folder by accident: database dumps, "
                     "editor swap files, heap dumps, config backups, Windows leftovers, empty folders."),
        entries=entries,
        cleanup_command="\n".join(f"rm -rf {shell_quote_path(p)}" for p in paths),
        cleanup_impact=("Check each item first — config backups may hold settings you want, and Vim swap files "
                        "can recover unsaved text if Vim crashed."),
        summary=f"{len(entries)} item(s)",
    )]


def _scan_old_installers() -> list[Domain]:
    cutoff = time.time() - 14 * 86400
    entries, paths = [], []
    for top in ("~/Downloads", "~/Desktop"):
        root = os.path.expanduser(top)
        base_depth = root.rstrip("/").count("/")
        for dirpath, dirnames, filenames in os.walk(root):
            if dirpath.count("/") - base_depth >= 2:
                dirnames[:] = []
            dirnames[:] = [d for d in dirnames if not d.startswith(".") and not d.endswith(".app")]
            for f in filenames:
                if not f.lower().endswith(_INSTALLER_EXT):
                    continue
                p = os.path.join(dirpath, f)
                try:
                    st = os.stat(p)
                except OSError:
                    continue
                if st.st_size < 20 * 1024 * 1024 or st.st_mtime > cutoff:
                    continue
                entries.append(Entry(path=pretty(p), label=f, bytes=st.st_size,
                                     details=f"downloaded {fmt_age(st.st_mtime)}"))
                paths.append(p)
    if not entries:
        return []
    entries.sort(key=lambda e: e.bytes, reverse=True)
    return [Domain(
        id="home.old_installers",
        name="Old Installers & Disk Images",
        category="home",
        total_bytes=sum(e.bytes for e in entries),
        safety=SafetyTag.SAFE_TO_DELETE,
        description="Installer files (.dmg, .pkg, .iso, .ipsw…) older than two weeks in Downloads and Desktop.",
        entries=entries,
        cleanup_command="\n".join(f"rm {shell_quote_path(p)}" for p in paths),
        cleanup_impact="Once an app is installed its installer is no longer needed; it can be downloaded again.",
    )]


def scan_orphan_tools() -> list[Domain]:
    return _scan_dot_folders()


def scan_clutter() -> list[Domain]:
    return _scan_stray_files() + _scan_old_installers()
