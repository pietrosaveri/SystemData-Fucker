"""Node.js scanner — npm/Yarn/pnpm/Bun caches and node_modules folders."""
from __future__ import annotations

import os

from model import Domain, Entry, SafetyTag
from scanner.runner import du_many, expand, fmt_age, last_activity, pretty, run_args, shell_quote_path

# (path, label, cleanup)
_CACHES = [
    ("~/.npm/_cacache", "npm package cache", "npm cache clean --force"),
    ("~/.npm/_npx", "npx tool cache", "rm -rf ~/.npm/_npx"),
    ("~/.npm/_logs", "npm logs", "rm -rf ~/.npm/_logs"),
    ("~/Library/Caches/Yarn", "Yarn classic cache", "yarn cache clean"),
    ("~/.yarn/cache", "Yarn cache", "yarn cache clean"),
    ("~/.yarn/berry/cache", "Yarn Berry cache", "yarn cache clean --all"),
    ("~/Library/pnpm/store", "pnpm store", "pnpm store prune"),
    ("~/Library/pnpm", "pnpm home (store + global packages)", "pnpm store prune"),
    ("~/.pnpm-store", "pnpm store", "pnpm store prune"),
    ("~/.local/share/pnpm", "pnpm store", "pnpm store prune"),
    ("~/.bun/install/cache", "Bun install cache", "bun pm cache rm"),
    ("~/Library/Caches/node-gyp", "node-gyp headers", "rm -rf ~/Library/Caches/node-gyp"),
    ("~/Library/Caches/typescript", "TypeScript type cache", "rm -rf ~/Library/Caches/typescript"),
    ("~/Library/Caches/next-swc", "Next.js SWC binaries", "rm -rf ~/Library/Caches/next-swc"),
    ("~/.cache/electron", "Electron downloads", "rm -rf ~/.cache/electron"),
    ("~/Library/Caches/electron", "Electron downloads", "rm -rf ~/Library/Caches/electron"),
    ("~/Library/Caches/Cypress", "Cypress binaries", "npx cypress cache clear"),
]


def scan() -> list[Domain]:
    domains: list[Domain] = []

    present = []
    for p, label, cmd in _CACHES:
        ap = expand(p)
        # A parent already listed (e.g. ~/Library/pnpm after ~/Library/pnpm/store) would double count
        if os.path.isdir(ap) and not any(ap.startswith(q + "/") or q.startswith(ap + "/") for q, _, _ in present):
            present.append((ap, label, cmd))
    sizes = du_many([p for p, _, _ in present])
    entries, cmds = [], []
    for p, label, cmd in present:
        if sizes.get(p, 0) < 1024 * 1024:
            continue
        entries.append(Entry(path=pretty(p), label=label, bytes=sizes[p],
                             details=f"last used {fmt_age(last_activity(p))}"))
        if cmd not in cmds:
            cmds.append(cmd)
    if entries:
        entries.sort(key=lambda e: e.bytes, reverse=True)
        domains.append(Domain(
            id="node.npm_cache",
            name="JavaScript Package Caches",
            category="npm",
            total_bytes=sum(e.bytes for e in entries),
            safety=SafetyTag.REGENERABLE,
            description="Download caches of npm, npx, Yarn, pnpm and Bun, plus build-tool caches.",
            entries=entries,
            cleanup_command="\n".join(cmds),
            cleanup_impact="Packages are downloaded again on the next install. Existing projects keep working.",
        ))

    # ── node_modules across the home folder ─────────────────────────
    out, _ = run_args([
        "find", expand("~"), "-maxdepth", "8",
        "(", "-path", expand("~/Library"), "-o", "-path", expand("~/.Trash"), "-o", "-path", "*/.git", ")", "-prune",
        "-o", "-type", "d", "-name", "node_modules", "-prune", "-print",
    ], timeout=90)
    home = expand("~")
    # Skip node_modules inside hidden tool folders (~/.vscode/extensions, ~/.nvm…): those are not projects
    dirs = [d for d in out.splitlines() if d and "/." not in d[len(home):]]
    sizes = du_many(dirs)
    nm_entries, stray = [], []
    for d in dirs:
        size = sizes.get(d, 0)
        if size < 1024 * 1024:
            continue
        project = os.path.dirname(d)
        has_pkg = os.path.exists(os.path.join(project, "package.json"))
        notes = [] if has_pkg else ["no package.json next to it — probably installed in the wrong folder"]
        if not has_pkg:
            stray.append(d)
        notes.append(f"last installed {fmt_age(last_activity(d))}")
        nm_entries.append(Entry(path=pretty(d), label=pretty(project), bytes=size, details=" · ".join(notes)))
    if nm_entries:
        nm_entries.sort(key=lambda e: e.bytes, reverse=True)
        domains.append(Domain(
            id="node.node_modules",
            name="node_modules Folders",
            category="node",
            total_bytes=sum(e.bytes for e in nm_entries),
            safety=SafetyTag.REGENERABLE,
            description=(f"{len(nm_entries)} node_modules folder(s). Projects you are not working on can drop "
                         "them and run `npm install` when needed."),
            entries=nm_entries[:40],
            cleanup_command=("\n".join(f"rm -rf {shell_quote_path(d)}   # no package.json" for d in stray)
                             if stray else "npx npkill   # interactive picker"),
            cleanup_impact="Restored with `npm install` / `yarn` / `pnpm install` in each project.",
            summary=f"{len(stray)} stray" if stray else None,
        ))

    return domains
