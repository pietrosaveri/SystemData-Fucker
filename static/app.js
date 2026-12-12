/* ── app.js — SystemData Fucker frontend ──────────────────────────── */
"use strict";

// ── Constants ──────────────────────────────────────────────────────────
const CATEGORY_META = {
  orphans:      { label: "Uninstalled",       order: 0, highlight: true },
  temp:         { label: "Leftover Temp",     order: 1 },
  app_data:     { label: "App Data",          order: 2 },
  ai_models:    { label: "AI Models",         order: 3 },
  caches:       { label: "Caches",            order: 4 },
  ios_dev:      { label: "iOS Dev",           order: 5 },
  android:      { label: "Android",           order: 6 },
  docker_data:  { label: "Docker",            order: 7 },
  build:        { label: "Build",             order: 8 },
  toolchains:   { label: "Toolchains",        order: 9 },
  dev_browsers: { label: "Test Browsers",     order: 10 },
  node:         { label: "Node.js",           order: 11 },
  python:       { label: "Python",            order: 12 },
  home:         { label: "Home Folder",       order: 13 },
  system:       { label: "System",            order: 14 },
  backups:      { label: "Backups",           order: 15 },
  background:   { label: "Background Items",  order: 16, issues: true },
  security:     { label: "Security",          order: 17, issues: true },
  other:        { label: "Other",             order: 18 },
};

const SAFETY_LABELS = {
  regenerable: "R",
  safe:        "S",
  user_data:   "U",
  review:      "?",
  critical:    "!",
};
const SAFETY_TITLES = {
  regenerable: "Regenerable — recreated automatically on next use",
  safe:        "Safe to delete — no rebuild needed",
  user_data:   "Your data — clean it up from inside the app",
  review:      "Review — not about space; a setting or file worth checking",
  critical:    "System critical — do not delete without care",
};

const SAFETY_IMPACT_TEXT = {
  regenerable: "This data is recreated automatically on next use. No permanent data loss.",
  safe:        "This data will NOT be automatically recreated after deletion.",
  user_data:   "This is your data (chats, media, settings). Delete it from inside the app, not with rm.",
  review:      "Review each item before acting — these commands change files or settings.",
  critical:    "⚠ System-critical data. Deleting may cause system instability or data loss.",
};

const SAFETY_INFO_TEXT = {
  regenerable: "Regenerable: this can usually be deleted because the related tool can recreate it, although the next run/build/download may be slower.",
  safe:        "Safe to delete: this is not required by macOS itself, but it may still contain useful project state, old builds, logs, backups, or manually created data.",
  user_data:   "User data: real content that belongs to you inside an installed app. Use the app's own storage settings to clean it.",
  review:      "Review: a finding about security or background activity rather than disk space.",
  critical:    "System critical: treat this as operating-system data. Do not delete it unless you understand exactly what created it and have a backup.",
};

