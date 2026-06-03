# THIS ARE ALL THE COMMANDS I MANUALLY RAN BEFORE BUILDING THIS APP AS REFERENCE OF WAHT THE APP DOES!

### SYSTEM DATA DECONSTRUCTION ENGINE (under-the-hood spec)

## 1. FILESYSTEM SCAN BASE LAYER

### Core disk usage discovery

```bash
sudo du -xhd 1 /System/Volumes/Data
sudo du -xhd 1 ~
```

Deep dive:

```bash
sudo du -xhd 1 /System/Volumes/Data | sort -h
sudo du -xhd 2 /System/Volumes/Data | sort -h | tail -n 50
```

Alternative faster indexing:

```bash
sudo find /System/Volumes/Data -xdev -type f -size +1G -print
```

---

# 🔦 2. SPOTLIGHT INDEX

### Check size

```bash
sudo du -hs /System/Volumes/Data/.Spotlight-V100
```

Spotlight indexes can grow to 5–10 GB on large volumes. It rebuilds automatically after deletion, so removal is safe if you need a quick recovery of space.

### Rebuild (forces re-index from scratch)

```bash
sudo mdutil -E /
```

### Disable indexing entirely (aggressive)

```bash
sudo mdutil -a -i off
```

---

# 🍎 3. APFS SNAPSHOTS (TIME MACHINE + OS UPDATE BLOBS)

### Detect snapshots

```bash
tmutil listlocalsnapshots /
diskutil apfs listSnapshots /
```

### Inspect APFS volumes

```bash
diskutil apfs list
```

### Identify update-locking snapshots

Look for:

* `com.apple.os.update-*`
* non-purgeable snapshots

### Thin snapshots

```bash
sudo tmutil thinlocalsnapshots / 999999999999 4
```

---

# 🍎 4. IOS / XCODE / SIMULATOR SYSTEM

## 4.1 Simulator runtimes (global disk images)

```bash
xcrun simctl runtime list
```

Location:

```bash
~/Library/Developer/CoreSimulator/
```

Check size:

```bash
du -sh ~/Library/Developer/CoreSimulator
```

### Targeted runtime removal (keep only what you need)

```bash
# Delete all runtimes for simulators not currently in use
xcrun simctl delete unavailable

# Then remove runtimes by identifier
xcrun simctl runtime delete <runtime-identifier>

# Example: remove iOS 16.4
xcrun simctl runtime delete "iOS 16.4"
```

After deleting runtimes, run `xcrun simctl delete unavailable` again to clean up orphaned devices.

---

## 4.2 Simulator devices + per-device storage

List:

```bash
xcrun simctl list devices
```

Delete all simulators (they are recreated on demand):

```bash
xcrun simctl delete all
```

Deep inspection:

```bash
du -sh ~/Library/Developer/CoreSimulator/Devices/*
```

---

## 4.3 Identify per-simulator disk blowups

Key files:

* `userdata-qemu.img.qcow2`
* `Snapshots/`
* `data/`
* `Caches/`

Scan:

```bash
find ~/Library/Developer/CoreSimulator -type f -size +500M
```

---

## 4.4 DeviceSupport (Xcode iOS debug symbols)

```bash
du -sh ~/Library/Developer/Xcode/iOS\ DeviceSupport
du -sh ~/Library/Developer/Xcode/iOS\ DeviceSupport/*
```

Safe pruning rule: keep only the latest iOS version you actively debug on.

```bash
# Example: remove everything except 18.x
ls ~/Library/Developer/Xcode/iOS\ DeviceSupport
rm -rf ~/Library/Developer/Xcode/iOS\ DeviceSupport/16.*
rm -rf ~/Library/Developer/Xcode/iOS\ DeviceSupport/17.*
```

---

## 4.5 DerivedData (build cache)

```bash
du -sh ~/Library/Developer/Xcode/DerivedData
```

Cleanup:

```bash
rm -rf ~/Library/Developer/Xcode/DerivedData/*
```

---

## 4.6 Xcode Archives

```bash
du -sh ~/Library/Developer/Xcode/Archives
du -sh ~/Library/Developer/Xcode/Archives/*
```

