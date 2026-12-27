# Divoom MiniToo Hub (macOS)

An all-in-one **100% local, zero-cloud** macOS control suite for the **Divoom MiniToo** pixel display speaker — combining a native `IOBluetooth` RFCOMM bridge, a complete 24-feature Python SDK, a retro-hardware Web Control Center, a live Mac telemetry dashboard, an AI coding-assistant companion, a CLI, and a native macOS MenuBar app.

> 专为 **Divoom MiniToo** 打造的 macOS 全本地（零云端依赖）桌面控制中心：集成 `IOBluetooth` 蓝牙桥接、覆盖 24 项协议的 Python SDK、复古硬件风 Web 控制台、Mac 实时副屏仪表盘、AI 编程伴侣状态机、命令行 CLI 与原生菜单栏常驻 App。

---

## Features / 功能总览

### Visual & Display / 视觉与屏显
- **Live Image / GIF / Video Streaming (`0x8B`)**: Push 128×128 images, GIFs, or videos using Zstd (`window_log=17`) or `0x1F` JPEG frames, plus playback speed control (`0x16`).
- **Offline Persistent Boot Screen (`Sys/SetConf` → `0xBD 0x30` → `0xBE`)**: Permanently replace MiniToo's startup logo/animation offline (Zstd `window_log=16`, ≤ 200 KiB) without flashing firmware or using the mobile app.
- **Photo Push (`0x8F`)**, **Lyric Mode** (21 backgrounds + 6 text effects), **Weather & 5-Day Forecast (`0x5F` / `0x5D` + Open-Meteo auto-fetch)**, **EQ Visualizer**, and **Clock Face Switching**.

### Tools, Notifications & Retro Arcade / 工具、通知与复古游戏机
- **24-Icon Notification Popups (`0x50`)**: Flash WeChat / QQ / Telegram / Discord / Call / SMS / Divoom icons with up to 128 bytes of UTF-8 text.
- **Built-in Tools (`0x71` / `0x72`)**: Stopwatch, Countdown, Red/Blue Scoreboard, and Noise Meter.
- **Power Schedules**: 9-slot hardware power on/off schedules (`0x1F`) and Delay Power Off (`Device/SetDelayPowerOff`).
- **15 Built-in Retro Games with Mac Keyboard (`0xA0` / `0x17` / `0x21` / `0x88`)**: Play Snake, Racing Car, Flappy Bird, Slot, Dice, etc. directly using your Mac's `WASD` / Arrow keys / `Space` / `Enter` in the Web UI or terminal.

### Productivity, Audio & System Settings / 日程、音频与系统设置
- **Schedules (`0x01 SPP_JSON`)**: Local Pomodoro (Tomato), Alarms, Daily Time Planner, and Memorials with automatic responses when MiniToo queries lists.
- **TF / SD Card Music Player**: Track count, UTF-16BE track list browsing, play/pause/prev/next, seek, and repeat modes (`0x07` / `0xB4` / `0x11` / `0xB8` / `0xB9`).
- **Audio Source & Volume (`0x05` / `0x08` / `0xBD`)**: Switch between Bluetooth, TF Card, LineIn, and USB Audio (UAC).
- **8-Channel White Noise Mixer (`WhiteNoise/Get|Set`)** & **DJ Beat Pads (`0x6A` / `0xBC`)**.
- **Full System Settings**: Brightness, screen on/off, time sync (auto-responds to `0xBD 0x2E`), 18 languages, 24h clock, date format, °C/°F, lock screen timeout, auto power off, BT auto-connect, power-on volume, song display, and storage check/clear.

### macOS Power-User Extensions / Mac 专属进阶玩法
- **Live Mac Desktop Dashboard (`minitoo/dashboard.py`)**: Displays real-time clock, CPU, memory, network RX/TX, battery, and Apple Music / Spotify track artwork (`auto` / `overview` / `clock` / `now_playing`).
- **AI Coding Assistant Companion (`minitoo/agent_status.py`)**: 7 animated 8-frame pixel-art mascot states (`idle`, `thinking`, `coding`, `running`, `waiting`, `success`, `error`) + automatic `0x50` completion/error notifications.
- **Native macOS MenuBar App (`build/MiniToo Hub.app`)**: Starts and supervises the local control server (`127.0.0.1:8765`), provides quick dashboard/AI/brightness controls, and cleans up on quit.

---

## Quick Start / 快速开始

### Prerequisites
- macOS 13+ with Xcode Command Line Tools (`swiftc`)
- Python 3.11+ (`uv` or `venv`)
- Optional: `ffmpeg` for MP4/video conversion
- Pair your **Divoom MiniToo** in **System Settings → Bluetooth** once (auto-discovery finds paired MiniToo devices automatically; override with `MINITOO_ADDRESS=XX:XX:XX:XX:XX:XX` if needed).

### 1. Install & Build
```bash
# Create Python environment
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"

# Compile native macOS Bluetooth RFCOMM bridge
./bridge/build_bridge.sh

# (Optional) Build native macOS MenuBar app
./macos/build_app.sh
```

### 2. Launch Control Center
- **Option A — Electron Desktop App (Standalone Window + Tray)**:
  ```bash
  cd desktop && npm install && npm start
  ```
  Opens a native dark macOS window (`hiddenInset` titlebar + menu-bar tray) and automatically manages the local Python backend on `127.0.0.1:8765`.

- **Option B — Native Swift MenuBar App + Browser Web Console**:
  ```bash
  open "build/MiniToo Hub.app"
  ```
  Then open **http://127.0.0.1:8765** (or click `◈ MiniToo` in the menu bar).

- **Option C — Web Console Server only**:
  ```bash
  .venv/bin/python -m minitoo.server --port 8765
  ```

### 3. CLI & AI Agent Hook Examples
```bash
# Discover paired MiniToo devices
./bridge/divoom-bridge --discover

# Push image/GIF to live screen, or set permanent offline boot logo
.venv/bin/python -m minitoo.cli live ./art.gif
.venv/bin/python -m minitoo.cli boot ./boot_logo.gif --speed 100

# Send notification popup (icon 11 = WeChat, 13 = Divoom, 18 = Telegram, 20 = Discord)
.venv/bin/python -m minitoo.cli notify "Build Passed!" --icon 13

# AI coding assistant state hooks (auto-forwards to running Hub server if active)
.venv/bin/python -m minitoo.cli agent coding -m "Refactoring..."
.venv/bin/python -m minitoo.cli agent success -m "All tests green"

# Play built-in Snake (game #6) from your Mac keyboard
.venv/bin/python -m minitoo.cli game 6
```

---

## Development & Tests / 测试
```bash
.venv/bin/python -m pytest -v
```
Tests run cleanly offline with `dry_run=True` (no Bluetooth hardware required).

---

## Credits & Acknowledgments / 致谢

Built on the shoulders of the Divoom reverse-engineering community:
- [`alvinunreal/divoom-minitoo-osx`](https://github.com/alvinunreal/divoom-minitoo-osx) — macOS `IOBluetooth` RFCOMM & `0x8B` Zstd `window_log=17` findings
- [`bugzmanov/divoom-minitoo`](https://github.com/bugzmanov/divoom-minitoo) — MiniToo SPP/JSON opcode research (`FINDINGS.md`)
- [`Zhaibin-Cui/minitoo-pixeldeck`](https://github.com/Zhaibin-Cui/minitoo-pixeldeck) — MiniToo pixeldeck & protocol documentation

## Disclaimer
Unofficial community project; not affiliated with Divoom. All protocol control runs over standard Bluetooth Classic SPP without modifying device firmware.
