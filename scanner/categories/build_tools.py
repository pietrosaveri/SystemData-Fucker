"""Build tools scanner — Cargo, Go, Ruby gems, Maven, CocoaPods, SwiftPM."""
from __future__ import annotations

from model import Domain, Entry, SafetyTag
from scanner.runner import du


_TOOLS: list[tuple[str, str, str, str, str, str, SafetyTag]] = [
    # (domain_id, name, category, path, description, cleanup_cmd, safety)
    (
        "build_tools.cargo",
        "Rust / Cargo Registry",
        "cargo",
        "~/.cargo",
        "Rust crate download cache and compiled artifacts. `cargo cache -a` cleans old versions.",
        "cargo cache -a 2>/dev/null || rm -rf ~/.cargo/registry/cache",
        SafetyTag.REGENERABLE,
    ),
    (
        "build_tools.go",
        "Go Module Cache",
        "go",
        "~/go/pkg/mod",
        "Go module download cache. Regenerated on next `go build`.",
        "go clean -modcache",
        SafetyTag.REGENERABLE,
    ),
    (
        "build_tools.ruby",
        "Ruby Gems",
        "ruby",
        "~/.gem",
        "Installed Ruby gems. Remove unused gems with `gem cleanup`.",
        "gem cleanup",
        SafetyTag.SAFE_TO_DELETE,
    ),
    (
        "build_tools.maven",
        "Maven Local Repository",
        "maven",
        "~/.m2/repository",
        "Maven dependency cache. Re-downloaded on next `mvn` build.",
        "rm -rf ~/.m2/repository",
        SafetyTag.REGENERABLE,
    ),
    (
        "build_tools.cocoapods",
        "CocoaPods Cache",
        "cocoapods",
        "~/Library/Caches/CocoaPods",
        "CocoaPods download cache. Regenerated via `pod install`.",
        "pod cache clean --all",
        SafetyTag.REGENERABLE,
    ),
    (
        "build_tools.cocoapods_specs",
        "CocoaPods Specs Repo",
        "cocoapods",
        "~/.cocoapods",
        "CocoaPods master specs repository. Updated via `pod repo update`.",
        "pod repo remove master && pod setup",
        SafetyTag.REGENERABLE,
    ),
    (
        "build_tools.swiftpm",
        "Swift Package Manager Cache",
        "swift_pm",
        "~/Library/Caches/org.swift.swiftpm",
        "SwiftPM dependency download cache. Recreated on next Xcode/swift build.",
        "rm -rf ~/Library/Caches/org.swift.swiftpm",
        SafetyTag.REGENERABLE,
    ),
]


def scan() -> list[Domain]:
    domains: list[Domain] = []
    for domain_id, name, category, path, desc, cmd, safety in _TOOLS:
        size = du(path)
        if size:
            domains.append(Domain(
                id=domain_id,
                name=name,
                category=category,
                total_bytes=size,
                safety=safety,
                description=desc,
                entries=[Entry(path=path, label=path, bytes=size)],
                cleanup_command=cmd,
            ))
    return domains
