"""iOS Simulator scanner — CoreSimulator runtimes and devices."""
from __future__ import annotations

from model import Domain, Entry, SafetyTag
from scanner.runner import du, du_children, run_sync


def scan() -> list[Domain]:
    domains: list[Domain] = []

    # ── Simulator runtimes ─────────────────────────────────────────
    stdout, _, rc = run_sync("xcrun simctl runtime list 2>/dev/null", timeout=20)
    runtime_entries: list[Entry] = []
    if rc == 0 and stdout.strip():
        for line in stdout.strip().splitlines():
            line = line.strip()
            if not line or line.startswith("=="):
                continue
            # Example line: "iOS 17.5 (17.5 - 21F79) - 6.8 GB - /path/..."
            # We don't parse size from here; we'll use du on the paths
            parts = line.split(" - ")
            label = parts[0].strip() if parts else line
            # Try to find a path in the line
            for part in parts:
                p = part.strip()
                if p.startswith("/"):
                    size = du(p)
                    if size:
                        runtime_entries.append(Entry(path=p, label=label, bytes=size))
                    break

    # Fall back to du on the CoreSimulator directory tree if simctl gives no paths
    cs_base = "~/Library/Developer/CoreSimulator"
    runtimes_path = f"{cs_base}/Volumes"
    runtime_total = sum(e.bytes for e in runtime_entries)

    if not runtime_entries:
        # Older Xcode layout: runtimes live under CoreSimulator/Profiles/Runtimes
        alt = f"{cs_base}/Profiles/Runtimes"
        children = du_children(alt)
        for p, b in sorted(children, key=lambda x: x[1], reverse=True):
            runtime_entries.append(Entry(path=p, label=p.split("/")[-1], bytes=b))
        runtime_total = sum(e.bytes for e in runtime_entries)

    if runtime_total == 0:
        runtime_total = du(runtimes_path) or du(f"{cs_base}/Profiles")

    if runtime_total:
        domains.append(Domain(
            id="simulator.runtimes",
            name="iOS Simulator Runtimes",
            category="simulator",
            total_bytes=runtime_total,
            safety=SafetyTag.REGENERABLE,
            description="Simulator disk images per iOS/watchOS/tvOS version. Re-downloadable via Xcode.",
            entries=runtime_entries,
            cleanup_command='xcrun simctl delete unavailable && xcrun simctl runtime delete "iOS 16.4"  # edit version as needed',
            cleanup_impact="iOS Simulator runtimes will be re-downloaded from Apple (~2\u20136 GB per runtime) when you next launch a simulator for that version.",
        ))

    # ── Simulator devices ─────────────────────────────────────────
    devices_path = f"{cs_base}/Devices"
    devices_size = du(devices_path)
    device_entries: list[Entry] = []

    if devices_size:
        children = du_children(devices_path)
        for p, b in sorted(children, key=lambda x: x[1], reverse=True)[:15]:
            # Try to map UUID to device name from simctl output
            uuid = p.split("/")[-1]
            device_entries.append(Entry(path=p, label=uuid, bytes=b))

        # Enrich labels with device names from simctl list
        stdout2, _, _ = run_sync("xcrun simctl list devices --json 2>/dev/null", timeout=20)
        if stdout2:
            try:
                import json
                data = json.loads(stdout2)
                uuid_map: dict[str, str] = {}
                unavailable: set[str] = set()
                for runtime, runtime_devs in data.get("devices", {}).items():
                    rt = runtime.split(".")[-1].replace("-", " ", 1).replace("-", ".")
                    for dev in runtime_devs:
                        uuid_map[dev["udid"]] = f"{dev['name']} ({rt})"
                        if not dev.get("isAvailable", True):
                            unavailable.add(dev["udid"])
                for e in device_entries:
                    udid = e.label
                    if udid in uuid_map:
                        e.label = uuid_map[udid]
                    if udid in unavailable:
                        e.details = "unavailable — its iOS runtime was removed; can never boot"
            except Exception:
                pass

        domains.append(Domain(
            id="simulator.devices",
            name="iOS Simulator Devices",
            category="simulator",
            total_bytes=devices_size,
            safety=SafetyTag.REGENERABLE,
            description="Per-simulator user data and caches. Devices are recreated on demand by Xcode.",
            entries=device_entries,
            cleanup_command="xcrun simctl delete unavailable   # broken simulators only\n# xcrun simctl delete all   # every simulator",
            cleanup_impact="All simulator devices are reset to factory state. App data stored inside simulators is permanently lost.",
        ))

    return domains