const DOMAIN_INFO = {
  "android.sdk": {
    what: "Installed Android platform files, build tools, emulator system images, command-line tools, and optional NDK packages.",
    usedFor: "Android Studio, Gradle Android builds, emulator launches, device debugging, and command-line Android tooling.",
    whyCreated: "Created when Android Studio installs SDK components or when you add API levels, emulator images, build-tools, or NDK versions.",
    keepWhen: "Keep API levels, build-tools, and NDK versions that active projects still compile against.",
  },
  "android.avd": {
    what: "Android Virtual Device data: emulator disk images, snapshots, quick-boot state, and per-emulator storage.",
    usedFor: "Running Android apps in the emulator and preserving emulator state between launches.",
    whyCreated: "Created when you make an emulator in Android Studio Device Manager; grows as apps, snapshots, and system updates are used inside the emulator.",
    keepWhen: "Keep AVDs you actively test against, especially if they contain app data or configured test accounts.",
  },
  "android.studio": {
    what: "Android Studio application support files, settings, plugins, indexes, and version-specific state.",
    usedFor: "IDE startup, project indexing, plugin configuration, and preserving settings across Android Studio versions.",
    whyCreated: "Created automatically by Android Studio and accumulated when you install or upgrade versions.",
    keepWhen: "Keep the folders for Android Studio versions you still launch or need to roll back to.",
  },
  "backups.mobile_sync": {
    what: "Local Finder/iTunes backups of iPhone and iPad devices.",
    usedFor: "Restoring a device locally without relying only on iCloud backups.",
    whyCreated: "Created when you back up an iOS device to this Mac through Finder or older iTunes workflows.",
    keepWhen: "Keep recent backups for devices you may need to restore, especially before OS upgrades, device repairs, or migrations.",
  },
  "build_tools.cargo": {
    what: "Rust package registry downloads, source checkouts, and compiled dependency artifacts.",
    usedFor: "Cargo builds, tests, documentation generation, and reusing downloaded Rust crates.",
    whyCreated: "Created by Cargo when Rust projects download dependencies or compile shared artifacts.",
    keepWhen: "Keep it when you regularly build Rust projects and want faster builds.",
  },
  "build_tools.go": {
    what: "Downloaded Go modules and cached module source files.",
    usedFor: "Go builds, tests, language servers, and avoiding repeated dependency downloads.",
    whyCreated: "Created by the Go toolchain whenever a module dependency is resolved or built.",
    keepWhen: "Keep it when you work offline or want faster repeated Go builds.",
  },
  "build_tools.ruby": {
    what: "Ruby gems installed under your user account.",
    usedFor: "Ruby applications, command-line tools, Rails projects, CocoaPods, and other gem-based tooling.",
    whyCreated: "Created when `gem`, Bundler, or Ruby-based tools install packages outside the system Ruby.",
    keepWhen: "Keep gems used by active Ruby projects or command-line tools.",
  },
  "build_tools.maven": {
    what: "Maven's local repository of Java/Kotlin dependencies, plugins, and build metadata.",
    usedFor: "Maven, Gradle builds that resolve Maven artifacts, Java IDEs, and language tooling.",
    whyCreated: "Created when Java/Kotlin builds download artifacts from Maven repositories.",
    keepWhen: "Keep it when you build Java/Kotlin projects often or need offline builds.",
  },
  "build_tools.cocoapods": {
    what: "CocoaPods downloaded pod archives and cache files.",
    usedFor: "Installing iOS/macOS project dependencies with `pod install`.",
    whyCreated: "Created by CocoaPods so previously downloaded pods do not need to be fetched again.",
    keepWhen: "Keep it when you frequently reinstall pods or work without reliable network access.",
  },
  "build_tools.cocoapods_specs": {
    what: "CocoaPods specifications repository and metadata.",
    usedFor: "Resolving available pod versions and dependency metadata.",
    whyCreated: "Created by CocoaPods setup/update commands when it prepares its local specs index.",
    keepWhen: "Keep it when older CocoaPods workflows or projects still depend on the local specs repo.",
  },
  "build_tools.swiftpm": {
    what: "Swift Package Manager dependency downloads, indexes, and package cache files.",
    usedFor: "SwiftPM builds, Xcode package resolution, and faster repeated dependency fetches.",
    whyCreated: "Created by Xcode or the `swift` command when Swift packages are resolved.",
    keepWhen: "Keep it when you build Swift packages often or need offline package resolution.",
  },
  "caches.electron": {
    what: "Cache folders created by Electron desktop apps such as Slack, Discord, VS Code-like apps, and similar Chromium-based tools.",
    usedFor: "App startup speed, web assets, thumbnails, local databases, and offline app data depending on the app.",
    whyCreated: "Created automatically because Electron apps embed Chromium and store browser-style cache data.",
    keepWhen: "Keep it if the app stores important offline state there; otherwise stale caches are usually disposable.",
  },
  "caches.jetbrains": {
    what: "JetBrains IDE caches, indexes, and temporary project analysis data.",
    usedFor: "Fast search, code completion, inspections, project model loading, and IDE responsiveness.",
    whyCreated: "Created by IntelliJ IDEA, PyCharm, WebStorm, Android Studio-derived tools, and other JetBrains IDEs during indexing.",
    keepWhen: "Keep it when you want large projects to open quickly; deleting causes reindexing.",
  },
  "caches.library": {
    what: "General per-application cache data from apps in your macOS user account.",
    usedFor: "Speeding up apps by storing thumbnails, downloads, web assets, indexes, and temporary computed data.",
    whyCreated: "Created automatically by apps that follow macOS conventions for user cache storage.",
    keepWhen: "Keep cache folders for apps that are open, syncing, or actively processing data.",
  },
  "docker.build_cache": {
    what: "Docker BuildKit layers and intermediate build results.",
    usedFor: "Making repeated Docker image builds faster by reusing previous build steps.",
    whyCreated: "Created whenever Docker builds images and caches layers from Dockerfiles.",
    keepWhen: "Keep it while actively iterating on Docker builds and speed matters.",
  },
  "docker.config": {
    what: "Docker client configuration, Docker Desktop settings, contexts, credentials references, and local state files.",
    usedFor: "Docker login/session behavior, registry configuration, contexts, daemon settings, and Desktop preferences.",
    whyCreated: "Created by Docker Desktop, the Docker CLI, login commands, and configuration changes.",
    keepWhen: "Keep it unless you intentionally want to reset Docker configuration.",
  },
  "docker.containers": {
    what: "Writable container layers for running and stopped Docker containers.",
    usedFor: "Holding filesystem changes made inside containers that are not stored in images or named volumes.",
    whyCreated: "Created when containers are started from images.",
    keepWhen: "Keep containers that contain unsaved work, local databases, or debugging state.",
  },
  "docker.images": {
    what: "Pulled images and locally built images made of reusable filesystem layers.",
    usedFor: "Starting containers quickly and avoiding repeated pulls/builds.",
    whyCreated: "Created by `docker pull`, `docker build`, Docker Compose, and development tools that fetch images.",
    keepWhen: "Keep images you use often, private images that are hard to rebuild, or images needed offline.",
  },
  "docker.logs": {
    what: "Docker Desktop and Docker daemon log files.",
    usedFor: "Troubleshooting Docker startup, networking, image pulls, container runtime issues, and Desktop crashes.",
    whyCreated: "Created continuously by Docker Desktop and related helper services.",
    keepWhen: "Keep recent logs while diagnosing Docker problems.",
  },
  "docker.vm_disk": {
    what: "Docker Desktop's Linux virtual machine disk image on macOS.",
    usedFor: "Storing Docker images, containers, volumes, build cache, and Linux-side Docker filesystem data.",
    whyCreated: "Created by Docker Desktop because Docker runs Linux containers inside a managed Linux VM on macOS.",
    keepWhen: "Keep it unless you are intentionally resetting Docker Desktop storage.",
  },
  "docker.volumes": {
    what: "Named Docker volumes, often used for persistent service data.",
    usedFor: "Databases, uploads, queues, application state, and data that should survive container replacement.",
    whyCreated: "Created by Docker Compose, `docker volume create`, or containers that declare named volumes.",
    keepWhen: "Keep volumes for active projects, databases, or any service with important local state.",
  },
  "flutter.pub_cache": {
    what: "Flutter and Dart package downloads stored by Pub.",
    usedFor: "Resolving Flutter/Dart package dependencies without downloading them every build.",
    whyCreated: "Created by `flutter pub get`, `dart pub get`, and Flutter tooling.",
    keepWhen: "Keep it when you build Flutter projects frequently or need offline dependency access.",
  },
  "gradle.cache": {
    what: "Gradle dependency downloads, build cache, wrapper distributions, and transformed artifacts.",
    usedFor: "Android, Kotlin, Java, and JVM builds that rely on Gradle.",
    whyCreated: "Created by Gradle when projects resolve dependencies, run builds, and cache transformed outputs.",
    keepWhen: "Keep it while building active Gradle projects; deleting causes redownloads and slower builds.",
  },
  "homebrew.cache": {
    what: "Homebrew downloaded bottles, source archives, and installation cache files.",
    usedFor: "Avoiding repeated downloads during installs, upgrades, and reinstalls.",
    whyCreated: "Created by Homebrew as it downloads formula and cask artifacts.",
    keepWhen: "Keep it if you expect to reinstall packages offline or roll back manually.",
  },
  "homebrew.cellar": {
    what: "Installed Homebrew formula versions.",
    usedFor: "Providing command-line tools, libraries, services, and dependencies installed through Homebrew.",
    whyCreated: "Created by `brew install` and `brew upgrade`.",
    keepWhen: "Keep installed versions that active commands, services, or development projects depend on.",
  },
  "logs.diagnostic_reports": {
    what: "Crash reports, spin reports, hang logs, and diagnostic files for apps and processes.",
    usedFor: "Debugging crashes and giving developers diagnostic context.",
    whyCreated: "Created automatically by macOS when apps crash, hang, or produce diagnostic reports.",
    keepWhen: "Keep recent reports if you are troubleshooting app instability.",
  },
  "logs.user_logs": {
    what: "Application log files stored in your user Library.",
    usedFor: "Troubleshooting app behavior, sync problems, crashes, and support requests.",
    whyCreated: "Created by apps that write diagnostic or activity logs under `~/Library/Logs`.",
    keepWhen: "Keep logs for apps you are currently debugging or working with support on.",
  },
  "node.node_modules": {
    what: "Installed JavaScript dependencies inside project folders.",
    usedFor: "Running, building, testing, and developing Node.js projects.",
    whyCreated: "Created by npm, Yarn, or pnpm install commands in each project.",
    keepWhen: "Keep it in active projects if you want them ready to run immediately.",
  },
  "node.npm_cache": {
    what: "npm's package tarball and metadata cache.",
    usedFor: "Speeding up installs and supporting some offline/retry install behavior.",
    whyCreated: "Created by npm whenever packages are installed or fetched.",
    keepWhen: "Keep it if you install packages often or work with unreliable network access.",
  },
  "node.pnpm": {
    what: "pnpm's global content-addressed package store.",
    usedFor: "Sharing one copy of package contents across many projects through pnpm links.",
    whyCreated: "Created by pnpm installs and maintained as packages are added to projects.",
    keepWhen: "Keep it for active pnpm projects; pruning only removes unreferenced packages.",
  },
  "node.yarn": {
    what: "Yarn package cache for classic Yarn and Yarn Berry.",
    usedFor: "Faster package installs and offline installs in Yarn-managed projects.",
    whyCreated: "Created by Yarn when dependencies are resolved and downloaded.",
    keepWhen: "Keep it when active projects rely on Yarn offline cache behavior.",
  },
  "ollama.models": {
    what: "Local large-language-model weights and manifests managed by Ollama.",
    usedFor: "Running local AI models without downloading them each time.",
    whyCreated: "Created by `ollama pull`, app integrations, or local model runs that download model weights.",
    keepWhen: "Keep models you use often, custom models, or models that would be slow/expensive to re-download.",
  },
  "python.pip_cache": {
    what: "pip download and wheel cache for Python packages.",
    usedFor: "Faster Python package installs and avoiding repeated wheel builds/downloads.",
    whyCreated: "Created by pip when installing Python packages.",
    keepWhen: "Keep it if you frequently create virtual environments or install large packages.",
  },
  "python.venvs": {
    what: "Python virtual environments found across your files.",
    usedFor: "Isolating Python interpreters and packages per project.",
    whyCreated: "Created by `python -m venv`, Poetry, Pipenv, uv, IDEs, or project setup scripts.",
    keepWhen: "Keep environments for active projects unless you are ready to recreate dependencies.",
  },
  "simulator.devices": {
    what: "Per-device iOS Simulator data, apps, caches, logs, and snapshots.",
    usedFor: "Running apps in simulated iPhones/iPads while preserving each simulator's state.",
    whyCreated: "Created when Xcode or Simulator creates and boots simulator devices.",
    keepWhen: "Keep devices with test data, configured accounts, or app states you still need.",
  },
  "simulator.runtimes": {
    what: "Installed iOS Simulator runtime images for specific iOS versions.",
    usedFor: "Booting simulators for different iOS versions from Xcode.",
    whyCreated: "Created when Xcode downloads simulator runtimes.",
    keepWhen: "Keep runtimes required for active testing targets or older OS compatibility checks.",
  },
  "system.apfs_snapshots": {
    what: "APFS local filesystem snapshots, commonly made by Time Machine and macOS update workflows.",
    usedFor: "Local restore points and rollback data for recent filesystem states.",
    whyCreated: "Created by macOS, Time Machine, migration/update processes, and backup scheduling.",
    keepWhen: "Keep them unless you need space urgently and understand backup/rollback implications.",
  },
  "system.spotlight": {
    what: "Spotlight search index database.",
    usedFor: "Fast Finder search, Spotlight results, Mail search, metadata lookup, and app launch suggestions.",
    whyCreated: "Created by macOS metadata indexing services.",
    keepWhen: "Keep it unless it is corrupt or being deliberately rebuilt.",
  },
  "xcode.archives": {
    what: "Xcode `.xcarchive` bundles from app distribution or release builds.",
    usedFor: "Uploading builds, keeping dSYMs, symbolication, App Store/TestFlight history, and release records.",
    whyCreated: "Created when you choose Archive in Xcode or run archive builds from CI/local tooling.",
    keepWhen: "Keep archives for shipped releases, builds under review, or versions you may need to symbolicate.",
  },
  "xcode.derived_data": {
    what: "Xcode build products, indexes, module caches, previews, and code-completion data.",
    usedFor: "Making Xcode builds, search, indexing, previews, and code completion faster.",
    whyCreated: "Created by Xcode whenever projects are opened, indexed, built, tested, or previewed.",
    keepWhen: "Keep it while actively working in large projects if you want faster builds and indexing.",
  },
  "xcode.device_support": {
    what: "Debug symbol packages and support files for iOS devices by OS version.",
    usedFor: "Debugging and symbolication when a physical iPhone or iPad is connected.",
    whyCreated: "Created by Xcode when it prepares support files for connected devices or OS versions.",
    keepWhen: "Keep versions for devices you actively debug.",
  },
  "xcode.doc_cache": {
    what: "Xcode documentation cache and search index.",
    usedFor: "Offline/fast documentation lookup inside Xcode.",
    whyCreated: "Created by Xcode when documentation is downloaded or indexed.",
    keepWhen: "Keep it if you use Xcode documentation frequently offline.",
  },
  "orphans.*": {
    what: "Settings, caches, containers and support files of an app or tool that is no longer installed.",
    usedFor: "Nothing anymore. Deleting an app only removes the .app bundle; everything it stored in ~/Library stays behind.",
    whyCreated: "Created by the app while it was installed. macOS has no uninstaller that removes it.",
    keepWhen: "Keep it only if you plan to reinstall the app and want your old settings or documents back. 'Medium' confidence matches are by folder name only — double-check those.",
  },
  "orphans.home_tools": {
    what: "Hidden folders in your home folder (~/.name) whose app or command-line tool is no longer installed.",
    usedFor: "Nothing anymore — the tool that read them is gone.",
    whyCreated: "Developer tools and some apps store settings, plugins and downloads in hidden home folders.",
    keepWhen: "Keep it if you plan to reinstall the tool soon, or if the tool is installed somewhere this scan cannot see.",
  },
  "temp.leftovers": {
    what: "Temporary downloads that were never cleaned up: iPhone restore images stuck in app temp folders, old device updates, macOS installers, stale temp files.",
    usedFor: "Nothing after the update or install finished.",
    whyCreated: "An update or download was interrupted, or the app that made the file never deleted it.",
    keepWhen: "Keep a macOS installer only if you need it to make a bootable USB.",
  },
  "app_data.installed": {
    what: "The largest data folders of apps that are still installed: chat media, browser profiles, editor state, offline files.",
    usedFor: "The app itself — this is your content.",
    whyCreated: "Grows as you use the app (photos and videos received in chats, downloaded content, history).",
    keepWhen: "Always clean from inside the app (each row shows where), never by deleting the folder.",
  },
  "ai.huggingface": {
    what: "Model weights and datasets downloaded by Hugging Face libraries (transformers, diffusers, sentence-transformers, faster-whisper…).",
    usedFor: "Running those models locally without downloading them each time.",
    whyCreated: "Any Python script that loads a model by name downloads it here automatically.",
    keepWhen: "Keep models of active projects. Old experiments can go — check the last-updated date.",
  },
  "ai.lmstudio": {
    what: "Local large language models downloaded with LM Studio.",
    usedFor: "Chatting with / serving models offline.",
    whyCreated: "Downloaded from LM Studio's model browser.",
    keepWhen: "Keep the models you actually run; each one is several GB.",
  },
  "ai.other_models": {
    what: "Model weights and datasets from other AI libraries (Whisper, CLIP, InsightFace, rembg, PaddleOCR, NLTK…).",
    usedFor: "The library that downloaded them.",
    whyCreated: "Downloaded automatically the first time a library runs.",
    keepWhen: "Keep those used by current projects.",
  },
  "browsers.automation": {
    what: "Browser builds downloaded by Puppeteer, Playwright, Selenium and Chrome for Testing.",
    usedFor: "Automated tests and scraping scripts.",
    whyCreated: "Each library version downloads its own matching browser and never deletes the previous one.",
    keepWhen: "Keep the newest build of each browser; outdated ones are never used again.",
  },
  "toolchains.versions": {
    what: "Installed versions of Node.js, Python, Rust, Java and Gradle managed by version managers.",
    usedFor: "Projects that pin a specific version.",
    whyCreated: "Every `nvm install`, `pyenv install`, `uv python install` or Gradle wrapper download adds a version; none are removed automatically.",
    keepWhen: "Keep versions your projects still use.",
  },
  "cache.xdg": {
    what: "The hidden ~/.cache folder used by command-line tools and Python/JavaScript libraries.",
    usedFor: "Speeding up tools like uv, pip, pre-commit, ruff, Puppeteer and many others.",
    whyCreated: "Cross-platform tools follow the Linux convention and write here instead of ~/Library/Caches.",
    keepWhen: "Everything here is recreated on demand. Entries whose tool is not installed are pure leftovers.",
  },
  "caches.workspace_storage.*": {
    what: "Per-project state that VS Code-based editors keep for every folder you ever opened: indexes, extension data, AI chat history.",
    usedFor: "Restoring editor state when you reopen that project.",
    whyCreated: "Created the first time you open a folder; never deleted, even after the folder is deleted or moved.",
    keepWhen: "Listed entries belong to folders that no longer exist. If you only moved a project, its state is simply rebuilt.",
  },
  "android.system_images": {
    what: "Android operating-system images that emulators boot from.",
    usedFor: "Running Android emulators.",
    whyCreated: "Downloaded when you create an emulator for a given Android version.",
    keepWhen: "Keep images your emulators use. Images built for the wrong CPU (x86 on Apple Silicon) can never run here.",
  },
  "home.stray_files": {
    what: "Files that ended up in your home folder by accident: database dumps, editor swap files, heap dumps, shell config backups, Windows recycle bins, empty folders.",
    usedFor: "Usually nothing.",
    whyCreated: "Programs started from the home folder write their output there; installers back up config files and never clean up.",
    keepWhen: "Check config backups and Vim swap files first — they can contain settings or unsaved text.",
  },
  "home.old_installers": {
    what: "Installer files and disk images (.dmg, .pkg, .iso, .ipsw…) older than two weeks.",
    usedFor: "Nothing once the app is installed.",
    whyCreated: "Downloaded to install something.",
    keepWhen: "Keep installers of software that is hard to download again.",
  },
  "home.dot_folders": {
    what: "Large hidden folders in your home folder whose tool is still installed (or unknown).",
    usedFor: "Settings, packages and caches of developer tools.",
    whyCreated: "Created by each tool.",
    keepWhen: "Check the last-modified date; use the tool's own clean command where possible.",
  },
  "background.startup_items": {
    what: "Launch agents, launch daemons and privileged helper tools whose app or program no longer exists.",
    usedFor: "Nothing — macOS tries to start them and fails, or they keep running for an app that is gone.",
    whyCreated: "Installed by apps to run in the background; dragging the app to the Trash does not remove them.",
    keepWhen: "Never needed once the app is gone.",
  },
  "background.extensions": {
    what: "System extensions (antivirus, VPN, virtual camera, network filters) and audio drivers whose app is no longer installed.",
    usedFor: "Nothing — but some keep running and can slow the Mac down (antivirus scanners in particular).",
    whyCreated: "Installed by apps that need deep system access.",
    keepWhen: "Keep an audio driver only if you use it on its own (e.g. a virtual audio device).",
  },
  "security.*": {
    what: "Security and privacy findings in your home folder — not about disk space.",
    usedFor: "—",
    whyCreated: "Usually by accident: a command run in the wrong folder, a key file saved to the Desktop.",
    keepWhen: "Read each item and fix what applies to you. Commands here only change permissions or remove Git metadata.",
  },
};

