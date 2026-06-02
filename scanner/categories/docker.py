"""Docker scanner — Docker Desktop data split into user-facing buckets."""
from __future__ import annotations

import re
import shlex
from pathlib import Path

from model import Domain, Entry, SafetyTag
from scanner.runner import du, run_sync
from scanner.services import get_docker_bin, is_docker_ready


_DOCKER_VM_PATH = "~/Library/Containers/com.docker.docker"

_DOCKER_LOG_PATHS = [
    "~/Library/Containers/com.docker.docker/Data/log",
    "~/Library/Group Containers/group.com.docker/log",
    "~/Library/Application Support/Docker Desktop/log",
    "~/Library/Logs/Docker Desktop",
]

_DOCKER_CONFIG_PATHS = [
    "~/.docker",
    "~/Library/Group Containers/group.com.docker/settings-store.json",
]


def scan() -> list[Domain]:
    domains: list[Domain] = []
    docker_ready = is_docker_ready()
    docker_bin = get_docker_bin()

    # Docker is not started automatically. It is scanned only when the daemon
    # is already reachable because Docker Desktop startup is user-controlled.
    if docker_ready and docker_bin:
        domains.extend(_scan_daemon(docker_bin))

    domains.extend(_scan_host_logs())
    domains.extend(_scan_host_config())

    # If the daemon is unavailable, Docker Desktop's VM disk is the only
    # reliable view of image/volume/build-cache storage from the host.
    if not docker_ready:
        fallback = _scan_vm_disk()
        if fallback:
            domains.append(fallback)

    return domains


def _scan_daemon(docker_bin: str) -> list[Domain]:
    domains: list[Domain] = []

    stdout, _, rc = _docker(docker_bin, "system df -v", timeout=30)
    if rc != 0:
        fallback = _scan_vm_disk()
        return [fallback] if fallback else []

    summary = _parse_system_df_summary(stdout)
    image_entries = _scan_images(docker_bin)
    container_entries = _scan_containers(docker_bin)
    volume_entries = _parse_volume_entries(stdout)

    images_bytes = summary.get("images", 0)
    containers_bytes = summary.get("containers", 0)
    volumes_bytes = summary.get("volumes", 0)
    build_bytes = summary.get("build_cache", 0)

    # Older Docker variants can omit some summary rows; keep the older verbose
    # parsing as a fallback for volumes and build cache.
    if not volumes_bytes:
        volumes_bytes = sum(e.bytes for e in volume_entries)
    if not build_bytes:
        build_bytes = _parse_build_cache_total(stdout)

    if images_bytes:
        domains.append(Domain(
            id="docker.images",
            name="Docker Images",
            category="Docker",
            total_bytes=images_bytes,
            safety=SafetyTag.REGENERABLE,
            description="Pulled and locally built Docker images. Re-pulled or rebuilt on next use.",
            entries=image_entries[:30],
            cleanup_command="docker image prune -a",
            cleanup_impact="Unused images are removed. Needed images must be re-pulled from the registry or rebuilt from Dockerfiles.",
        ))

    if containers_bytes:
        domains.append(Domain(
            id="docker.containers",
            name="Docker Containers",
            category="Docker",
            total_bytes=containers_bytes,
            safety=SafetyTag.REGENERABLE,
            description="Stopped and running container writable layers.",
            entries=container_entries[:30],
            cleanup_command="docker container prune",
            cleanup_impact="Stopped containers are removed. Named volumes are not removed, but unsaved container filesystem changes are lost.",
        ))

    if volumes_bytes:
        domains.append(Domain(
            id="docker.volumes",
            name="Docker Volumes",
            category="Docker",
            total_bytes=volumes_bytes,
            safety=SafetyTag.SAFE_TO_DELETE,
            description="Named Docker volumes. These often contain persistent database data, uploads, or application state.",
            entries=volume_entries[:30],
            cleanup_command="docker volume prune",
            cleanup_impact="Volumes may contain persistent database data, uploads, or application state. Verify contents before deleting.",
        ))

    if build_bytes:
        domains.append(Domain(
            id="docker.build_cache",
            name="Docker Build Cache",
            category="Docker",
            total_bytes=build_bytes,
            safety=SafetyTag.REGENERABLE,
            description="Docker BuildKit layer cache. Fully regenerable; the next build just takes longer.",
            entries=[],
            cleanup_command="docker builder prune -a",
            cleanup_impact="Next build will re-download base layers and re-execute build steps. No application data is lost.",
        ))

    if not domains:
        fallback = _scan_vm_disk()
        if fallback:
            domains.append(fallback)

    return domains


