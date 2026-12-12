<p align="center">
	<img src="BuildApp/Icon02.png" width="220" alt="SystemData Fucker Logo">
</p>

<h1 align="center">SystemData Fucker</h1>

<p align="center">
	<img src="https://img.shields.io/badge/macOS-12%2B-000000?style=for-the-badge&logo=apple&logoColor=white" alt="macOS 12+">
	<img src="https://img.shields.io/badge/Python-3.11%2B-3776AB?style=for-the-badge&logo=python&logoColor=white" alt="Python 3.11+">
	<img src="https://img.shields.io/badge/System%20Data-Finally%20Visible-2f7d32?style=for-the-badge" alt="System Data visible">
</p>

<p align="center">
	<img src="https://img.shields.io/static/v1?label=%F0%9F%A7%B9&message=Clean%20up%20time&style=flat&color=f39c12" alt="Clean up time">
	<img src="https://img.shields.io/static/v1?label=%F0%9F%A7%BE&message=No%20mystery%20blob&style=flat&color=16a085" alt="No mystery blob">
	<img src="https://img.shields.io/static/v1?label=%F0%9F%92%BE&message=Retro%20vibes&style=flat&color=34495e" alt="Retro vibes">
</p>

## About

You open Storage settings, see System Data taking half your disk, and macOS gives you basically zero details.

This app fixes that.

SystemData Fucker scans your Mac locally and breaks the giant System Data blob into real categories you can understand and clean, without guessing.

Easy, fun, and a little bit aggressive (because we hate the systemdata).

## Bring back the marvelous Apple System 1 style!

<p align="center">
	<img src="_imgs/home.png" width="900" alt="SystemData Fucker main window">
</p>

<p align="center">
	<img src="_imgs/details.png" width="900" alt="SystemData Fucker details dialog">
</p>

## What it finds

Nothing is hard-coded to one machine. Each scan builds an index of what is actually installed on *your* Mac (app bundles, bundle IDs, embedded helpers, command-line tools on your `PATH`, editor extensions) and compares everything it finds against it.

- **◆ Uninstalled apps**: data left behind by apps you already deleted, in Containers, Group Containers, Application Support, Caches, Logs, Preferences, WebKit, HTTPStorages, Saved Application State, `/Library/Application Support` and leftover `~/.dotfolders`. Folders are matched by bundle ID when possible (high confidence) and by name otherwise. Vendor suites like Microsoft, Google or Adobe are matched per product, so keeping Word doesn't hide Teams leftovers. Optional Apple apps (GarageBand, iMovie, Keynote…) are reported but never touched automatically.
- **Leftover temp files**: forgotten restore images and installers in app temp folders, old `.ipsw` files, `Install macOS` apps, and large stale items in the per-user temp dir.
- **App data**: what each *installed* app stores (WhatsApp, Telegram, Slack, Docker…), with a hint on how to clean it from inside the app.
- **AI models**: Hugging Face models (one row per repo), LM Studio, Ollama (read from disk, no server needed) and the usual model caches (Whisper, Torch, CLIP, PaddleOCR, NLTK…).
- **Developer tools**:
  - Xcode: DerivedData, device support, simulators (including unavailable ones).
  - Android: system images that no emulator uses or that can't run on your CPU, the SDK, AVDs, old Android Studio versions.
  - Docker, Gradle, Flutter, CocoaPods, SwiftPM, Cargo and Go.
  - Node: npm, Yarn, pnpm and Bun caches, plus `node_modules` and stray ones in your home folder.
  - Python: pip, uv, Poetry and conda caches, and every virtualenv.
  - Homebrew: `brew cleanup` preview and installed packages.
  - Old runtime versions: nvm, pyenv, rustup, SDKMAN, JDKs, Gradle wrappers.
  - Test browsers: Puppeteer, Playwright, Selenium and Chrome for Testing, flagging outdated and Intel-only builds.
- **IDE caches**: old JetBrains versions, VS Code / Cursor / Windsurf data for projects that no longer exist, Electron app caches.
- **Home folder clutter**: shell rc backups, swap files, heap dumps, empty folders, old `.dmg`/`.pkg` installers in Downloads and Desktop.
- **Background items** *(not counted in the total)*: launch agents and daemons whose app is gone, orphaned privileged helpers, system extensions and audio drivers.
- **Security** *(not counted in the total)*: loose signing keys, keystores and private keys lying in your home folder, and credential files other users can read.

Each size is counted only once, even when two scanners look at the same folder.

### Safety tags

| Tag | Meaning |
|-----|---------|
| `[S]` | Safe: leftovers or caches nobody needs. |
| `[R]` | Regenerable: deleting is fine, but tools will re-download or rebuild it. |
| `[U]` | User data: your stuff. Review it, and clean from inside the app if you can. |
| `[?]` | Review: a finding to look at, not something to delete blindly. |

**Cleanup is copy-only.** The app never deletes anything itself. Buttons copy the suggested command so you can read it and run it yourself in Terminal.

**Tip:** give your terminal (or the built app) *Full Disk Access* in System Settings → Privacy & Security. Without it, macOS hides some Containers and the uninstalled-app results will be incomplete.

## Install

1. Requirements

- macOS 12+
- Python 3.11+

2. Install dependencies (mandatory for app to work)

```bash
pip3 install -r requirements.txt
```

3. Run

```bash
python3 main.py
```

The UI opens at http://localhost:7681

## Build .app

```bash
cd BuildApp
chmod +x build_app.sh
./build_app.sh
```

Optional DMG:

```bash
./build_app.sh --dmg
```
The `.app` file will be in the folder `BuildApp`, if removed from that folder and placed somewhere else it will now work as it needs the `.venv` of the project. the `.venv` is about 52MB, unfortunally that is manadatory.

## Icon option (USE_CUSTOM_ICON)

In BuildApp/build_app.sh you can choose the icon behavior with:

```bash
USE_CUSTOM_ICON=true
```

- true: use BuildApp/logo.png and generate a custom icon via make_icon.py
- false: use the original Apple-style BuildApp/Icon02.png (no custom icon drawing)

Set the value you want, then run build_app.sh.

**NOTE**: the custom icon, when `USE_CUSTOM_ICON=true` makes the app much more lightweight, so if you do not have lots of space on you mac, i would suggest you to use that one.


```bash
- app size with custom Icon ~ 100KB
- app size with apple style ~ 1Mb
```


## Safety

- Local-only app.
- No cloud upload.
- No hidden network calls, except localhost for the UI.
- Always double-check before deleting system files.
