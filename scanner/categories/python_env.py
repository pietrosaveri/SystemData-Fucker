"""Python scanner — pip/uv/Poetry/conda caches and virtual environments."""
from __future__ import annotations

import os

from model import Domain, Entry, SafetyTag
from scanner.runner import du_many, expand, fmt_age, last_activity, pretty, run_args

# (path, label, cleanup command)
_CACHES = [
    ("~/Library/Caches/pip", "pip cache", "pip3 cache purge"),
    ("~/.cache/pip", "pip cache (XDG)", "pip3 cache purge"),
    (os.environ.get("UV_CACHE_DIR", "~/.cache/uv"), "uv cache", "uv cache clean"),
    ("~/Library/Caches/pypoetry", "Poetry cache", "poetry cache clear --all ."),
    ("~/.cache/pypoetry", "Poetry cache (XDG)", "poetry cache clear --all ."),
    ("~/Library/Caches/pipenv", "Pipenv cache", "pipenv --clear"),
    ("~/.cache/pre-commit", "pre-commit environments", "pre-commit clean"),
    ("~/miniconda3/pkgs", "conda package cache (miniconda)", "conda clean --all"),
    ("~/anaconda3/pkgs", "conda package cache (anaconda)", "conda clean --all"),
    ("~/miniforge3/pkgs", "conda package cache (miniforge)", "conda clean --all"),
    ("~/.conda/pkgs", "conda package cache", "conda clean --all"),
    ("~/Library/Caches/pyinstaller", "PyInstaller build cache", "rm -rf ~/Library/Caches/pyinstaller"),
    ("~/Library/Application Support/pyinstaller", "PyInstaller bootloader cache",
     'rm -rf "$HOME/Library/Application Support/pyinstaller"'),
]


def scan() -> list[Domain]:
    domains: list[Domain] = []

    present = [(expand(p), label, cmd) for p, label, cmd in _CACHES if os.path.isdir(expand(p))]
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
            id="python.pip_cache",
            name="Python Package Caches",
            category="python",
            total_bytes=sum(e.bytes for e in entries),
            safety=SafetyTag.REGENERABLE,
            description="Downloaded wheels and package archives from pip, uv, Poetry, conda and friends.",
            entries=entries,
            cleanup_command="\n".join(cmds),
            cleanup_impact="Packages are downloaded again the next time you install them. Existing environments keep working.",
        ))

    # ── Virtual environments across the home folder (not inside Library) ──
    out, _ = run_args([
        "find", expand("~"), "-maxdepth", "7",
        "(", "-path", expand("~/Library"), "-o", "-path", expand("~/.Trash"), "-o", "-name", "node_modules",
        "-o", "-path", "*/.git", ")", "-prune",
        "-o", "-type", "f", "-name", "pyvenv.cfg", "-print",
    ], timeout=90)
    venvs = sorted({os.path.dirname(p) for p in out.splitlines() if p})
    vsizes = du_many(venvs)
    venv_entries = []
    for v in venvs:
        size = vsizes.get(v, 0)
        if not size:
            continue
        project = os.path.dirname(v)
        notes = [f"project: {pretty(project)}"]
        if not any(os.path.exists(os.path.join(project, f)) for f in
                   ("pyproject.toml", "requirements.txt", "setup.py", "Pipfile", "uv.lock", "poetry.lock")):
            notes.append("no requirements file next to it")
        notes.append(f"last used {fmt_age(last_activity(v))}")
        venv_entries.append(Entry(path=pretty(v), label=pretty(v), bytes=size, details=" · ".join(notes)))
    if venv_entries:
        venv_entries.sort(key=lambda e: e.bytes, reverse=True)
        domains.append(Domain(
            id="python.venvs",
            name="Python Virtual Environments",
            category="python",
            total_bytes=sum(e.bytes for e in venv_entries),
            safety=SafetyTag.REGENERABLE,
            description=(f"{len(venv_entries)} virtual environment(s) found across your projects. Environments of "
                         "finished projects can be deleted and recreated from requirements files."),
            entries=venv_entries[:40],
            cleanup_command="rm -rf <project>/.venv   # recreate with: python3 -m venv .venv && pip install -r requirements.txt",
            cleanup_impact="The project needs `pip install` / `uv sync` before it runs again.",
        ))

    return domains
