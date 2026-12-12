"""Security & hygiene checks for the home folder (not about disk space).

* Home folder accidentally turned into a Git repository (one `git add .`
  away from pushing ~/.ssh, ~/.aws and shell history to a remote).
* Signing keys / private keys lying in Home, Desktop, Documents or Downloads.
* Credential files readable by other users.
"""
from __future__ import annotations

import os
import stat

from model import Domain, Entry, SafetyTag
from scanner.runner import HOME, pretty, run_args, shell_quote_path

_KEY_EXT = (".jks", ".keystore", ".p12", ".pfx", ".pem", ".p8", ".ppk", ".asc", ".gpg")
_KEY_NAMES = {"id_rsa", "id_ed25519", "id_ecdsa", "id_dsa"}
_SKIP_DIRS = {"node_modules", ".git", ".venv", "venv", "site-packages", "Library", ".Trash", "Pods",
              "build", "dist", ".gradle", "DerivedData"}

_CREDENTIAL_FILES = [
    ("~/.npmrc", "npm auth tokens"),
    ("~/.netrc", "plain-text passwords"),
    ("~/.pypirc", "PyPI upload tokens"),
    ("~/.git-credentials", "plain-text Git passwords/tokens"),
    ("~/.aws/credentials", "AWS access keys"),
    ("~/.docker/config.json", "registry credentials"),
    ("~/.kube/config", "Kubernetes cluster credentials"),
    ("~/.config/gh/hosts.yml", "GitHub CLI token"),
    ("~/.kaggle/kaggle.json", "Kaggle API key"),
    ("~/.huggingface/token", "Hugging Face token"),
    ("~/.cache/huggingface/token", "Hugging Face token"),
    ("~/.env", "environment secrets"),
]


def _home_git() -> list[Domain]:
    git_dir = os.path.join(HOME, ".git")
    if not os.path.isdir(git_dir):
        return []
    remote, _ = run_args(["git", "-C", HOME, "remote", "get-url", "origin"], timeout=5)
    tracked, _ = run_args(["git", "-C", HOME, "ls-files"], timeout=10)
    n = len(tracked.splitlines())
    details = f"remote: {remote.strip() or 'none'} · {n} tracked file(s)"
    return [Domain(
        id="security.home_git",
        name="Your Home Folder Is a Git Repository",
        category="security",
        total_bytes=0,
        safety=SafetyTag.REVIEW,
        description=("A .git folder sits directly in your home folder — usually from running `git init` or "
                     "`git clone` in the wrong place. Every editor then treats your whole home as one project, "
                     "and a single `git add .` + push would upload ~/.ssh keys, cloud credentials and shell history."),
        entries=[Entry(path="~/.git", label="~/.git", bytes=0, details=details)],
        cleanup_command='git -C "$HOME" status   # check nothing you need is only here\nrm -rf "$HOME/.git"',
        cleanup_impact="Removes only Git's tracking data. Your files are not touched.",
        summary="1 issue",
        counts_toward_total=False,
    )]


def _loose_keys() -> list[Domain]:
    entries, paths = [], []
    roots = [(HOME, 0), (os.path.join(HOME, "Desktop"), 3), (os.path.join(HOME, "Documents"), 3),
             (os.path.join(HOME, "Downloads"), 2)]
    for root, max_depth in roots:
        base_depth = root.rstrip("/").count("/")
        for dirpath, dirnames, filenames in os.walk(root):
            depth = dirpath.count("/") - base_depth
            dirnames[:] = [] if depth >= max_depth else [
                d for d in dirnames if d not in _SKIP_DIRS and not d.startswith(".") and not d.endswith(".app")]
            for f in filenames:
                if not (f.lower().endswith(_KEY_EXT) or f in _KEY_NAMES):
                    continue
                p = os.path.join(dirpath, f)
                try:
                    st = os.stat(p)
                except OSError:
                    continue
                notes = ["signing key / certificate / private key outside a protected location"]
                if st.st_mode & stat.S_IROTH:
                    notes.append("readable by every user on this Mac")
                entries.append(Entry(path=pretty(p), label=f, bytes=st.st_size, details=" · ".join(notes)))
                paths.append(p)
    if not entries:
        return []
    return [Domain(
        id="security.loose_keys",
        name="Keys & Certificates in Open Folders",
        category="security",
        total_bytes=0,
        safety=SafetyTag.REVIEW,
        description=("Key stores and key files (.jks, .keystore, .p12, .pem, id_rsa…) in your home, Desktop, "
                     "Documents or Downloads. Losing an app-signing key means you can no longer update your app; "
                     "leaking it lets others sign as you. Keep them in a password manager or encrypted, backed-up folder."),
        entries=entries,
        cleanup_command="\n".join(f"chmod 600 {shell_quote_path(p)}" for p in paths) +
                        "\n# then move them to an encrypted, backed-up location",
        cleanup_impact="chmod 600 makes the files readable only by you. It does not move or delete anything.",
        summary=f"{len(entries)} file(s)",
        counts_toward_total=False,
    )]


def _loose_permissions() -> list[Domain]:
    entries, paths = [], []
    candidates = [(os.path.expanduser(p), what) for p, what in _CREDENTIAL_FILES]
    ssh = os.path.join(HOME, ".ssh")
    try:
        for name in os.listdir(ssh):
            p = os.path.join(ssh, name)
            if os.path.isfile(p) and not name.endswith(".pub") and not name.startswith(("known_hosts", "config",
                                                                                          "authorized_keys", ".")):
                candidates.append((p, "SSH private key"))
    except OSError:
        pass
    for p, what in candidates:
        try:
            st = os.stat(p)
        except OSError:
            continue
        if st.st_mode & (stat.S_IRGRP | stat.S_IROTH | stat.S_IWGRP | stat.S_IWOTH):
            entries.append(Entry(path=pretty(p), label=pretty(p), bytes=0,
                                 details=f"{what} · permissions {stat.filemode(st.st_mode)} — other users can read it"))
            paths.append(p)
    if not entries:
        return []
    return [Domain(
        id="security.permissions",
        name="Credential Files Readable by Others",
        category="security",
        total_bytes=0,
        safety=SafetyTag.REVIEW,
        description="Files holding passwords, tokens or private keys that other accounts on this Mac can read.",
        entries=entries,
        cleanup_command="\n".join(f"chmod 600 {shell_quote_path(p)}" for p in paths),
        cleanup_impact="Restricts the files to your account. Tools that use them keep working.",
        summary=f"{len(entries)} file(s)",
        counts_toward_total=False,
    )]


def scan() -> list[Domain]:
    return _home_git() + _loose_keys() + _loose_permissions()
