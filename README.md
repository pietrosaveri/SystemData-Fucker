# System Data Finder

A local macOS disk-usage analysis tool that turns the mysterious "System Data"
block into a fully visible, structured breakdown — styled after the original
Macintosh System 1.0 (1984) UI.

## Requirements

- macOS 12+
- Python 3.11+
- Flask (`pip install flask`)

## Run

```bash
pip install flask
python3 main.py
```

The browser opens automatically at `http://localhost:7681`.  
Press **Cmd+R** inside the app to rescan.

## What it scans

| Category | What's included |
|---|---|
| iOS Dev | Xcode DerivedData, Archives, Device Support, Doc Cache |
| Simulator | CoreSimulator runtimes and device images |
| Android | Android SDK, AVD images, Android Studio versions |
| Docker | Images, containers, volumes, build cache, logs, config/state |
| Build | Gradle, Flutter/pub, CocoaPods, SwiftPM, Cargo, Go, Maven, Ruby |
| Caches | ~/Library/Caches, Electron apps, JetBrains |
| System | APFS snapshots, Spotlight index |
| AI Models | Ollama local model weights |
| Node.js | npm cache, node_modules, yarn, pnpm |
| Python | pip cache, venv/.venv directories |
| Homebrew | Download cache, Cellar |
| Backups | iOS MobileSync device backups |
| Logs | DiagnosticReports, ~/Library/Logs |

## Safety tags

- **[R]** Regenerable — recreated automatically on next use
- **[S]** Safe to delete — no rebuild needed
- **[!]** System critical — do not delete without understanding the impact

## Notes

- No data leaves your machine. No network calls except `localhost`.
- Commands shown under each domain are informational. Use "Copy" or "Run…"
  to execute them in your terminal.
- `sudo` commands in the APFS scanner will only run if you approve the
  macOS authentication dialog.
