"""Leftover temporary files — downloads and scratch files that were never cleaned up.

* Large files stuck in app containers' tmp folders (e.g. iOS restore images
  left by the device-update service: 5–10 GB each).
* iPhone / iPad software updates downloaded by Finder or iTunes.
* "Install macOS …" apps left in /Applications after upgrading.
* Large, old items in your user temporary folder ($TMPDIR).
"""
from __future__ import annotations

import glob
import os
import time

from model import Domain, Entry, SafetyTag
from scanner.runner import du_many, fmt_age, pretty, run_args, shell_quote_path

_DAY = 86400


def _big_files(root: str, min_bytes: int, min_age_days: float, max_depth: int = 5) -> list[tuple[str, int, float]]:
    out = []
    cutoff = time.time() - min_age_days * _DAY
    base_depth = root.rstrip("/").count("/")
    for dirpath, dirnames, filenames in os.walk(root):
        if dirpath.count("/") - base_depth >= max_depth:
            dirnames[:] = []
        for f in filenames:
            p = os.path.join(dirpath, f)
            try:
                st = os.lstat(p)
            except OSError:
                continue
            if st.st_size >= min_bytes and st.st_mtime < cutoff:
                out.append((p, st.st_size, st.st_mtime))
    return out


def _user_tmpdir() -> str:
    out, rc = run_args(["getconf", "DARWIN_USER_TEMP_DIR"], timeout=5)
    if rc == 0 and out.strip():
        return out.strip()
    return os.environ.get("TMPDIR", "")


def scan() -> list[Domain]:
    entries: list[Entry] = []
    paths: list[str] = []

    def add(path: str, size: int, mtime: float, what: str) -> None:
        entries.append(Entry(path=pretty(path), label=os.path.basename(path), bytes=size,
                             details=f"{what} · {fmt_age(mtime)}"))
        paths.append(path)

    # 1. Large files stuck in app containers' tmp folders
    for tmp in glob.glob(os.path.expanduser("~/Library/Containers/*/Data/tmp")):
        app = tmp.split("/Containers/")[1].split("/")[0]
        for p, size, mtime in _big_files(tmp, 50 * 1024**2, 1):
            what = "iOS/iPadOS restore image left by a device update" if p.endswith((".aea", ".ipsw")) else \
                   f"temporary file of {app}"
            add(p, size, mtime, what)

    # 2. iPhone / iPad software updates
    for p in glob.glob(os.path.expanduser("~/Library/iTunes/*Software Updates/*.ipsw")):
        st = os.stat(p)
        add(p, st.st_size, st.st_mtime, "device software update downloaded by Finder/iTunes")

    # 3. macOS installers
    installers = glob.glob("/Applications/Install macOS*.app") + glob.glob("/Applications/Install OS X*.app")
    sizes = du_many(installers)
    for p in installers:
        add(p, sizes.get(p, 0), os.lstat(p).st_mtime, "macOS installer — no longer needed after upgrading")

    # 4. Old, large items in the per-user temporary folder
    tmpdir = _user_tmpdir()
    if tmpdir and os.path.isdir(tmpdir):
        cutoff = time.time() - 3 * _DAY
        children = []
        try:
            children = [os.path.join(tmpdir, n) for n in os.listdir(tmpdir)]
        except OSError:
            pass
        old = [c for c in children if os.path.lexists(c) and os.lstat(c).st_mtime < cutoff]
        tsizes = du_many(old)
        for c in old:
            if tsizes.get(c, 0) >= 100 * 1024**2:
                add(c, tsizes[c], os.lstat(c).st_mtime, "temporary file older than 3 days")

    if not entries:
        return []
    entries.sort(key=lambda e: e.bytes, reverse=True)
    needs_sudo = any(p.startswith("/Applications/") for p in paths)
    return [Domain(
        id="temp.leftovers",
        name="Leftover Temporary Files & Installers",
        category="temp",
        total_bytes=sum(e.bytes for e in entries),
        safety=SafetyTag.SAFE_TO_DELETE,
        description=("Temporary downloads that were never cleaned up: device restore images stuck in app "
                     "temp folders, old iPhone/iPad updates, macOS installers and stale temp files."),
        entries=entries,
        cleanup_command="\n".join(f"rm -rf {shell_quote_path(p)}" for p in paths),
        cleanup_impact=("These are re-downloaded automatically if ever needed again (e.g. the next device update)."
                        + (" Removing apps from /Applications may ask for your password." if needs_sudo else "")),
    )]
