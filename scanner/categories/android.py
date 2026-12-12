"""Android scanner — SDK components, system images, emulators, Android Studio versions."""
from __future__ import annotations

import glob
import os

from model import Domain, Entry, SafetyTag
from scanner.appindex import get_index
from scanner.runner import (
    du_children, du_many, expand, fmt_age, last_activity, list_children, pretty, shell_quote_path,
)


def _sdk_root() -> str:
    for var in ("ANDROID_HOME", "ANDROID_SDK_ROOT"):
        if os.environ.get(var) and os.path.isdir(expand(os.environ[var])):
            return expand(os.environ[var])
    return expand("~/Library/Android/sdk")


def _avd_root() -> str:
    if os.environ.get("ANDROID_AVD_HOME"):
        return expand(os.environ["ANDROID_AVD_HOME"])
    return expand("~/.android/avd")


def _read_ini(path: str) -> dict[str, str]:
    out: dict[str, str] = {}
    try:
        with open(path, encoding="utf-8", errors="replace") as fh:
            for line in fh:
                if "=" in line:
                    k, v = line.split("=", 1)
                    out[k.strip()] = v.strip()
    except OSError:
        pass
    return out


def _abi_runs_here(abi: str, host_arch: str) -> bool:
    abi = abi.lower()
    if host_arch == "arm64":
        return abi.startswith("arm64") or abi.startswith("aarch64")
    return abi in ("x86", "x86_64")


def _avds() -> list[dict]:
    avds = []
    for ini in glob.glob(os.path.join(_avd_root(), "*.avd", "config.ini")):
        cfg = _read_ini(ini)
        sysdir = cfg.get("image.sysdir.1", "").rstrip("/")
        avds.append({
            "name": os.path.basename(os.path.dirname(ini))[:-4],
            "dir": os.path.dirname(ini),
            "sysdir": sysdir,  # relative to SDK root, e.g. system-images/android-29/google_apis/x86_64
            "abi": cfg.get("abi.type", sysdir.split("/")[-1] if sysdir else ""),
        })
    return avds