def _scan_images(docker_bin: str) -> list[Entry]:
    stdout, _, rc = _docker(
        docker_bin,
        'image ls -a --format "{{.Repository}}\\t{{.Tag}}\\t{{.ID}}\\t{{.Size}}"',
        timeout=30,
    )
    if rc != 0:
        return []

    entries: list[Entry] = []
    seen: set[str] = set()
    for line in stdout.splitlines():
        parts = line.split("\t")
        if len(parts) != 4:
            continue
        repo, tag, image_id, size_text = parts
        if image_id in seen:
            continue
        seen.add(image_id)
        size = _parse_docker_size(size_text)
        if not size:
            continue
        label = f"{repo}:{tag}" if repo != "<none>" else image_id
        entries.append(Entry(
            path="",
            label=label,
            bytes=size,
            details=f"image ID: {image_id}",
        ))

    return sorted(entries, key=lambda e: e.bytes, reverse=True)


def _scan_containers(docker_bin: str) -> list[Entry]:
    stdout, _, rc = _docker(
        docker_bin,
        'ps -a --size --format "{{.ID}}\\t{{.Names}}\\t{{.Image}}\\t{{.Status}}\\t{{.Size}}"',
        timeout=30,
    )
    if rc != 0:
        return []

    entries: list[Entry] = []
    for line in stdout.splitlines():
        parts = line.split("\t")
        if len(parts) != 5:
            continue
        container_id, name, image, status, size_text = parts
        size = _parse_container_size(size_text)
        if not size:
            continue
        entries.append(Entry(
            path="",
            label=name,
            bytes=size,
            details=f"{container_id} · {image} · {status}",
        ))

    return sorted(entries, key=lambda e: e.bytes, reverse=True)


def _parse_system_df_summary(stdout: str) -> dict[str, int]:
    summary: dict[str, int] = {}
    aliases = {
        "Images": "images",
        "Containers": "containers",
        "Local Volumes": "volumes",
        "Build Cache": "build_cache",
    }
    pattern = re.compile(
        r"^(Images|Containers|Local Volumes|Build Cache)\s+\d+\s+\d+\s+(\S+)",
        re.I,
    )

    for line in stdout.splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        if stripped.startswith(("Images space usage", "Containers space usage", "Local Volumes space usage", "Build cache usage")):
            break
        match = pattern.match(stripped)
        if match:
            label = next(k for k in aliases if k.lower() == match.group(1).lower())
            summary[aliases[label]] = _parse_docker_size(match.group(2))

    return summary


def _parse_volume_entries(stdout: str) -> list[Entry]:
    entries: list[Entry] = []
    section = None
    for line in stdout.splitlines():
        stripped = line.strip()
        if stripped.startswith("Images space usage"):
            section = "images"
            continue
        if stripped.startswith(("Volumes space usage", "Local Volumes space usage")):
            section = "volumes"
            continue
        if stripped.startswith("Build cache usage"):
            section = "build"
            continue

        if section == "volumes" and stripped and not stripped.startswith("VOLUME"):
            parts = stripped.split()
            if len(parts) >= 2:
                name = parts[0]
                size = _parse_docker_size(parts[-1])
                if size:
                    entries.append(Entry(path="", label=name, bytes=size))

    return sorted(entries, key=lambda e: e.bytes, reverse=True)