Archives are `.xcarchive` bundles generated when you build for distribution. Safe to delete old ones if you no longer need to re-export them. They cannot be regenerated from source without rebuilding.

```bash
# List by date before deleting
ls -lht ~/Library/Developer/Xcode/Archives/
```

---

## 4.7 Xcode DocumentationCache

```bash
du -sh ~/Library/Developer/Xcode/DocumentationCache
du -sh ~/Library/Developer/Xcode/DocumentationIndex
```

Safe to delete entirely — Xcode rebuilds it on next launch:

```bash
rm -rf ~/Library/Developer/Xcode/DocumentationCache
rm -rf ~/Library/Developer/Xcode/DocumentationIndex
```

---

# 🤖 5. ANDROID SDK + FLUTTER ECOSYSTEM

## 5.1 SDK root analysis

```bash
du -sh ~/Library/Android/sdk
du -sh ~/Library/Android/sdk/*
```

Key directories:

* system-images (emulators)
* ndk (native builds)
* platforms (API levels)
* emulator (AVD engine)
* build-tools

---

## 5.2 System images (major disk source)

```bash
du -sh ~/Library/Android/sdk/system-images
find ~/Library/Android/sdk/system-images -maxdepth 3 -type d
```

Remove unused API levels:

```bash
rm -rf ~/Library/Android/sdk/system-images/android-29
```

---

## 5.3 AVD (Android Virtual Devices)

List:

```bash
ls ~/.android/avd
```

Inspect:

```bash
du -sh ~/.android/avd/*
du -sh ~/.android/avd/*.avd/*
```

Find biggest components:

```bash
find ~/.android/avd -type f -size +1G
```

Key offenders:

* `userdata-qemu.img.qcow2` — grows unboundedly as the emulator is used
* `snapshots/` — emulator quick-boot state (safe to delete)
* `cache.img` / `encryptionkey.img`

---

## 5.4 Emulator state cleanup

Reset snapshots only (emulator still works, just loses quick-boot state):

```bash
rm -rf ~/.android/avd/*/snapshots
```

Reset qcow2 overlay (emulator userdata reverts to factory state):

```bash
rm -f ~/.android/avd/*.avd/*.qcow2
```

Full AVD delete:

```bash
rm -rf ~/.android/avd/*
```

---

## 5.5 Android Studio application support

```bash
du -sh ~/Library/Application\ Support/Google/AndroidStudio*
```

Old versions accumulate here when you upgrade Android Studio. Safe to delete directories for versions you no longer use:

```bash
rm -rf ~/Library/Application\ Support/Google/AndroidStudio2024.1
```

---

## 5.6 NDK detection

```bash
du -sh ~/Library/Android/sdk/ndk/*
```

Safe removal of unused NDK versions (keep only what your projects pin in `build.gradle`):

```bash
rm -rf ~/Library/Android/sdk/ndk/<version>
```

---

## 5.7 Gradle cache (build dependency explosion)

```bash
du -sh ~/.gradle
du -sh ~/.gradle/caches
```

Cleanup:

```bash
rm -rf ~/.gradle/caches
rm -rf ~/.gradle/daemon
```

---

## 5.8 Flutter-specific artifacts

```bash
flutter pub cache repair
du -sh ~/.pub-cache
```

Optional cleanup:

```bash
rm -rf ~/.pub-cache
```

---

# 🐳 6. DOCKER DISK SYSTEM

## 6.1 Full usage report

```bash
docker system df
docker system df -v
```

## 6.2 Cleanup commands

```bash
docker system prune -a        # images, containers, networks
docker builder prune -a       # build cache (can be 20+ GB)
docker volume prune           # unused volumes
```

## 6.3 Deep inspection

```bash
du -sh ~/Library/Containers/com.docker.docker
```

---

# 🦙 7. OLLAMA / LOCAL LLM MODELS

## 7.1 List installed models

```bash
ollama list
```

Cloud-backed models (SIZE shows `-`) occupy no local disk. Local models show their size.

## 7.2 Check storage location

```bash
du -sh ~/.ollama
du -sh ~/.ollama/models
```

## 7.3 Remove specific models

```bash
ollama rm <model-name>:<tag>

# Examples
ollama rm qwen3.5:latest
ollama rm gemma3:1b
```

