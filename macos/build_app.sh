#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
APP_DIR="${REPO_ROOT}/build/MiniToo Hub.app"
CONTENTS_DIR="${APP_DIR}/Contents"
MACOS_DIR="${CONTENTS_DIR}/MacOS"
SRC="${SCRIPT_DIR}/MiniTooMenuBar.swift"
BIN="${MACOS_DIR}/MiniTooHub"

echo "Building MiniToo Hub.app..."
rm -rf "${APP_DIR}"
mkdir -p "${MACOS_DIR}"

cat > "${CONTENTS_DIR}/Info.plist" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>CFBundleDevelopmentRegion</key>
    <string>zh_CN</string>
    <key>CFBundleDisplayName</key>
    <string>MiniToo Hub</string>
    <key>CFBundleExecutable</key>
    <string>MiniTooHub</string>
    <key>CFBundleIdentifier</key>
    <string>local.minitoo.hub.menubar</string>
    <key>CFBundleInfoDictionaryVersion</key>
    <string>6.0</string>
    <key>CFBundleName</key>
    <string>MiniToo Hub</string>
    <key>CFBundlePackageType</key>
    <string>APPL</string>
    <key>CFBundleShortVersionString</key>
    <string>1.0.0</string>
    <key>CFBundleVersion</key>
    <string>1</string>
    <key>LSMinimumSystemVersion</key>
    <string>13.0</string>
    <key>LSUIElement</key>
    <true/>
    <key>MiniTooHubProjectDir</key>
    <string>${REPO_ROOT}</string>
    <key>NSAppTransportSecurity</key>
    <dict>
        <key>NSAllowsLocalNetworking</key>
        <true/>
    </dict>
    <key>NSBluetoothAlwaysUsageDescription</key>
    <string>MiniToo Hub needs Bluetooth access to connect to your Divoom MiniToo display.</string>
    <key>NSLocalNetworkUsageDescription</key>
    <string>MiniToo Hub communicates with its local control server on 127.0.0.1:8765.</string>
</dict>
</plist>
PLIST

swiftc -O \
    -framework AppKit \
    -framework Foundation \
    "${SRC}" \
    -o "${BIN}"

chmod +x "${BIN}"

codesign --force --sign - "${APP_DIR}"
codesign --verify --verbose=1 "${APP_DIR}"

echo "Built and signed: ${APP_DIR}"
