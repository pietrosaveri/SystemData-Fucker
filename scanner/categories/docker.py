"""Docker scanner — images, volumes, build cache via `docker system df`."""
from __future__ import annotations

import re

from model import Domain, Entry, SafetyTag
from scanner.runner import du, run_sync
from scanner.services import ensure_docker


def scan() -> list[Domain]:
    domains: list[Domain] = []

    # Start Docker Desktop if installed but not running; wait until ready
    if not ensure_docker():
        return domains

    # ── docker system df -v ───────────────────────────────────────
    stdout, _, rc = run_sync("docker system df -v 2>/dev/null", timeout=30)
    if rc != 0:
        return domains

    images_bytes    = 0
    volumes_bytes   = 0
    build_bytes     = 0
    image_entries:  list[Entry] = []
    volume_entries: list[Entry] = []

    section = None
    for line in stdout.splitlines():
        stripped = line.strip()
        if stripped.startswith("Images space usage"):
            section = "images"
            continue
        if stripped.startswith("Volumes space usage"):
            section = "volumes"
            continue
        if stripped.startswith("Build cache usage"):
            section = "build"
            # Try to parse total from same line: "Build cache usage: 3.5GB"
            m = re.search(r"([\d.]+)\s*(B|KB|MB|GB|TB)", stripped, re.I)
            if m:
                build_bytes = _parse_size(m.group(1), m.group(2))
            continue

        if section == "images" and stripped and not stripped.startswith("REPOSITORY"):
            parts = stripped.split()
            if len(parts) >= 7:
                repo  = parts[0]
                tag   = parts[1]
                size  = _parse_docker_size(parts[-1])
                label = f"{repo}:{tag}" if repo != "<none>" else parts[2][:20]
                if size:
                    images_bytes += size
                    image_entries.append(Entry(
                        path="", label=label, bytes=size, details=f"image ID: {parts[2][:12]}"
                    ))

        elif section == "volumes" and stripped and not stripped.startswith("VOLUME"):
            parts = stripped.split()
            if len(parts) >= 2:
                name = parts[0]
                size = _parse_docker_size(parts[-1])
                if size:
                    volumes_bytes += size
                    volume_entries.append(Entry(path="", label=name, bytes=size))

    # Fallback: total Docker disk footprint
    if images_bytes == 0 and volumes_bytes == 0 and build_bytes == 0:
        docker_size = du("~/Library/Containers/com.docker.docker")
        if docker_size:
            domains.append(Domain(
                id="docker.total",
                name="Docker Desktop",
                category="container",
                total_bytes=docker_size,
                safety=SafetyTag.REGENERABLE,
                description="Docker Desktop VM disk image (images, containers, volumes, build cache combined).",
                entries=[],
                cleanup_command="docker system prune -a && docker builder prune -a && docker volume prune",
                cleanup_impact="Images must be re-pulled or rebuilt. Volumes may contain persistent data \u2014 verify before deleting.",
            ))
        return domains

    if images_bytes:
        domains.append(Domain(
            id="docker.images",
            name="Docker Images",
            category="container",
            total_bytes=images_bytes,
            safety=SafetyTag.REGENERABLE,
            description="Local Docker images. Re-pulled or rebuilt on next `docker pull` / `docker build`.",
            entries=image_entries[:20],
            cleanup_command="docker image prune -a",
            cleanup_impact="Images must be re-pulled from the registry or rebuilt from Dockerfiles. docker run will re-download them automatically.",
        ))

    if volumes_bytes:
        domains.append(Domain(
            id="docker.volumes",
            name="Docker Volumes",
            category="container",
            total_bytes=volumes_bytes,
            safety=SafetyTag.SAFE_TO_DELETE,
            description="Named Docker volumes. May contain persistent database data — verify before deleting.",
            entries=volume_entries[:20],
            cleanup_command="docker volume prune",
            cleanup_impact="\u26a0 Volumes may contain persistent database data, uploads, or application state. Verify contents before deleting.",
        ))

    if build_bytes:
        domains.append(Domain(
            id="docker.build_cache",
            name="Docker Build Cache",
            category="container",
            total_bytes=build_bytes,
            safety=SafetyTag.REGENERABLE,
            description="Docker BuildKit layer cache. Fully regenerable — next build just takes longer.",
            entries=[],
            cleanup_command="docker builder prune -a",
            cleanup_impact="Next build will re-download base layers and re-execute all build steps. No application data is lost.",
        ))

    return domains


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
