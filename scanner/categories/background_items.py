"""Background items left behind by uninstalled apps.

Deleting an app does not remove what it installed to run in the background:
launch agents/daemons, privileged helper tools, system extensions (antivirus,
VPN, virtual cameras) and audio drivers. Some keep running — using CPU,
memory or scanning your files — for an app that no longer exists.
"""
from __future__ import annotations

import glob
import os
import plistlib
import re

from model import Domain, Entry, SafetyTag
from scanner.appindex import get_index, looks_like_bundle_id
from scanner.runner import HOME, pretty, run_args, shell_quote_path

_LAUNCH_DIRS = [
    ("~/Library/LaunchAgents", "Launch agent (your account)", False),
    ("/Library/LaunchAgents", "Launch agent (all users)", True),
    ("/Library/LaunchDaemons", "Launch daemon (system)", True),
]


def _plist(path: str) -> dict:
    try:
        with open(path, "rb") as fh:
            data = plistlib.load(fh)
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def _launch_items() -> tuple[list[Entry], list[str]]:
    ix = get_index()
    entries, cmds = [], []
    for root, kind, system in _LAUNCH_DIRS:
        for path in sorted(glob.glob(os.path.join(os.path.expanduser(root), "*.plist"))):
            data = _plist(path)
            label = str(data.get("Label") or os.path.basename(path)[:-6])
            args = data.get("ProgramArguments") or []
            program = str(data.get("Program") or (args[0] if args else "") or "")
            assoc = data.get("AssociatedBundleIdentifiers") or []
            if isinstance(assoc, str):
                assoc = [assoc]
            if label.lower().startswith("com.apple."):
                continue

            reason = None
            if program.startswith("/") and not os.path.exists(program):
                reason = f"its program no longer exists ({pretty(program)})"
            elif assoc and all(ix.bundle_status(a) == "missing" for a in assoc):
                reason = "the app it belongs to is not installed"
            elif (not label.startswith("homebrew.") and looks_like_bundle_id(label)
                  and ix.bundle_status(label) == "missing" and "/Applications/" not in program):
                reason = "no installed app matches it"
            if not reason:
                continue
            entries.append(Entry(path=pretty(path), label=label, bytes=os.path.getsize(path),
                                 details=f"{kind} · {reason}"))
            domain = "system" if system and "LaunchDaemons" in root else "gui/$(id -u)"
            sudo = "sudo " if system else ""
            cmds.append(f"{sudo}launchctl bootout {domain} {shell_quote_path(path)} 2>/dev/null; "
                        f"{sudo}rm {shell_quote_path(path)}")
    return entries, cmds


def _helper_tools() -> tuple[list[Entry], list[str]]:
    ix = get_index()
    entries, cmds = [], []
    for path in sorted(glob.glob("/Library/PrivilegedHelperTools/*")):
        name = os.path.basename(path)
        if not looks_like_bundle_id(name) or name.lower().startswith("com.apple."):
            continue
        if ix.bundle_status(name) != "missing":
            continue
        entries.append(Entry(path=path, label=name, bytes=os.path.getsize(path) if os.path.isfile(path) else 0,
                             details="privileged helper tool (runs as root) · its app is not installed"))
        cmds.append(f"sudo rm -rf {shell_quote_path(path)}")
    return entries, cmds


def _system_extensions() -> list[Entry]:
    ix = get_index()
    out, rc = run_args(["systemextensionsctl", "list"], timeout=15)
    if rc != 0:
        return []
    entries = []
    for line in out.splitlines():
        m = re.search(r"\t([A-Z0-9]{10})\t(\S+) \(([^)]*)\)\t(.+?)\t\[(.+)\]", line)
        if not m:
            continue
        team, bundle_id, _version, name, state = m.groups()
        if "uninstall" in state or "terminated" in state:
            continue
        if ix.bundle_status(bundle_id) != "missing":
            continue
        active = "activated enabled" in state
        entries.append(Entry(
            path="", label=f"{name} ({bundle_id})", bytes=0,
            details=(f"system extension · state: {state} · its app is not installed"
                     + (" · STILL RUNNING" if active else "")),
        ))
    return entries


def _audio_drivers() -> tuple[list[Entry], list[str]]:
    ix = get_index()
    entries, cmds = [], []
    for root in ("/Library/Audio/Plug-Ins/HAL", os.path.join(HOME, "Library/Audio/Plug-Ins/HAL")):
        for path in sorted(glob.glob(os.path.join(root, "*.driver"))):
            info = _plist(os.path.join(path, "Contents", "Info.plist"))
            bid = str(info.get("CFBundleIdentifier", "") or "")
            if not bid or bid.lower().startswith("com.apple.") or ix.bundle_status(bid) != "missing":
                continue
            entries.append(Entry(path=path, label=os.path.basename(path), bytes=0,
                                 details=f"audio driver ({bid}) · loaded by macOS audio at all times · "
                                         "no matching app installed (keep it if you use it on its own, e.g. a virtual audio device)"))
            sudo = "" if path.startswith(HOME) else "sudo "
            cmds.append(f"{sudo}rm -rf {shell_quote_path(path)}")
    if cmds:
        cmds.append("sudo killall coreaudiod   # reload audio so removed drivers unload")
    return entries, cmds


def scan() -> list[Domain]:
    domains = []
    launch, launch_cmds = _launch_items()
    helpers, helper_cmds = _helper_tools()
    if launch or helpers:
        entries = launch + helpers
        domains.append(Domain(
            id="background.startup_items",
            name="Startup Items of Removed Apps",
            category="background",
            total_bytes=sum(e.bytes for e in entries),
            safety=SafetyTag.SAFE_TO_DELETE,
            description=("Launch agents, launch daemons and root helper tools whose program or app is gone. "
                         "macOS keeps trying to start them, and they still show up in "
                         "System Settings → General → Login Items & Extensions."),
            entries=entries,
            cleanup_command="\n".join(launch_cmds + helper_cmds),
            cleanup_impact="Only items whose app is no longer installed. Items outside your home folder need your password.",
            summary=f"{len(entries)} item(s)",
            counts_toward_total=False,
        ))

    exts = _system_extensions()
    drivers, driver_cmds = _audio_drivers()
    if exts or drivers:
        entries = exts + drivers
        domains.append(Domain(
            id="background.extensions",
            name="Extensions & Drivers of Removed Apps",
            category="background",
            total_bytes=0,
            safety=SafetyTag.REVIEW,
            description=("System extensions (antivirus, VPN, virtual cameras, network filters) and audio drivers "
                         "whose app is no longer installed. Antivirus extensions keep scanning files and can slow "
                         "the Mac down."),
            entries=entries,
            cleanup_command=("# System extensions: System Settings → General → Login Items & Extensions → "
                             "turn off / delete, then restart.\n" + "\n".join(driver_cmds)).strip(),
            cleanup_impact="System extensions are fully removed at the next restart after you disable them.",
            summary=f"{len(entries)} item(s)",
            counts_toward_total=False,
        ))
    return domains