## 7.4 Remove all local (non-cloud) models at once

```bash
ollama list | awk 'NR>1 && $2 != "-" {print $1}' | xargs -I{} ollama rm {}
```

---

# 🐍 8. PYTHON ENVIRONMENT EXPLOSION (.venv + caches)

## 8.1 Find virtual environments

```bash
find ~ -name "venv" -o -name ".venv"
```

## 8.2 Size inspection

```bash
du -sh ~/.venv*
du -sh ~/projects/*/.venv
```

## 8.3 Pip cache

```bash
du -sh ~/Library/Caches/pip
du -sh ~/.cache/pip
```

Cleanup:

```bash
pip cache purge
```

---

# 🍺 9. HOMEBREW

```bash
du -sh $(brew --cache)
du -sh $(brew --cellar)
brew list --formula | wc -l
brew list --cask | wc -l
```

---

# 📦 10. NODE.JS / NPM

## 10.1 npm cache

```bash
du -sh ~/.npm
```

## 10.2 node_modules scattered across projects

```bash
find ~ -name "node_modules" -type d -prune 2>/dev/null | xargs du -sh 2>/dev/null | sort -h
```

## 10.3 npx cache

```bash
du -sh ~/.npm/_npx
```

---

# 🧶 11. YARN / PNPM

## 11.1 Yarn classic

```bash
du -sh ~/.yarn/cache
```

## 11.2 Yarn Berry (v2+)

```bash
du -sh ~/.yarn/berry/cache
```

## 11.3 pnpm store

```bash
du -sh ~/.pnpm-store
du -sh ~/Library/pnpm/store
```

---

# 📱 12. IOS DEVICE BACKUPS

Backups created by Finder (macOS 10.15+) or iTunes. Each backup can be 10–50 GB.

```bash
du -sh ~/Library/Application\ Support/MobileSync/Backup
du -sh ~/Library/Application\ Support/MobileSync/Backup/* 2>/dev/null | sort -h
```

---

# 🍫 13. COCOAPODS

```bash
du -sh ~/Library/Caches/CocoaPods
du -sh ~/.cocoapods
```

---

# 📦 14. SWIFT PACKAGE MANAGER

```bash
du -sh ~/Library/Caches/org.swift.swiftpm
du -sh ~/Library/org.swift.swiftpm
```

---

# 🧠 15. JETBRAINS IDE CACHES

Covers IntelliJ IDEA, AppCode, Fleet, GoLand, RubyMine, etc.

```bash
du -sh ~/Library/Caches/JetBrains
du -sh ~/Library/Caches/JetBrains/*
du -sh ~/Library/Application\ Support/JetBrains
```

---

# 🦀 16. RUST / CARGO

```bash
du -sh ~/.cargo/registry
du -sh ~/.cargo/git
du -sh ~/.cargo
```

---

# 🐹 17. GO MODULE CACHE

```bash
du -sh ~/go/pkg/mod
du -sh ~/go
```

---

# 💎 18. RUBY / RUBYGEMS

```bash
du -sh ~/.gem
gem list | wc -l
```

---

# ☕ 19. MAVEN

```bash
du -sh ~/.m2/repository
du -sh ~/.m2
```

---

# 🔬 20. MACOS DIAGNOSTICS & LOGS

```bash
sudo du -sh /var/db/diagnostics 2>/dev/null
du -sh ~/Library/Logs/DiagnosticReports
du -sh ~/Library/Logs
sudo du -sh /private/var/folders
```

---

# ⚡ 21. ELECTRON APP CACHES

Slack, Discord, VS Code, Notion, and similar Electron apps store large caches here:

```bash
du -sh ~/Library/Application\ Support/*/Cache 2>/dev/null | sort -h | tail -20
du -sh ~/Library/Application\ Support/Slack
du -sh ~/Library/Application\ Support/discord
du -sh ~/Library/Application\ Support/Code
```

---

# 🌐 22. BROWSER CACHES

```bash
du -sh ~/Library/Caches/com.google.Chrome
du -sh ~/Library/Caches/com.apple.Safari
du -sh ~/Library/Safari
du -sh ~/Library/Caches/Firefox
du -sh ~/Library/Application\ Support/Firefox/Profiles
```