// Small monochrome folder-with-arrow icon (Mac System 1 aesthetic)
const FOLDER_ARROW_ICON =
  `<svg xmlns="http://www.w3.org/2000/svg" width="11" height="10" viewBox="0 0 11 10" aria-hidden="true">` +
  `<rect x="0" y="1" width="4" height="2" fill="currentColor"/>` +
  `<rect x="0" y="2" width="11" height="8" fill="currentColor"/>` +
  `<line x1="2" y1="6" x2="7.5" y2="6" stroke="#fff" stroke-width="1.5"/>` +
  `<polyline points="5.5,4.5 8,6 5.5,7.5" fill="none" stroke="#fff" stroke-width="1.5"/>` +
  `</svg>`;

// ── State ──────────────────────────────────────────────────────────────
let allDomains       = [];
let selectedCategory = null; // null = all
let scanSource       = null;
let watchSource      = null; // SSE connection for real-time folder changes
let scanTotal        = 0;
let pendingDomain    = null;

// ── Utility ────────────────────────────────────────────────────────────
function fmtBytes(b) {
  if (!b || b === 0) return "0 B";
  const units = ["B", "KB", "MB", "GB", "TB"];
  const i = Math.min(Math.floor(Math.log(b) / Math.log(1024)), units.length - 1);
  return (b / Math.pow(1024, i)).toFixed(1) + "\u00a0" + units[i];
}

