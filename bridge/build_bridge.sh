#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
swiftc -O "${SCRIPT_DIR}/DivoomBridge.swift" -framework IOBluetooth -o "${SCRIPT_DIR}/divoom-bridge"
chmod +x "${SCRIPT_DIR}/divoom-bridge"
echo "Built: ${SCRIPT_DIR}/divoom-bridge"
