"""Installed language toolchain versions (nvm, fnm, Volta, pyenv, uv, rustup, Gradle…).

Version managers keep every version you ever installed. Each Node or Python
version is 50–300 MB, each Rust toolchain ~1 GB, each Gradle distribution
~150–400 MB.
"""
from __future__ import annotations

import os
import re

from model import Domain, Entry, SafetyTag
from scanner.runner import du_many, fmt_age, last_activity, list_children, pretty

# (root containing one folder per version, label, removal hint)
_MANAGERS = [
    ("~/.nvm/versions/node", "Node.js (nvm)", "nvm uninstall <version>"),
    ("~/Library/Application Support/fnm/node-versions", "Node.js (fnm)", "fnm uninstall <version>"),
    ("~/.local/share/fnm/node-versions", "Node.js (fnm)", "fnm uninstall <version>"),
    ("~/.volta/tools/image/node", "Node.js (Volta)", "rm -rf <folder>"),
    ("~/.pyenv/versions", "Python (pyenv)", "pyenv uninstall <version>"),
    ("~/.local/share/uv/python", "Python (uv)", "uv python uninstall <version>"),
    ("~/.rustup/toolchains", "Rust (rustup)", "rustup toolchain uninstall <name>"),
    ("~/.asdf/installs", "asdf", "asdf uninstall <tool> <version>"),
    ("~/.sdkman/candidates/java", "Java (SDKMAN!)", "sdk uninstall java <version>"),
    ("~/.gradle/wrapper/dists", "Gradle wrapper", "rm -rf <folder>"),
    ("~/Library/Java/JavaVirtualMachines", "Java JDKs (IDE-downloaded)", "rm -rf <folder>"),
]


def _vkey(name: str) -> tuple:
    return tuple(int(x) for x in re.findall(r"\d+", name)) or (0,)


def scan() -> list[Domain]:
    groups: list[tuple[str, str, list[str]]] = []
    for root, label, hint in _MANAGERS:
        versions = [p for p in list_children(root) if os.path.isdir(p) and not os.path.islink(p)]
        if root.endswith("asdf/installs"):
            versions = [v for tool in versions for v in list_children(tool) if os.path.isdir(v)]
        if versions:
            groups.append((label, hint, versions))
    if not groups:
        return []

    sizes = du_many([v for _, _, vs in groups for v in vs])
    entries: list[Entry] = []
    multi = 0
    for label, hint, versions in groups:
        versions = [v for v in versions if sizes.get(v, 0) > 0]
        newest = max(versions, key=lambda v: _vkey(os.path.basename(v))) if versions else None
        if len(versions) > 1:
            multi += len(versions) - 1
        for v in versions:
            notes = [label]
            if len(versions) > 1 and v != newest:
                notes.append("older version")
            notes.append(f"last used {fmt_age(last_activity(v))}")
            notes.append(f"remove: {hint}")
            entries.append(Entry(path=pretty(v), label=f"{label.split(' (')[0]} {os.path.basename(v)}",
                                 bytes=sizes.get(v, 0), details=" · ".join(notes)))
    if not entries:
        return []
    entries.sort(key=lambda e: e.bytes, reverse=True)
    return [Domain(
        id="toolchains.versions",
        name="Language & Build Tool Versions",
        category="toolchains",
        total_bytes=sum(e.bytes for e in entries),
        safety=SafetyTag.REGENERABLE,
        description=("Every Node, Python, Rust, Java and Gradle version installed by version managers. Old "
                     "versions stay forever unless you remove them."),
        entries=entries,
        cleanup_command=None,
        cleanup_impact="Remove versions no project uses. Projects that pin an old version will re-download it.",
        summary=f"{multi} older version(s)" if multi else None,
    )]