function escHtml(str) {
  return String(str)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

/** Map a raw domain.category string to one of the CATEGORY_META keys. */
function domainGroup(domain) {
  const c = (domain.category || "").toLowerCase();
  if (["orphans", "temp", "app_data", "home", "background", "security",
       "toolchains", "dev_browsers"].includes(c))                 return c;
  if (["ios_dev", "simulator", "xcode"].includes(c))            return "ios_dev";
  if (["android"].includes(c))                                   return "android";
  if (["docker", "docker_data", "docker_images", "docker_containers",
       "docker_volumes", "docker_build_cache", "docker_logs",
       "docker_config", "container"].includes(c))               return "docker_data";
  if (["build_cache", "gradle", "flutter", "cocoapods",
       "swift_pm", "cargo", "go", "ruby", "maven"].includes(c)) return "build";
  if (["caches", "electron", "browser", "jetbrains"].includes(c)) return "caches";
  if (["system", "apfs", "spotlight", "logs"].includes(c))      return "system";
  if (["ai_models", "ollama"].includes(c))                      return "ai_models";
  if (["backups", "mobile_backup"].includes(c))                 return "backups";
  if (["node", "npm", "yarn", "pnpm"].includes(c))              return "node";
  if (["python", "pip", "venv"].includes(c))                    return "python";
  return "other";
}

// ── Category panel ─────────────────────────────────────────────────────
function counts(d) { return d.counts_toward_total !== false; }

function buildCategoryGroups() {
  const groups = {};
  for (const d of allDomains) {
    const g = domainGroup(d);
    if (!groups[g]) groups[g] = { bytes: 0, count: 0, items: 0 };
    if (counts(d)) groups[g].bytes += d.total_bytes;
    groups[g].count += 1;
    groups[g].items += (d.entries || []).length;
  }
  return groups;
}

function domainInfo(id) {
  if (DOMAIN_INFO[id]) return DOMAIN_INFO[id];
  const parts = id.split(".");
  while (parts.length > 1) {
    parts.pop();
    const key = parts.join(".") + ".*";
    if (DOMAIN_INFO[key]) return DOMAIN_INFO[key];
  }
  return null;
}

function renderCategories() {
  const list   = document.getElementById("category-list");
  const groups = buildCategoryGroups();
  list.innerHTML = "";

  // "All" row
  const allRow = makeEl("div", "cat-row" + (selectedCategory === null ? " selected" : ""));
  allRow.innerHTML = `<span>All</span><span class="cat-count">${fmtBytes(scanTotal)}</span>`;
  allRow.addEventListener("click", () => selectCategory(null));
  list.appendChild(allRow);

  const sorted = Object.entries(CATEGORY_META)
    .sort((a, b) => a[1].order - b[1].order);

  for (const [key, meta] of sorted) {
    if (!groups[key]) continue;
    const cls = "cat-row" + (selectedCategory === key ? " selected" : "") +
                (meta.highlight ? " highlight" : "") + (meta.issues ? " issues" : "");
    const row = makeEl("div", cls);
    const right = meta.issues
      ? `${groups[key].items}\u00a0item${groups[key].items !== 1 ? "s" : ""}`
      : fmtBytes(groups[key].bytes);
    row.innerHTML =
      `<span>${meta.highlight ? "\u25c6 " : ""}${escHtml(meta.label)}</span>` +
      `<span class="cat-count">${right}</span>`;
    row.addEventListener("click", () => selectCategory(key));
    list.appendChild(row);
  }
}

function selectCategory(key) {
  selectedCategory = key;
  renderCategories();
  renderDomains();
}

// ── Domain detail panel ────────────────────────────────────────────────
function renderDomains() {
  const list = document.getElementById("domain-list");
  list.innerHTML = "";

  let filtered = selectedCategory === null
    ? allDomains
    : allDomains.filter(d => domainGroup(d) === selectedCategory);

  filtered = [...filtered].sort((a, b) =>
    (counts(b) - counts(a)) || (b.total_bytes - a.total_bytes));

  if (selectedCategory === null && allDomains.length) {
    for (const callout of buildCallouts()) list.appendChild(callout);
  }

  if (filtered.length === 0) {
    const msg = makeEl("div", "");
    msg.id = "empty-state";
    msg.textContent = selectedCategory
      ? "No items in this category."
      : "Click Scan to begin analysis.";
    list.appendChild(msg);
    return;
  }

  for (const domain of filtered) {
    list.appendChild(buildDomainRow(domain));
  }
}

/** Highlighted summary boxes at the top of the "All" view. */
function buildCallouts() {
  const out = [];
  const orphans = allDomains.filter(d => domainGroup(d) === "orphans");
  if (orphans.length) {
    const bytes = orphans.reduce((s, d) => s + d.total_bytes, 0);
    const apps = orphans.filter(d => d.id !== "orphans.small").length;
    out.push(makeCallout(
      `\u25c6 Uninstalled apps left ${fmtBytes(bytes)} behind`,
      `${apps} app${apps !== 1 ? "s" : ""}/tool${apps !== 1 ? "s" : ""} you deleted still keep data in your Library. Click to review.`,
      "orphans"));
  }
  const issues = allDomains.filter(d => ["background", "security"].includes(domainGroup(d)));
  if (issues.length) {
    const n = issues.reduce((s, d) => s + (d.entries || []).length, 0);
    out.push(makeCallout(
      `! ${n} security / background finding${n !== 1 ? "s" : ""}`,
      issues.map(d => d.name).join(" \u00b7 "),
      domainGroup(issues[0])));
  }
  return out;
}

function makeCallout(title, text, category) {
  const box = makeEl("div", "callout");
  const t = makeEl("div", "callout-title");
  t.textContent = title;
  const d = makeEl("div", "callout-text");
  d.textContent = text;
  box.appendChild(t);
  box.appendChild(d);
  box.addEventListener("click", () => selectCategory(category));
  return box;
}

function buildDomainRow(domain) {
  const row = makeEl("div", "domain-row");
  row.dataset.id = domain.id;

  const badge  = SAFETY_LABELS[domain.safety]  ?? "?";
  const btitle = SAFETY_TITLES[domain.safety]  ?? "";

  // Header
  const header = makeEl("div", "domain-header");
  header.innerHTML =
    `<span class="expand-arrow">&#9654;</span>` +
    `<span class="domain-name">${escHtml(domain.name)}` +
      (domain.summary ? ` <span class="domain-summary">${escHtml(domain.summary)}</span>` : "") +
    `</span>` +
    `<span class="domain-size">${counts(domain) ? fmtBytes(domain.total_bytes) : ""}</span>` +
    `<span class="safety-badge ${escHtml(domain.safety)}" title="${escHtml(btitle)}">[${badge}]</span>`;

  const btnInfo = makeEl("button", "btn-info");
  btnInfo.textContent = "[i]";
  btnInfo.title = "About this category";
  btnInfo.addEventListener("click", (ev) => {
    ev.stopPropagation();
    showInfoPopup(domain.id, domain.name, domain.description, domain.safety);
  });
  header.appendChild(btnInfo);

  header.addEventListener("click", () => {
    row.classList.toggle("expanded");
    header.querySelector(".expand-arrow").innerHTML =
      row.classList.contains("expanded") ? "&#9660;" : "&#9654;";
  });

  // Entry list
  const entryList = makeEl("div", "entry-list");
  entryList.appendChild(buildEntries(domain));
  if (domain.cleanup_command) {
      entryList.appendChild(buildCleanupRow(domain));
  }

  row.appendChild(header);
  row.appendChild(entryList);
  return row;
}

function buildEntries(domain) {
  const frag = document.createDocumentFragment();

  if (!domain.entries || domain.entries.length === 0) {
    const row = makeEl("div", "entry-row");
    row.innerHTML = `<span class="entry-label">${escHtml(domain.description)}</span>`;
    frag.appendChild(row);
    return frag;
  }

  for (const e of domain.entries) {
    const row = makeEl("div", "entry-row" + (e.path ? " has-path" : ""));
    const lbl = makeEl("span", "entry-label");
    lbl.textContent = e.label;
    const sz = makeEl("span", "entry-size");
    sz.textContent = fmtBytes(e.bytes);
    row.appendChild(lbl);
    row.appendChild(sz);
    if (e.path) {
      const btn = makeEl("button", "btn-goto");
      btn.title = "Reveal in Finder";
      btn.innerHTML = FOLDER_ARROW_ICON;
      const p = e.path;
      btn.addEventListener("click", (ev) => {
        ev.stopPropagation();
        fetch("/api/open_finder?path=" + encodeURIComponent(p)).catch(() => {});
      });
      row.appendChild(btn);
      row.addEventListener("click", () => {
        fetch("/api/open_finder?path=" + encodeURIComponent(p)).catch(() => {});
      });
    }

    // Ollama models get an individual "Remove" button
    if (domain.id === "ollama.models" && e.label !== "Local models") {
      const btnRm = makeEl("button", "btn-rm-model");
      btnRm.textContent = "Remove";
      btnRm.title = `Delete ${e.label} from disk`;
      const modelName = e.label;
      const modelBytes = e.bytes;
      btnRm.addEventListener("click", async (ev) => {
        ev.stopPropagation();
        if (!confirm(`Remove model "${modelName}"?\n\nThis deletes the weights from disk. You can re-download with:\n  ollama pull ${modelName}`)) return;
        btnRm.disabled = true;
        btnRm.textContent = "Removing…";
        try {
          const r = await fetch("/api/ollama_rm", {
            method:  "POST",
            headers: { "Content-Type": "application/json" },
            body:    JSON.stringify({ model: modelName }),
          });
          const data = await r.json().catch(() => ({}));
          if (r.ok) {
            // Remove this entry from the in-memory domain and re-render
            const dom = allDomains.find(d => d.id === "ollama.models");
            if (dom) {
              dom.entries      = dom.entries.filter(x => x.label !== modelName);
              dom.total_bytes -= modelBytes || 0;
              scanTotal       -= modelBytes || 0;
            }
            renderCategories();
            renderDomains();
          } else {
            btnRm.disabled = false;
            btnRm.textContent = "Remove";
            alert(`Failed to remove model:\n${data.error || "unknown error"}`);
          }
        } catch (err) {
          btnRm.disabled = false;
          btnRm.textContent = "Remove";
          alert(`Error: ${err}`);
        }
      });
      row.appendChild(btnRm);
    }

    frag.appendChild(row);
    if (e.details) {
      const det = makeEl("div", "entry-details");
      det.textContent = e.details;
      frag.appendChild(det);
    }
  }
  return frag;
}

function buildCleanupRow(domain) {
  const cmd = domain.cleanup_command;
  const row = makeEl("div", "cleanup-row");

  const label = makeEl("span", "cleanup-label");
  label.textContent = "Cleanup:";

  const code = makeEl("code", "cleanup-cmd");
  code.title = cmd;
  const lines = cmd.split("\n").filter(l => l.trim());
  code.textContent = lines.length > 1 ? `${lines[0]}   (+${lines.length - 1} more)` : cmd;

  const btnCopy = makeEl("button", "btn-copy");
  btnCopy.textContent = "Copy";
  btnCopy.addEventListener("click", () => {
    navigator.clipboard.writeText(cmd).catch(() => {});
    btnCopy.textContent = "Copied";
    setTimeout(() => { btnCopy.textContent = "Copy"; }, 1500);
  });

  const btnRun = makeEl("button", "btn-run");
  btnRun.textContent = "Run…";
  btnRun.addEventListener("click", () => showCleanDialog(domain));

  row.appendChild(label);
  row.appendChild(code);
  row.appendChild(btnCopy);
  row.appendChild(btnRun);
  return row;
}

// ── Legend banner ─────────────────────────────────────────────────────
function toggleLegend() {
  document.getElementById("legend-banner").classList.toggle("hidden");
}

// ── Sudo password dialog ──────────────────────────────────────────
function showSudoDialog() {
  document.getElementById("sudo-input").value = "";
  document.getElementById("sudo-error").classList.add("hidden");
  document.getElementById("sudo-overlay").classList.remove("hidden");
  setTimeout(() => document.getElementById("sudo-input").focus(), 50);
}

function hideSudoDialog() {
  document.getElementById("sudo-overlay").classList.add("hidden");
}

async function submitSudoPassword() {
  const pw    = document.getElementById("sudo-input").value;
  const errEl = document.getElementById("sudo-error");
  errEl.classList.add("hidden");
  if (!pw) { errEl.classList.remove("hidden"); return; }

  try {
    const r = await fetch("/api/sudo_auth", {
      method:  "POST",
      headers: { "Content-Type": "application/json" },
      body:    JSON.stringify({ password: pw }),
    });
    if (r.ok) {
      hideSudoDialog();
      doStartScan();
    } else {
      errEl.classList.remove("hidden");
      document.getElementById("sudo-input").value = "";
      document.getElementById("sudo-input").focus();
    }
  } catch (_) {
    errEl.classList.remove("hidden");
  }
}

// ── Scan ───────────────────────────────────────────────────────────────
async function startScan() {
  document.getElementById("legend-banner").classList.add("hidden");
  try {
    const r = await fetch("/api/check_sudo");
    const d = await r.json();
    if (d.needs_password) { showSudoDialog(); return; }
  } catch (_) { /* proceed without sudo */ }
  doStartScan();
}

function doStartScan() {
  if (scanSource) { scanSource.close(); scanSource = null; }
  stopWatching();

  allDomains       = [];
  scanTotal        = 0;
  selectedCategory = null;

  const btnScan    = document.getElementById("btn-scan");
  const statusText = document.getElementById("status-text");
  const fill       = document.getElementById("progress-fill");
  const pct        = document.getElementById("progress-pct");

  btnScan.disabled = true;
  fill.style.width = "0%";
  pct.textContent  = "0%";
  statusText.textContent = "Scanning\u2026";

  renderCategories();
  renderDomains();

  scanSource = new EventSource("/api/scan");

  scanSource.onmessage = (evt) => {
    const data = JSON.parse(evt.data);

    if (data.done) {
      scanTotal = data.total_bytes;
      scanSource.close();
      scanSource       = null;
      btnScan.disabled = false;
      fill.style.width = "100%";
      pct.textContent  = "100%";
      const count = allDomains.length;
      statusText.textContent =
        `${count}\u00a0item${count !== 1 ? "s" : ""}\u00a0\u00a0\u00a0Total:\u00a0${fmtBytes(scanTotal)}`;
      renderCategories();
      renderDomains();
      startWatching();
      return;
    }

    // Scanner progress sentinel — update status text and progress bar
    if (data.scanning !== undefined) {
      statusText.textContent = `Scanning\u2026 [${data.scanning}]`;
      if (data.n) {
        const est = Math.min(99, Math.round((data.i / data.n) * 100));
        fill.style.width = est + "%";
        pct.textContent  = est + "%";
      }
      return;
    }

    allDomains.push(data);
    if (counts(data)) scanTotal += data.total_bytes;

    statusText.textContent = `Scanning\u2026 ${allDomains.length} item${allDomains.length !== 1 ? "s" : ""}`;
    renderCategories();
    renderDomains();
  };

  scanSource.onerror = () => {
    if (scanSource) { scanSource.close(); scanSource = null; }
    btnScan.disabled     = false;
    statusText.textContent = "Scan error — check terminal output.";
    fill.style.width     = "0%";
    pct.textContent      = "—";
  };
}

// ── Info popup ─────────────────────────────────────────────────────────
function showInfoPopup(domainId, domainName, description, safety) {
  const info = domainInfo(domainId);

  document.getElementById("info-popup-title").textContent = domainName;

  const body = document.getElementById("info-popup-body");
  body.innerHTML = "";

  if (info) {
    const fields = [
      { label: "This scan",     value: description },
      { label: "What is it?",   value: info.what },
      { label: "Used for",      value: info.usedFor },
      { label: "Why created",   value: info.whyCreated },
      { label: "When to keep",  value: info.keepWhen },
      { label: "Safety",        value: SAFETY_INFO_TEXT[safety] },
    ];
    for (const f of fields) {
      if (!f.value) continue;
      const row = makeEl("div", "info-row");
      const lbl = makeEl("span", "info-label");
      lbl.textContent = f.label;
      const val = makeEl("span", "info-value");
      val.textContent = f.value;
      row.appendChild(lbl);
      row.appendChild(val);
      body.appendChild(row);
    }
  } else {
    const desc = makeEl("div", "info-desc");
    desc.textContent = description || "No additional information available.";
    body.appendChild(desc);
  }

  document.getElementById("info-overlay").classList.remove("hidden");
}

function hideInfoPopup() {
  document.getElementById("info-overlay").classList.add("hidden");
}

// ── Alert dialog ───────────────────────────────────────────────────────
function showCleanDialog(domain) {
  pendingDomain = domain;
  const cmd = domain.cleanup_command || "(no cleanup command)";

  document.getElementById("dialog-domain-name").textContent = domain.name;
  document.getElementById("dialog-cmd-text").textContent = cmd;

  // Build entries list
  const entriesList = document.getElementById("dialog-entries-list");
  entriesList.innerHTML = "";
  const entries = domain.entries || [];
  const PAGE = 12;
  let shown = 0;

  function addDialogEntries(upTo) {
    const end = Math.min(upTo, entries.length);
    for (let i = shown; i < end; i++) {
      const e = entries[i];
      const row = makeEl("div", "dialog-entry-row" + (e.path ? " has-path" : ""));
      const lbl = makeEl("span", "dialog-entry-label");
      lbl.textContent = e.label;
      const sz = makeEl("span", "dialog-entry-size");
      sz.textContent = fmtBytes(e.bytes);
      row.appendChild(lbl);
      row.appendChild(sz);
      if (e.path) {
        const btn = makeEl("button", "btn-goto");
        btn.title = "Reveal in Finder";
        btn.innerHTML = FOLDER_ARROW_ICON;
        const p = e.path;
        btn.addEventListener("click", (ev) => {
          ev.stopPropagation();
          fetch("/api/open_finder?path=" + encodeURIComponent(p)).catch(() => {});
        });
        row.appendChild(btn);
        row.addEventListener("click", () => {
          fetch("/api/open_finder?path=" + encodeURIComponent(p)).catch(() => {});
        });
      }
      entriesList.appendChild(row);
    }
    shown = end;
    const existingMore = entriesList.querySelector(".dialog-load-more");
    if (existingMore) existingMore.remove();
    if (shown < entries.length) {
      const more = makeEl("button", "dialog-load-more");
      more.textContent = `Load ${Math.min(PAGE, entries.length - shown)} more\u2026`;
      more.addEventListener("click", () => addDialogEntries(shown + PAGE));
      entriesList.appendChild(more);
    }
  }
  addDialogEntries(PAGE);

  // Impact text
  const impact = domain.cleanup_impact || SAFETY_IMPACT_TEXT[domain.safety] || "";
  document.getElementById("dialog-impact-text").textContent = impact;

  // Collapse details on open
  document.getElementById("dialog-details-panel").classList.add("hidden");
  document.getElementById("dialog-details-toggle").innerHTML = "\u25b6 Details";

  document.getElementById("alert-overlay").classList.remove("hidden");
}

function toggleDetails() {
  const panel  = document.getElementById("dialog-details-panel");
  const toggle = document.getElementById("dialog-details-toggle");
  if (panel.classList.contains("hidden")) {
    panel.classList.remove("hidden");
    toggle.innerHTML = "\u25bc Details";
  } else {
    panel.classList.add("hidden");
    toggle.innerHTML = "\u25b6 Details";
  }
}


function hideCleanDialog() {
  pendingDomain = null;
  document.getElementById("alert-overlay").classList.add("hidden");
}

function confirmClean() {
  if (pendingDomain && pendingDomain.cleanup_command) {
    navigator.clipboard.writeText(pendingDomain.cleanup_command).catch(() => {});
  }
  hideCleanDialog();
}

// ── Docker startup notice ─────────────────────────────────────────────
function hideDockerNotice() {
  document.getElementById("docker-notice-overlay").classList.add("hidden");
}

// ── Menu bar (no-op — menu removed; pywebview provides native chrome) ──
function setupMenuBar() {}

// ── Real-time folder watching ──────────────────────────────────────────
function startWatching() {
  if (watchSource) { watchSource.close(); watchSource = null; }
  watchSource = new EventSource("/api/watch");
  watchSource.onmessage = (evt) => {
    const data = JSON.parse(evt.data);
    if (data.type === "change") {
      showChangeBanner();
    }
  };
  watchSource.onerror = () => {
    // Silently ignore watch errors — non-critical feature
    if (watchSource) { watchSource.close(); watchSource = null; }
  };
}

function stopWatching() {
  if (watchSource) { watchSource.close(); watchSource = null; }
  hideChangeBanner();
}

function showChangeBanner() {
  document.getElementById("change-banner").classList.remove("hidden");
}

function hideChangeBanner() {
  document.getElementById("change-banner").classList.add("hidden");
}


// ── Helpers ────────────────────────────────────────────────────────────
function makeEl(tag, className) {
  const el = document.createElement(tag);
  if (className) el.className = className;
  return el;
}

// ── Init ───────────────────────────────────────────────────────────────
document.addEventListener("DOMContentLoaded", () => {
  setupMenuBar();

  // Scan
  document.getElementById("btn-scan").addEventListener("click", startScan);

  // Legend
  document.getElementById("btn-legend").addEventListener("click", toggleLegend);

  // Docker notice
  document.getElementById("docker-notice-ok").addEventListener("click", hideDockerNotice);
  document.getElementById("docker-notice-overlay").addEventListener("click", (e) => {
    if (e.target === e.currentTarget) hideDockerNotice();
  });

  // Change notification banner
  document.getElementById("btn-rescan-change").addEventListener("click", () => {
    hideChangeBanner();
    startScan();
  });
  document.getElementById("btn-change-dismiss").addEventListener("click", hideChangeBanner);

  // Sudo dialog
  document.getElementById("sudo-confirm").addEventListener("click", submitSudoPassword);
  document.getElementById("sudo-skip").addEventListener("click", () => { hideSudoDialog(); doStartScan(); });
  document.getElementById("sudo-input").addEventListener("keydown", (e) => {
    if (e.key === "Enter")  submitSudoPassword();
    if (e.key === "Escape") hideSudoDialog();
  });

  // Clean dialog
  document.getElementById("dialog-cancel").addEventListener("click", hideCleanDialog);
  document.getElementById("dialog-confirm").addEventListener("click", confirmClean);
  document.getElementById("dialog-details-toggle").addEventListener("click", toggleDetails);
  document.getElementById("dialog-copy-cmd").addEventListener("click", () => {
    if (pendingDomain && pendingDomain.cleanup_command) {
      navigator.clipboard.writeText(pendingDomain.cleanup_command).catch(() => {});
      const btn = document.getElementById("dialog-copy-cmd");
      const orig = btn.textContent;
      btn.textContent = "Copied!";
      setTimeout(() => { btn.textContent = orig; }, 1500);
    }
  });

  // Keyboard: Cmd+R / Ctrl+R → rescan
  document.addEventListener("keydown", (e) => {
    if ((e.metaKey || e.ctrlKey) && e.key === "r") {
      e.preventDefault();
      startScan();
    }
    if (e.key === "Escape") {
      hideDockerNotice();
      hideSudoDialog();
      hideCleanDialog();
      document.getElementById("legend-banner").classList.add("hidden");
    }
    if (e.key === "Enter" &&
        !document.getElementById("docker-notice-overlay").classList.contains("hidden")) {
      hideDockerNotice();
    }
    if (e.key === "Enter" &&
        !document.getElementById("alert-overlay").classList.contains("hidden")) {
      confirmClean();
    }
  });

  // Click outside dialog closes it
  document.getElementById("alert-overlay").addEventListener("click", (e) => {
    if (e.target === e.currentTarget) hideCleanDialog();
  });

  // Click anywhere outside legend banner closes it
  document.addEventListener("click", (e) => {
    const banner = document.getElementById("legend-banner");
    const btn    = document.getElementById("btn-legend");
    if (!banner.classList.contains("hidden") &&
        !banner.contains(e.target) && e.target !== btn) {
      banner.classList.add("hidden");
    }
  });

  renderCategories();
  renderDomains();
});