def _parse_build_cache_total(stdout: str) -> int:
    for line in stdout.splitlines():
        stripped = line.strip()
        if stripped.startswith("Build cache usage"):
            match = re.search(r"([\d.]+)\s*(B|KB|MB|GB|TB)", stripped, re.I)
            if match:
                return _parse_size(match.group(1), match.group(2))
    return 0


def _scan_host_logs() -> list[Domain]:
    entries = _path_entries(_DOCKER_LOG_PATHS)
    total = sum(e.bytes for e in entries)
    if not total:
        return []

    return [Domain(
        id="docker.logs",
        name="Docker Logs",
        category="Docker",
        total_bytes=total,
        safety=SafetyTag.SAFE_TO_DELETE,
        description="Docker Desktop host-side logs and diagnostics.",
        entries=entries,
        cleanup_command=None,
        cleanup_impact="Deleting logs removes diagnostics only. It does not remove images, containers, or volumes.",
    )]


def _scan_host_config() -> list[Domain]:
    entries = _path_entries(_DOCKER_CONFIG_PATHS)
    total = sum(e.bytes for e in entries)
    if not total:
        return []

    return [Domain(
        id="docker.config",
        name="Docker Config & State",
        category="Docker",
        total_bytes=total,
        safety=SafetyTag.SYSTEM_CRITICAL,
        description="Docker CLI configuration, contexts, extensions, and small Desktop state files.",
        entries=entries,
        cleanup_command=None,
        cleanup_impact="This can include registry auth, Docker contexts, and Desktop settings. Do not delete blindly.",
    )]


def _scan_vm_disk() -> Domain | None:
    docker_size = du(_DOCKER_VM_PATH)
    if not docker_size:
        return None
    return Domain(
        id="docker.vm_disk",
        name="Docker Desktop VM Disk",
        category="docker_data",
        total_bytes=docker_size,
        safety=SafetyTag.REGENERABLE,
        description="Combined Docker Desktop VM disk. Start Docker Desktop before scanning to split this into images, containers, volumes, and build cache.",
        entries=[Entry(path=_DOCKER_VM_PATH, label="Docker Desktop VM data", bytes=docker_size)],
        cleanup_command="docker system prune -a && docker builder prune -a && docker volume prune",
        cleanup_impact="Images must be re-pulled or rebuilt. Volumes may contain persistent data; verify before deleting.",
    )


def _path_entries(paths: list[str]) -> list[Entry]:
    entries: list[Entry] = []
    for path in paths:
        expanded = Path(path).expanduser()
        if not expanded.exists():
            continue
        size = du(path)
        if size:
            entries.append(Entry(
                path=path,
                label=expanded.name or path,
                bytes=size,
            ))
    return sorted(entries, key=lambda e: e.bytes, reverse=True)


def _docker(docker_bin: str, args: str, timeout: int) -> tuple[str, str, int]:
    return run_sync(f"{shlex.quote(docker_bin)} {args} 2>/dev/null", timeout=timeout)


def _parse_container_size(s: str) -> int:
    """Parse `docker ps --size` strings like '12.3MB (virtual 1.4GB)'."""
    match = re.match(r"\s*([\d.]+)\s*(B|KB|MB|GB|TB)", s, re.I)
    if not match:
        return 0
    return _parse_size(match.group(1), match.group(2))


def _parse_docker_size(s: str) -> int:
    """Parse Docker df size strings like '1.23GB', '500MB', '0B'."""
    m = re.match(r"([\d.]+)\s*(B|KB|MB|GB|TB)", s.strip(), re.I)
    if not m:
        return 0
    return _parse_size(m.group(1), m.group(2))


def _parse_size(value: str, unit: str) -> int:
    units = {"b": 1, "kb": 1_024, "mb": 1_024**2, "gb": 1_024**3, "tb": 1_024**4}
    mult = units.get(unit.lower(), 1)
    try:
        return int(float(value) * mult)
    except ValueError:
        return 0