def scan() -> list[Domain]:
    domains: list[Domain] = []
    sdk = _sdk_root()
    host_arch = get_index().host_arch
    avds = _avds()

    # ── System images (one entry per image) ─────────────────────────
    images = [p for p in glob.glob(os.path.join(sdk, "system-images", "*", "*", "*")) if os.path.isdir(p)]
    img_sizes = du_many(images)
    img_entries: list[Entry] = []
    unused_cmds: list[str] = []
    for p in sorted(images, key=lambda x: img_sizes.get(x, 0), reverse=True):
        rel = os.path.relpath(p, sdk)                      # system-images/android-29/google_apis/x86_64
        _, api, tag, abi = rel.split(os.sep)
        users = [a["name"] for a in avds if a["sysdir"] == rel]
        notes = []
        if users:
            notes.append("used by " + ", ".join(users))
        else:
            notes.append("not used by any emulator")
        if not _abi_runs_here(abi, host_arch):
            notes.append(f"{abi} cannot run on this {host_arch} Mac")
        if not users or not _abi_runs_here(abi, host_arch):
            unused_cmds.append(f'sdkmanager --uninstall "system-images;{api};{tag};{abi}"')
        img_entries.append(Entry(path=pretty(p), label=f"{api} · {tag} · {abi}",
                                 bytes=img_sizes.get(p, 0), details=" · ".join(notes)))
    if img_entries:
        domains.append(Domain(
            id="android.system_images",
            name="Android Emulator System Images",
            category="android",
            total_bytes=sum(e.bytes for e in img_entries),
            safety=SafetyTag.REGENERABLE,
            description=(f"{len(img_entries)} system image(s). Images no emulator uses, or built for a CPU "
                         "this Mac cannot emulate, are pure waste."),
            entries=img_entries,
            cleanup_command="\n".join(unused_cmds) if unused_cmds else None,
            cleanup_impact="Removed images can be re-downloaded from Android Studio → SDK Manager.",
            summary=f"{len(unused_cmds)} unused" if unused_cmds else None,
        ))

    # ── Rest of the SDK, with versioned components broken out ───────
    entries: list[Entry] = []
    for child, size in du_children(sdk):
        name = os.path.basename(child)
        if name == "system-images" or not size:
            continue
        if name in ("ndk", "build-tools", "platforms", "sources", "cmake") and os.path.isdir(child):
            versions = du_children(child)
            for vpath, vsize in sorted(versions, key=lambda x: x[1], reverse=True):
                if vsize:
                    entries.append(Entry(path=pretty(vpath), label=f"{name}/{os.path.basename(vpath)}",
                                         bytes=vsize, details=f"installed {fmt_age(last_activity(vpath))}"))
        else:
            entries.append(Entry(path=pretty(child), label=name, bytes=size))
    if entries:
        entries.sort(key=lambda e: e.bytes, reverse=True)
        domains.append(Domain(
            id="android.sdk",
            name="Android SDK",
            category="android",
            total_bytes=sum(e.bytes for e in entries),
            safety=SafetyTag.REGENERABLE,
            description=("SDK platforms, build-tools, NDK and emulator. Old NDK / build-tools versions that "
                         "no project uses can be removed in SDK Manager."),
            entries=entries,
            cleanup_command='sdkmanager --list_installed   # then: sdkmanager --uninstall "<package>"',
            cleanup_impact="Removed components are re-downloaded by Android Studio/Gradle when a project needs them.",
        ))

    # ── Emulators (AVDs) ────────────────────────────────────────────
    if avds:
        sizes = du_many([a["dir"] for a in avds])
        avd_entries = []
        broken = []
        for a in avds:
            notes = [a["sysdir"].replace("system-images/", "") or "unknown image"]
            image_missing = a["sysdir"] and not os.path.isdir(os.path.join(sdk, a["sysdir"]))
            cannot_run = a["abi"] and not _abi_runs_here(a["abi"], host_arch)
            if cannot_run:
                notes.append(f"cannot start: {a['abi']} image on {host_arch} Mac")
            if image_missing:
                notes.append("system image missing")
            if cannot_run or image_missing:
                broken.append(a["name"])
            notes.append(f"last used {fmt_age(last_activity(a['dir']))}")
            avd_entries.append(Entry(path=pretty(a["dir"]), label=a["name"], bytes=sizes.get(a["dir"], 0),
                                     details=" · ".join(notes)))
        avd_entries.sort(key=lambda e: e.bytes, reverse=True)
        domains.append(Domain(
            id="android.avd",
            name="Android Virtual Devices (AVD)",
            category="android",
            total_bytes=sum(e.bytes for e in avd_entries),
            safety=SafetyTag.SAFE_TO_DELETE,
            description="Android emulators. Each keeps its own disk images, snapshots and app data.",
            entries=avd_entries,
            cleanup_command=("\n".join(f"avdmanager delete avd -n {n}" for n in broken) if broken
                             else "rm -rf ~/.android/avd/*.avd/snapshots   # quick-boot snapshots only"),
            cleanup_impact=("Broken emulators can never start on this Mac — deleting them loses nothing."
                            if broken else
                            "Deleting snapshots only loses quick-boot state. Deleting an AVD removes the emulator and its data."),
            summary=f"{len(broken)} broken" if broken else None,
        ))

    # ── Android Studio / IntelliJ version folders ───────────────────
    current = get_index().intellij_data_dirs()
    studio_dirs = []
    for base in ("~/Library/Application Support/Google", "~/Library/Caches/Google", "~/Library/Logs/Google"):
        studio_dirs += [p for p in list_children(base) if os.path.basename(p).startswith("AndroidStudio")]
    if studio_dirs:
        sizes = du_many(studio_dirs)
        st_entries = []
        old = []
        for p in studio_dirs:
            ver = os.path.basename(p)
            is_current = ver in current
            if not is_current:
                old.append(p)
            where = os.path.basename(os.path.dirname(os.path.dirname(p)))  # Application Support / Caches / Logs
            st_entries.append(Entry(
                path=pretty(p), label=f"{ver} ({where})", bytes=sizes.get(p, 0),
                details=("installed version" if is_current else "version no longer installed") +
                        f" · last used {fmt_age(last_activity(p))}"))
        st_entries.sort(key=lambda e: e.bytes, reverse=True)
        old_bytes = sum(sizes.get(p, 0) for p in old)
        domains.append(Domain(
            id="android.studio",
            name="Android Studio Settings & Caches",
            category="android",
            total_bytes=sum(e.bytes for e in st_entries),
            safety=SafetyTag.SAFE_TO_DELETE if old_bytes else SafetyTag.REGENERABLE,
            description=("Per-version Android Studio settings, indexes and logs. Folders of versions you have "
                         "upgraded past are never cleaned up automatically."),
            entries=st_entries,
            cleanup_command="\n".join(f"rm -rf {shell_quote_path(p)}" for p in old) if old else None,
            cleanup_impact=("Old-version folders are safe to delete. The current version's caches contain "
                            "Local History (your recent edit history) — keep them."),
            summary=f"{len(old)} old version(s)" if old else None,
        ))

    return domains
