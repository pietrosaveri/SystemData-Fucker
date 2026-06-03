#!/usr/bin/env bash
# ─────────────────────────────────────────────────────────────────────────────
# build_app.sh  —  Creates a lightweight macOS .app launcher for SystemDataFinder
#
# The .app bundle is just a shell-script wrapper; all real code lives here in
# the project directory. The bundle itself is only a few KB.
#
# Usage:
#   chmod +x build_app.sh
#   ./build_app.sh             # creates SystemDataFinder.app
#   ./build_app.sh --dmg       # also wraps it in a .dmg
# ─────────────────────────────────────────────────────────────────────────────
set -euo pipefail

APP_NAME="SystemDataFucker"
DISPLAY_NAME="System Data Fucker"
BUNDLE_ID="com.local.systemdatafucker"
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
APP_BUNDLE="$SCRIPT_DIR/$APP_NAME.app"
USE_CUSTOM_ICON=false
APPLE_ICON_SRC="$SCRIPT_DIR/Icon02.png"
MAKE_DMG=false

for arg in "$@"; do
  [[ "$arg" == "--dmg" ]] && MAKE_DMG=true
done

# ── 1. Clean previous build ───────────────────────────────────────────────────
rm -rf "$APP_BUNDLE"

# ── 2. Bundle skeleton ────────────────────────────────────────────────────────
mkdir -p "$APP_BUNDLE/Contents/MacOS"
mkdir -p "$APP_BUNDLE/Contents/Resources"

# ── 3. Launcher script ────────────────────────────────────────────────────────
LAUNCHER="$APP_BUNDLE/Contents/MacOS/$APP_NAME"

cat > "$LAUNCHER" << 'LAUNCHER_SCRIPT'
#!/usr/bin/env bash
# Resolve path even when the .app is a symlink or was moved
SELF="$(cd "$(dirname "$0")" && pwd -P)"
# Project root is four levels up from BuildApp/.app/Contents/MacOS
PROJECT="$(cd "$SELF/../../../.." && pwd -P)"

cd "$PROJECT"

# Pick the Python interpreter (prefer the project venv)
if   [[ -f "$PROJECT/venv/bin/python3"  ]]; then PYTHON="$PROJECT/venv/bin/python3"
elif [[ -f "$PROJECT/.venv/bin/python3" ]]; then PYTHON="$PROJECT/.venv/bin/python3"
else PYTHON="$(command -v python3 || true)"
fi

if [[ -z "$PYTHON" ]]; then
    osascript -e 'display alert "Python 3 not found" message "Install Python 3 and run:\n  pip3 install -r requirements.txt"'
    exit 1
fi

exec "$PYTHON" "$PROJECT/main.py"
LAUNCHER_SCRIPT

chmod +x "$LAUNCHER"

# ── 4. Info.plist ─────────────────────────────────────────────────────────────
cat > "$APP_BUNDLE/Contents/Info.plist" << PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN"
  "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>CFBundleIdentifier</key>      <string>${BUNDLE_ID}</string>
    <key>CFBundleName</key>            <string>${APP_NAME}</string>
    <key>CFBundleDisplayName</key>     <string>${DISPLAY_NAME}</string>
    <key>CFBundleExecutable</key>      <string>${APP_NAME}</string>
    <key>CFBundleIconFile</key>        <string>app_icon</string>
    <key>CFBundleVersion</key>         <string>1.0</string>
    <key>CFBundleShortVersionString</key> <string>1.0</string>
    <key>CFBundlePackageType</key>     <string>APPL</string>
    <key>NSHighResolutionCapable</key> <true/>
    <key>LSMinimumSystemVersion</key>  <string>12.0</string>
</dict>
</plist>
PLIST

# ── 5. Icon ───────────────────────────────────────────────────────────────────
ICON_DST="$APP_BUNDLE/Contents/Resources/app_icon.icns"

if $USE_CUSTOM_ICON; then
    if python3 "$SCRIPT_DIR/make_icon.py" "$ICON_DST" 2>/dev/null; then
        echo "  ✓ Custom icon generated from logo.png"
    else
        echo "  ⚠  Custom icon generation failed (install Pillow: pip3 install pillow)"
    fi
else
    if [[ ! -f "$APPLE_ICON_SRC" ]]; then
        echo "  ⚠  Apple icon source not found: $APPLE_ICON_SRC"
    else
        tmp_icon_dir="$(mktemp -d)"
        iconset="$tmp_icon_dir/app_icon.iconset"
        mkdir -p "$iconset"

        for s in 16 32 128 256 512; do
            sips -z "$s" "$s" "$APPLE_ICON_SRC" --out "$iconset/icon_${s}x${s}.png" >/dev/null
            sips -z "$((s * 2))" "$((s * 2))" "$APPLE_ICON_SRC" --out "$iconset/icon_${s}x${s}@2x.png" >/dev/null
        done

        if iconutil -c icns "$iconset" -o "$ICON_DST"; then
            echo "  ✓ Apple icon generated from Icon02.png"
        else
            echo "  ⚠  Failed to convert Icon02.png to .icns"
        fi

        rm -rf "$tmp_icon_dir"
    fi
fi

# ── 6. Optional .dmg ─────────────────────────────────────────────────────────
if $MAKE_DMG; then
    DMG_PATH="$SCRIPT_DIR/$APP_NAME.dmg"
    rm -f "$DMG_PATH"
    echo "  Building .dmg…"
    hdiutil create \
        -volname "$DISPLAY_NAME" \
        -srcfolder "$APP_BUNDLE" \
        -ov -format UDZO \
        "$DMG_PATH" > /dev/null
    echo "  ✓ DMG → $DMG_PATH"
fi

# ── Done ──────────────────────────────────────────────────────────────────────
echo ""
echo "✓  $APP_NAME.app is ready."
echo ""
echo "   Open now:    open '$APP_BUNDLE'"
echo "   Install:     cp -r '$APP_BUNDLE' /Applications/"
echo "   Make .dmg:   ./build_app.sh --dmg"
