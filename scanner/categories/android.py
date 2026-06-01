"""Android scanner — SDK, AVD images, Android Studio app support."""
from __future__ import annotations

from model import Domain, Entry, SafetyTag
from scanner.runner import du, du_children, path_exists, run_sync


def scan() -> list[Domain]:
    domains: list[Domain] = []

    sdk_root = "~/Library/Android/sdk"

    # ── Android SDK ────────────────────────────────────────────────
    sdk_size = du(sdk_root)
    if sdk_size:
        children = du_children(sdk_root)
        entries = [
            Entry(path=p, label=p.split("/")[-1], bytes=b)
            for p, b in sorted(children, key=lambda x: x[1], reverse=True)
        ]
        domains.append(Domain(
            id="android.sdk",
            name="Android SDK",
            category="android",
            total_bytes=sdk_size,
            safety=SafetyTag.SAFE_TO_DELETE,
            description=(
                "Android SDK components: system-images, build-tools, platforms, NDK. "
                "Remove unused API levels and NDK versions via SDK Manager."
            ),
            entries=entries,
            cleanup_command=f'du -sh "$HOME/Library/Android/sdk"/*',
            cleanup_impact="Android SDK components must be reinstalled via Android Studio\u2019s SDK Manager before you can build or run Android apps.",
        ))

    # ── AVD images ────────────────────────────────────────────────
    avd_root = "~/.android/avd"
    avd_size = du(avd_root)
    if avd_size:
        children = du_children(avd_root)
        entries = []
        for p, b in sorted(children, key=lambda x: x[1], reverse=True):
            name = p.split("/")[-1]
            if name.endswith(".avd"):
                name = name[:-4]
            entries.append(Entry(path=p, label=name, bytes=b))
        domains.append(Domain(
            id="android.avd",
            name="Android Virtual Devices (AVD)",
            category="android",
            total_bytes=avd_size,
            safety=SafetyTag.SAFE_TO_DELETE,
            description=(
                "Android emulator images. qcow2 overlay files grow unboundedly. "
                "Delete snapshots to reclaim space without losing the AVD."
            ),
            entries=entries,
            cleanup_command='rm -rf ~/.android/avd/*/snapshots',
            cleanup_impact="Deleting snapshots loses quick-boot state only. Deleting qcow2 resets emulator to factory. Full delete removes the AVD entirely.",
        ))

    # ── Android Studio app support ────────────────────────────────
    as_root = "~/Library/Application Support/Google"
    as_size = du(as_root)
    if as_size:
        children = du_children(as_root)
        entries = [
            Entry(path=p, label=p.split("/")[-1], bytes=b)
            for p, b in sorted(children, key=lambda x: x[1], reverse=True)
        ]
        domains.append(Domain(
            id="android.studio",
            name="Android Studio Versions",
            category="android",
            total_bytes=as_size,
            safety=SafetyTag.SAFE_TO_DELETE,
            description="Old Android Studio versions accumulate here on upgrade. Delete versions you no longer use.",
            entries=entries,
            cleanup_command='ls "$HOME/Library/Application Support/Google/"',
            cleanup_impact="Old Android Studio version state is removed. Safe to delete versions you have already upgraded past.",
        ))

    return domains
