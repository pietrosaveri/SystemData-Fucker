"""~/.cache — the XDG cache folder used by most command-line tools and Python/JS libraries.

macOS apps use ~/Library/Caches, but cross-platform tools (uv, pip, Hugging
Face, Puppeteer, pre-commit, ruff, Prisma, Cypress, Zig…) write to ~/.cache,
which Finder hides and most cleaners ignore.
"""
from __future__ import annotations

import os

from model import Domain, Entry, SafetyTag
from scanner import claims
from scanner.appindex import get_index
from scanner.runner import du_children, expand, fmt_age, last_activity, pretty, shell_quote_path

# folder -> (what it is, commands that own it)
_KNOWN = {
    "uv": ("uv Python package cache", ["uv"]),
    "pip": ("pip download cache", ["pip", "pip3"]),
    "pypoetry": ("Poetry cache", ["poetry"]),
    "pre-commit": ("pre-commit hook environments", ["pre-commit"]),
    "ruff": ("Ruff linter cache", ["ruff"]),
    "mypy": ("mypy type-check cache", ["mypy"]),
    "black": ("Black formatter cache", ["black"]),
    "puppeteer": ("Chrome downloaded by Puppeteer", ["node"]),
    "ms-playwright": ("browsers downloaded by Playwright", ["node"]),
    "selenium": ("browser drivers downloaded by Selenium", ["python3"]),
    "cypress": ("Cypress test runner binaries", ["node"]),
    "prisma": ("Prisma engines", ["node"]),
    "electron": ("Electron runtime downloads", ["node"]),
    "electron-builder": ("electron-builder toolchains", ["node"]),
    "node-gyp": ("Node.js headers for native modules", ["node"]),
    "typescript": ("TypeScript type cache", ["node"]),
    "yarn": ("Yarn cache", ["yarn"]),
    "pnpm": ("pnpm cache", ["pnpm"]),
    "deno": ("Deno module cache", ["deno"]),
    "bazel": ("Bazel build outputs", ["bazel", "bazelisk"]),
    "go-build": ("Go build cache", ["go"]),
    "golangci-lint": ("golangci-lint cache", ["golangci-lint"]),
    "zig": ("Zig compiler cache", ["zig"]),
    "tree-sitter": ("tree-sitter parsers", ["tree-sitter", "nvim"]),
    "nvim": ("Neovim cache", ["nvim"]),
    "gh": ("GitHub CLI cache", ["gh"]),
    "firebase": ("Firebase emulators", ["firebase"]),
    "yt-dlp": ("yt-dlp cache", ["yt-dlp"]),
    "cycles": ("Blender Cycles kernels", ["blender"]),
    "mesa_shader_cache": ("OpenGL shader cache", []),
    "huggingface": ("Hugging Face models", []),
    "whisper": ("Whisper models", []),
    "torch": ("PyTorch Hub weights", []),
    "jedi": ("Jedi autocompletion cache", []),
    "pylint": ("pylint cache", ["pylint"]),
    "bun": ("Bun install cache", ["bun"]),
    "vscode-ripgrep": ("ripgrep binaries for VS Code extensions", []),
    "codex-runtimes": ("OpenAI Codex runtimes", ["codex"]),
}


def _root() -> str:
    return expand(os.environ.get("XDG_CACHE_HOME", "~/.cache"))


def scan() -> list[Domain]:
    ix = get_index()
    entries, orphan_paths = [], []
    for path, size in du_children(_root()):
        size = claims.unclaimed_size(path, size)
        if size < 1024 * 1024:
            continue
        name = os.path.basename(path)
        what, owners = _KNOWN.get(name, ("", []))
        notes = [what] if what else []
        if owners and not any(ix.has_command(o) or ix.name_status(o) == "installed" for o in owners):
            notes.append("owning tool not found on this Mac")
            orphan_paths.append(path)
        notes.append(f"last modified {fmt_age(last_activity(path))}")
        entries.append(Entry(path=pretty(path), label=name, bytes=size, details=" · ".join(notes)))
    if not entries:
        return []
    entries.sort(key=lambda e: e.bytes, reverse=True)
    return [Domain(
        id="cache.xdg",
        name="Command-line Tool Caches (~/.cache)",
        category="caches",
        total_bytes=sum(e.bytes for e in entries),
        safety=SafetyTag.REGENERABLE,
        description=("Hidden cache folder used by command-line tools and Python/JavaScript libraries. "
                     "Everything here is recreated on demand."),
        entries=entries,
        cleanup_command=("\n".join(f"rm -rf {shell_quote_path(p)}   # tool not installed" for p in orphan_paths)
                         if orphan_paths else "uv cache clean; pip3 cache purge   # or delete single folders"),
        cleanup_impact="Tools re-download or rebuild what they need on next use (first run is slower).",
        summary=f"{len(orphan_paths)} without owner" if orphan_paths else None,
    )]