---

# 🧠 23. MACOS SYSTEM DATA CLASSIFICATION LOGIC

System Data = union of:

### A. Developer caches

* DerivedData
* Gradle cache
* Xcode Archives
* Xcode DocumentationCache
* Flutter pub cache
* CocoaPods cache
* Swift Package Manager cache

### B. Virtual machines

* Android AVD images
* iOS simulators
* CoreSimulator disks

### C. Container systems

* Docker images/layers
* build cache

### D. OS snapshots

* APFS snapshots
* system update snapshots
* Spotlight index

### E. Local AI models

* Ollama model blobs (`~/.ollama/models`)

### F. Hidden app caches

* `~/Library/Caches/*`
* `~/Library/Application Support/*` (old IDE versions)

### G. Node / frontend ecosystem

* npm cache
* node_modules directories
* Yarn / pnpm stores

### H. Other language build caches

* Cargo registry (Rust)
* Go module cache
* Ruby gems
* Maven local repository
* Homebrew downloads & cellar

### I. Device backups & diagnostics

* iOS device backups (MobileSync)
* macOS diagnostic logs

### J. Electron & browser caches

* Electron app caches (Slack, Discord, VS Code…)
* Chrome, Safari, Firefox caches

---

# 🔍 24. GLOBAL "FIND BIGGEST BLOCKS" ENGINE

Core discovery command:

```bash
sudo du -xhd 1 /System/Volumes/Data 2>/dev/null | sort -h
```

Deep drill:

```bash
sudo du -xhd 2 /System/Volumes/Data | sort -h | tail -n 100
```

Binary "big file hunter":

```bash
sudo find /System/Volumes/Data -type f -size +1G -exec ls -lh {} \; | sort -k5 -h
```

---

# 🧾 25. FINAL CLASSIFICATION HEURISTIC (what the app would do)

Every file is classified by path rules:

| Path | Category |
|---|---|
| `~/.android` | Android SDK state |
| `~/Library/Developer/CoreSimulator` | iOS simulator |
| `~/Library/Developer/Xcode/DerivedData` | Xcode build cache |
| `~/Library/Developer/Xcode/Archives` | Xcode distribution archives |
| `~/Library/Developer/Xcode/DocumentationCache` | Xcode doc cache |
| `~/Library/Developer/Xcode/iOS DeviceSupport` | iOS debug symbols |
| `~/.gradle` | Java build cache |
| `~/.docker` | container system |
| `~/.pub-cache` | Flutter/Dart |
| `~/Library/Caches` | app cache |
| `/Library/Developer` | toolchains |
| `~/.ollama` | local LLM models |
| `/System/Volumes/Data/.Spotlight-V100` | Spotlight index |
| `~/Library/Application Support/Google` | Android Studio versions |
| `$(brew --cache)` | Homebrew download cache |
| `$(brew --cellar)` | Homebrew installed formulae |
| `~/.npm` | npm cache |
| `**/node_modules` | Node.js project deps |
| `~/.yarn/cache` | Yarn cache |
| `~/.pnpm-store` | pnpm content store |
| `~/Library/Application Support/MobileSync/Backup` | iOS device backups |
| `~/Library/Caches/CocoaPods` | CocoaPods cache |
| `~/.cocoapods` | CocoaPods specs |
| `~/Library/Caches/org.swift.swiftpm` | Swift PM cache |
| `~/Library/Caches/JetBrains` | JetBrains IDE caches |
| `~/Library/Application Support/JetBrains` | JetBrains IDE state |
| `~/.cargo` | Rust/Cargo registry & deps |
| `~/go/pkg/mod` | Go module cache |
| `~/.gem` | Ruby gems |
| `~/.m2/repository` | Maven local repository |
| `/var/db/diagnostics` | macOS unified logs |
| `~/Library/Logs/DiagnosticReports` | crash & diagnostic reports |
| `~/Library/Application Support/*/Cache` | Electron app caches |
| `~/Library/Caches/com.google.Chrome` | Chrome cache |
| `~/Library/Caches/com.apple.Safari` | Safari cache |
| `~/Library/Caches/Firefox` | Firefox cache |