"""macOS system telemetry dashboard and now-playing renderer for Divoom MiniToo (128x128)."""

from __future__ import annotations

import base64
import io
import os
import re
import subprocess
import tempfile
import threading
import time
from datetime import datetime
from functools import lru_cache
from typing import Any

from PIL import Image, ImageDraw, ImageFont

from .agent_monitor import AgentFleetMonitor
from .media import encode_zstd_payload
from .protocol import CMD_NEW_GIF

# Retro-cyber desk hardware palette
BG = (12, 14, 20)          # #0c0e14
SURFACE = (21, 25, 36)     # #151924
BORDER = (40, 47, 66)      # #282f42
BORDER_HI = (64, 75, 102)
FG = (238, 242, 255)       # #eef2ff
MUTED = (125, 135, 157)    # #7d879d
AMBER = (255, 176, 32)     # #ffb020
AMBER_DIM = (84, 58, 16)
MINT = (44, 229, 167)      # #2ce5a7
MINT_DIM = (18, 74, 56)
CORAL = (255, 91, 110)     # #ff5b6e
CORAL_DIM = (84, 28, 36)
CYAN = (84, 166, 255)      # #54a6ff

VALID_MODES = ("auto", "agents", "overview", "clock", "now_playing")

# Crisp 5x7 bitmap font (each row is a 5-bit mask)
_FONT_5X7: dict[str, tuple[str, ...]] = {
    "0": ("01110", "10001", "10011", "10101", "11001", "10001", "01110"),
    "1": ("00100", "01100", "00100", "00100", "00100", "00100", "01110"),
    "2": ("01110", "10001", "00001", "00110", "01000", "10000", "11111"),
    "3": ("11110", "00001", "00001", "01110", "00001", "00001", "11110"),
    "4": ("00010", "00110", "01010", "10010", "11111", "00010", "00010"),
    "5": ("11111", "10000", "10000", "11110", "00001", "00001", "11110"),
    "6": ("01110", "10000", "10000", "11110", "10001", "10001", "01110"),
    "7": ("11111", "00001", "00010", "00100", "01000", "01000", "01000"),
    "8": ("01110", "10001", "10001", "01110", "10001", "10001", "01110"),
    "9": ("01110", "10001", "10001", "01111", "00001", "00001", "01110"),
    "A": ("01110", "10001", "10001", "11111", "10001", "10001", "10001"),
    "B": ("11110", "10001", "10001", "11110", "10001", "10001", "11110"),
    "C": ("01110", "10001", "10000", "10000", "10000", "10001", "01110"),
    "D": ("11100", "10010", "10001", "10001", "10001", "10010", "11100"),
    "E": ("11111", "10000", "10000", "11110", "10000", "10000", "11111"),
    "F": ("11111", "10000", "10000", "11110", "10000", "10000", "10000"),
    "G": ("01110", "10001", "10000", "10111", "10001", "10001", "01111"),
    "H": ("10001", "10001", "10001", "11111", "10001", "10001", "10001"),
    "I": ("01110", "00100", "00100", "00100", "00100", "00100", "01110"),
    "J": ("00111", "00010", "00010", "00010", "10010", "10010", "01100"),
    "K": ("10001", "10010", "10100", "11000", "10100", "10010", "10001"),
    "L": ("10000", "10000", "10000", "10000", "10000", "10000", "11111"),
    "M": ("10001", "11011", "10101", "10101", "10001", "10001", "10001"),
    "N": ("10001", "11001", "10101", "10011", "10001", "10001", "10001"),
    "O": ("01110", "10001", "10001", "10001", "10001", "10001", "01110"),
    "P": ("11110", "10001", "10001", "11110", "10000", "10000", "10000"),
    "Q": ("01110", "10001", "10001", "10001", "10101", "10010", "01101"),
    "R": ("11110", "10001", "10001", "11110", "10100", "10010", "10001"),
    "S": ("01111", "10000", "10000", "01110", "00001", "00001", "11110"),
    "T": ("11111", "00100", "00100", "00100", "00100", "00100", "00100"),
    "U": ("10001", "10001", "10001", "10001", "10001", "10001", "01110"),
    "V": ("10001", "10001", "10001", "10001", "10001", "01010", "00100"),
    "W": ("10001", "10001", "10001", "10101", "10101", "11011", "10001"),
    "X": ("10001", "10001", "01010", "00100", "01010", "10001", "10001"),
    "Y": ("10001", "10001", "01010", "00100", "00100", "00100", "00100"),
    "Z": ("11111", "00001", "00010", "00100", "01000", "10000", "11111"),
    ":": ("00000", "00100", "00100", "00000", "00100", "00100", "00000"),
    "/": ("00001", "00010", "00010", "00100", "01000", "01000", "10000"),
    "%": ("11001", "11010", "00010", "00100", "01000", "01011", "10011"),
    ".": ("00000", "00000", "00000", "00000", "00000", "01100", "01100"),
    "-": ("00000", "00000", "00000", "11111", "00000", "00000", "00000"),
    "+": ("00000", "00100", "00100", "11111", "00100", "00100", "00000"),
    "!": ("00100", "00100", "00100", "00100", "00100", "00000", "00100"),
    "?": ("01110", "10001", "00010", "00100", "00100", "00000", "00100"),
    "^": ("00100", "01010", "10001", "00000", "00000", "00000", "00000"),
    "v": ("00000", "00000", "00000", "00000", "10001", "01010", "00100"),
    " ": ("00000", "00000", "00000", "00000", "00000", "00000", "00000"),
}

_FONT_CANDIDATES = (
    "/System/Library/Fonts/Hiragino Sans GB.ttc",
    "/System/Library/Fonts/STHeiti Medium.ttc",
    "/System/Library/Fonts/Menlo.ttc",
    "/System/Library/Fonts/Courier.ttc",
)


@lru_cache(maxsize=16)
def _load_ui_font(size: int) -> ImageFont.ImageFont:
    for path in _FONT_CANDIDATES:
        if os.path.exists(path):
            try:
                return ImageFont.truetype(path, size=size)
            except OSError:
                continue
    return ImageFont.load_default()


def _pixel_text_width(text: str, scale: int = 1, spacing: int = 1) -> int:
    if not text:
        return 0
    return len(text) * (5 * scale + spacing) - spacing


def _draw_pixel_text(
    draw: ImageDraw.ImageDraw,
    x: int,
    y: int,
    text: str,
    color: tuple[int, int, int],
    *,
    scale: int = 1,
    spacing: int = 1,
    shadow: tuple[int, int, int] | None = None,
) -> int:
    """Draw razor-sharp bitmap text with optional 1px drop shadow."""
    cx = int(x)
    cy = int(y)
    for ch in text:
        glyph = _FONT_5X7.get(ch) or _FONT_5X7.get(ch.upper()) or _FONT_5X7[" "]
        if shadow is not None:
            for r, row in enumerate(glyph):
                for c, bit in enumerate(row):
                    if bit == "1":
                        px = cx + c * scale + 1
                        py = cy + r * scale + 1
                        draw.rectangle([px, py, px + scale - 1, py + scale - 1], fill=shadow)
        for r, row in enumerate(glyph):
            for c, bit in enumerate(row):
                if bit == "1":
                    px = cx + c * scale
                    py = cy + r * scale
                    draw.rectangle([px, py, px + scale - 1, py + scale - 1], fill=color)
        cx += 5 * scale + spacing
    return cx


def _run_cmd(args: list[str], timeout: float = 1.5) -> str:
    try:
        proc = subprocess.run(
            args,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            timeout=timeout,
            check=False,
        )
        if proc.returncode != 0:
            return ""
        return proc.stdout.decode("utf-8", errors="replace")
    except (subprocess.SubprocessError, OSError):
        return ""


def _image_to_b64_png(img: Image.Image) -> str:
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return base64.b64encode(buf.getvalue()).decode("ascii")


def _metric_color(pct: float) -> tuple[int, int, int]:
    if pct >= 85.0:
        return CORAL
    if pct >= 60.0:
        return AMBER
    return MINT


def _format_rate(kbs: float) -> str:
    if kbs >= 1024.0:
        return f"{kbs / 1024.0:4.1f}M"
    if kbs >= 100.0:
        return f"{int(round(kbs)):4d}K"
    return f"{kbs:4.1f}K"


def _truncate_text(text: str, draw: ImageDraw.ImageDraw, font: ImageFont.ImageFont, max_w: int) -> str:
    s = (text or "").strip()
    if not s:
        return ""
    if draw.textlength(s, font=font) <= max_w:
        return s
    while len(s) > 1 and draw.textlength(s + "…", font=font) > max_w:
        s = s[:-1]
    return s + "…"


def _sanitize_metrics(metrics: dict[str, Any]) -> dict[str, Any]:
    """Return a JSON-serializable copy of metrics (dropping raw artwork bytes)."""
    np_raw = metrics.get("now_playing") or {}
    art = np_raw.get("artwork_bytes")
    return {
        **metrics,
        "now_playing": {
            "playing": bool(np_raw.get("playing")),
            "title": str(np_raw.get("title") or ""),
            "artist": str(np_raw.get("artist") or ""),
            "app": str(np_raw.get("app") or ""),
            "has_artwork": bool(art),
            "artwork_bytes": None,
        },
    }


def _draw_battery_icon(
    draw: ImageDraw.ImageDraw,
    x: int,
    y: int,
    pct: int | None,
    charging: bool,
) -> None:
    color = MINT if charging or (pct is not None and pct > 25) else CORAL
    draw.rectangle([x, y, x + 13, y + 7], outline=BORDER_HI, width=1)
    draw.rectangle([x + 14, y + 2, x + 15, y + 5], fill=BORDER_HI)
    if pct is None:
        draw.rectangle([x + 2, y + 2, x + 11, y + 5], fill=CYAN)
        return
    fill_w = max(1, int(round(10 * max(0, min(100, pct)) / 100.0))) if pct > 0 else 0
    if fill_w > 0:
        draw.rectangle([x + 2, y + 2, x + 1 + fill_w, y + 5], fill=color)
    if charging:
        # Tiny lightning bolt highlight
        draw.point([(x + 7, y + 1), (x + 6, y + 2), (x + 6, y + 3), (x + 7, y + 3), (x + 7, y + 4), (x + 6, y + 5)], fill=BG)


def _draw_meter_bar(
    draw: ImageDraw.ImageDraw,
    x: int,
    y: int,
    w: int,
    h: int,
    pct: float,
    color: tuple[int, int, int],
) -> None:
    draw.rectangle([x, y, x + w - 1, y + h - 1], fill=SURFACE, outline=BORDER, width=1)
    inner_w = max(0, w - 4)
    filled = int(round(inner_w * max(0.0, min(100.0, pct)) / 100.0))
    # Segmented LED blocks for tactile hardware feel
    seg_w = 3
    seg_gap = 1
    step = seg_w + seg_gap
    for sx in range(0, inner_w, step):
        bx = x + 2 + sx
        ex = min(x + 2 + inner_w - 1, bx + seg_w - 1)
        if sx < filled:
            draw.rectangle([bx, y + 2, ex, y + h - 3], fill=color)
        else:
            dim = (color[0] // 6, color[1] // 6, color[2] // 6)
            draw.rectangle([bx, y + 2, ex, y + h - 3], fill=dim)


def _draw_vinyl_fallback(size: int, sec: int, playing: bool) -> Image.Image:
    img = Image.new("RGB", (size, size), BG)
    draw = ImageDraw.Draw(img)
    cx, cy = 64, 52
    # Subtle warm spotlight background
    for r, col in ((56, (18, 22, 32)), (48, (24, 28, 40))):
        draw.ellipse([cx - r, cy - r, cx + r, cy + r], fill=col)
    # Vinyl disc
    draw.ellipse([cx - 42, cy - 42, cx + 42, cy + 42], fill=(20, 22, 28), outline=(58, 65, 84), width=2)
    for r in (36, 31, 26, 21):
        draw.ellipse([cx - r, cy - r, cx + r, cy + r], outline=(34, 38, 48), width=1)
    # Rotating sheen arcs
    angle = (sec * 24) % 360 if playing else 45
    draw.arc([cx - 34, cy - 34, cx + 34, cy + 34], start=angle, end=angle + 38, fill=(92, 102, 128), width=2)
    draw.arc([cx - 34, cy - 34, cx + 34, cy + 34], start=angle + 180, end=angle + 218, fill=(92, 102, 128), width=2)
    # Center amber label
    draw.ellipse([cx - 14, cy - 14, cx + 14, cy + 14], fill=AMBER if playing else MUTED, outline=BG, width=1)
    draw.ellipse([cx - 9, cy - 9, cx + 9, cy + 9], outline=CORAL if playing else BORDER, width=1)
    draw.ellipse([cx - 3, cy - 3, cx + 3, cy + 3], fill=BG)
    # Tonearm
    arm_end_x, arm_end_y = (94, 48) if playing else (106, 60)
    draw.ellipse([106, 12, 118, 24], fill=SURFACE, outline=BORDER_HI, width=1)
    draw.line([(112, 18), (arm_end_x, arm_end_y)], fill=FG, width=2)
    draw.rectangle([arm_end_x - 2, arm_end_y - 2, arm_end_x + 2, arm_end_y + 2], fill=MINT if playing else MUTED)
    return img


class MacDashboardController:
    """Collect macOS telemetry and push 128x128 dashboard frames to Divoom MiniToo."""

    VALID_MODES = VALID_MODES

    def __init__(self, media_ctrl: Any, tools_ctrl: Any = None, agent_monitor: AgentFleetMonitor | None = None) -> None:
        self.media_ctrl = media_ctrl
        self.tools_ctrl = tools_ctrl
        self.agent_monitor = agent_monitor or AgentFleetMonitor()
        self._lock = threading.Lock()
        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None

        self._mode = "auto"
        self._interval = 3.0
        self._auto_notify = True
        self._last_metrics: dict[str, Any] = {}
        self._last_preview_b64 = ""
        self._last_push_at: float | None = None
        self._last_error: str | None = None
        self._last_render_sig: Any = None

        # Telemetry state for rate deltas & artwork caching
        self._total_mem_bytes = self._read_total_mem()
        self._last_net_sample: tuple[float, int, int] | None = None
        self._cached_art_key: tuple[str, str, str] | None = None
        self._cached_art_bytes: bytes | None = None

    # ------------------------------------------------------------------
    # Telemetry collectors
    # ------------------------------------------------------------------
    def _read_total_mem(self) -> int:
        out = _run_cmd(["sysctl", "-n", "hw.memsize"], timeout=1.0).strip()
        try:
            val = int(out)
            if val > 0:
                return val
        except ValueError:
            pass
        return 16 * 1024 * 1024 * 1024

    def _collect_cpu_pct(self) -> float:
        out = _run_cmd(["top", "-l", "1", "-n", "0", "-s", "0"], timeout=2.0)
        m = re.search(r"CPU usage:\s*[\d.]+%\s*user,\s*[\d.]+%\s*sys,\s*([\d.]+)%\s*idle", out)
        if m:
            idle = float(m.group(1))
            return round(max(0.0, min(100.0, 100.0 - idle)), 1)

        # Fallback: sysctl vm.loadavg normalized by CPU count
        load_out = _run_cmd(["sysctl", "-n", "vm.loadavg"], timeout=1.0)
        m2 = re.search(r"\{\s*([\d.]+)", load_out)
        if m2:
            load1 = float(m2.group(1))
            cpus = max(1, os.cpu_count() or 1)
            return round(max(0.0, min(100.0, (load1 / cpus) * 100.0)), 1)
        return 0.0

    def _collect_mem_pct(self) -> float:
        out = _run_cmd(["vm_stat"], timeout=1.0)
        if not out:
            return 0.0
        page_size = 16384
        ps_match = re.search(r"page size of (\d+) bytes", out)
        if ps_match:
            page_size = int(ps_match.group(1))

        def _pages(label: str) -> int:
            pat = re.search(rf"{re.escape(label)}:\s+(\d+)\.", out)
            return int(pat.group(1)) if pat else 0

        active = _pages("Pages active")
        wired = _pages("Pages wired down")
        compressed = _pages("Pages occupied by compressor")
        used_bytes = (active + wired + compressed) * page_size
        if self._total_mem_bytes <= 0:
            return 0.0
        return round(max(0.0, min(100.0, (used_bytes / self._total_mem_bytes) * 100.0)), 1)

    def _collect_net_rates(self) -> tuple[float, float]:
        out = _run_cmd(["netstat", "-ib"], timeout=1.0)
        now = time.monotonic()
        en0_pair: tuple[int, int] | None = None
        total_rx = 0
        total_tx = 0
        seen: set[str] = set()

        for line in out.splitlines()[1:]:
            parts = line.split()
            if len(parts) < 10:
                continue
            name = parts[0]
            if name.startswith("lo") or "<Link#" not in parts[2]:
                continue
            if name in seen:
                continue
            try:
                # Standard macOS netstat -ib layout with <Link#N>:
                # Name Mtu Network Address Ipkts Ierrs Ibytes Opkts Oerrs Obytes Coll
                if len(parts) >= 11:
                    ibytes = int(parts[6])
                    obytes = int(parts[9])
                else:
                    ibytes = int(parts[5])
                    obytes = int(parts[8])
            except (ValueError, IndexError):
                continue
            seen.add(name)
            total_rx += ibytes
            total_tx += obytes
            if name == "en0":
                en0_pair = (ibytes, obytes)

        cur_rx, cur_tx = en0_pair if en0_pair and (en0_pair[0] > 0 or en0_pair[1] > 0) else (total_rx, total_tx)
        prev = self._last_net_sample
        self._last_net_sample = (now, cur_rx, cur_tx)
        if prev is None:
            return 0.0, 0.0
        dt = max(0.05, now - prev[0])
        rx_kbs = max(0.0, (cur_rx - prev[1]) / 1024.0 / dt)
        tx_kbs = max(0.0, (cur_tx - prev[2]) / 1024.0 / dt)
        return round(rx_kbs, 1), round(tx_kbs, 1)

    def _collect_battery(self) -> tuple[int | None, bool]:
        out = _run_cmd(["pmset", "-g", "batt"], timeout=1.0)
        if not out:
            return None, False
        m = re.search(r"(\d+)%", out)
        pct = int(m.group(1)) if m else None
        low = out.lower()
        charging = ("charging" in low and "discharging" not in low) or ("ac power" in low and "charged" in low)
        return pct, charging

    def _fetch_music_artwork(self) -> bytes | None:
        fd, tmp_path = tempfile.mkstemp(prefix="minitoo_art_", suffix=".img")
        os.close(fd)
        try:
            script = f'''
tell application "Music"
    if it is running and (count of artworks of current track) > 0 then
        set artData to raw data of artwork 1 of current track
        set outFile to open for access POSIX file "{tmp_path}" with write permission
        set eof outFile to 0
        write artData to outFile
        close access outFile
        return "OK"
    end if
end tell
return ""
'''
            res = _run_cmd(["osascript", "-e", script], timeout=1.5).strip()
            if res == "OK" and os.path.exists(tmp_path):
                with open(tmp_path, "rb") as fh:
                    data = fh.read()
                if len(data) > 64:
                    return data
        except OSError:
            pass
        finally:
            try:
                os.unlink(tmp_path)
            except OSError:
                pass
        return None

    def _collect_now_playing(self) -> dict[str, Any]:
        empty = {
            "playing": False,
            "title": "",
            "artist": "",
            "app": "",
            "artwork_bytes": None,
        }
        script = '''
if application "Spotify" is running then
    tell application "Spotify"
        if player state is playing then
            return "Spotify" & (ASCII character 31) & (name of current track) & (ASCII character 31) & (artist of current track)
        end if
    end tell
end if
if application "Music" is running then
    tell application "Music"
        if player state is playing then
            return "Music" & (ASCII character 31) & (name of current track) & (ASCII character 31) & (artist of current track)
        end if
    end tell
end if
return ""
'''
        raw = _run_cmd(["osascript", "-e", script], timeout=1.5).strip()
        if not raw:
            self._cached_art_key = None
            self._cached_art_bytes = None
            return empty

        parts = raw.split("\x1f")
        if len(parts) < 3:
            return empty
        app, title, artist = parts[0].strip(), parts[1].strip(), parts[2].strip()
        key = (app, title, artist)
        if key != self._cached_art_key:
            art_bytes: bytes | None = None
            if app == "Music":
                art_bytes = self._fetch_music_artwork()
            self._cached_art_key = key
            self._cached_art_bytes = art_bytes

        return {
            "playing": True,
            "title": title,
            "artist": artist,
            "app": app,
            "artwork_bytes": self._cached_art_bytes,
        }

    def collect_metrics(self) -> dict[str, Any]:
        """Collect current macOS time, CPU, memory, network rate, battery, and now-playing."""
        now = datetime.now()
        cpu_pct = self._collect_cpu_pct()
        mem_pct = self._collect_mem_pct()
        rx_kbs, tx_kbs = self._collect_net_rates()
        battery_pct, charging = self._collect_battery()
        now_playing = self._collect_now_playing()
        agent_fleet = self.agent_monitor.collect()

        metrics = {
            "time_str": now.strftime("%H:%M"),
            "sec_str": now.strftime("%S"),
            "date_str": now.strftime("%m/%d %a").upper(),
            "cpu_pct": cpu_pct,
            "mem_pct": mem_pct,
            "net_rx_kbs": rx_kbs,
            "net_tx_kbs": tx_kbs,
            "battery_pct": battery_pct,
            "charging": charging,
            "now_playing": now_playing,
            "agent_fleet": agent_fleet,
        }
        return metrics

    # ------------------------------------------------------------------
    # Frame rendering (128x128 crisp retro-cyber PIL images)
    # ------------------------------------------------------------------
    def _render_overview(self, metrics: dict[str, Any]) -> Image.Image:
        img = Image.new("RGB", (128, 128), BG)
        draw = ImageDraw.Draw(img)

        # Subtle outer frame + corner accent ticks
        draw.rectangle([1, 1, 126, 126], outline=BORDER, width=1)
        for (px, py) in ((1, 1), (126, 1), (1, 126), (126, 126)):
            draw.point((px, py), fill=AMBER)

        # Top header bar
        draw.rectangle([2, 2, 125, 16], fill=SURFACE)
        draw.line([(2, 17), (125, 17)], fill=BORDER)
        draw.rectangle([6, 7, 10, 11], fill=MINT)
        _draw_pixel_text(draw, 14, 6, "MAC", FG, scale=1)

        bat = metrics.get("battery_pct")
        chg = bool(metrics.get("charging"))
        if bat is not None:
            bat_txt = f"{bat}%"
            bw = _pixel_text_width(bat_txt, scale=1)
            _draw_pixel_text(draw, 103 - bw, 6, bat_txt, MINT if chg or bat > 25 else CORAL, scale=1)
            _draw_battery_icon(draw, 106, 5, bat, chg)
        else:
            _draw_pixel_text(draw, 94, 6, "AC", CYAN, scale=1)
            _draw_battery_icon(draw, 106, 5, None, True)

        # Big clock readout
        time_str = str(metrics.get("time_str") or "00:00")
        sec_str = str(metrics.get("sec_str") or "00")
        date_str = str(metrics.get("date_str") or "")
        hh, mm = (time_str.split(":", 1) + ["00"])[:2]
        colon_on = (int(sec_str) % 2 == 0) if sec_str.isdigit() else True

        _draw_pixel_text(draw, 9, 25, hh, AMBER, scale=3, spacing=2, shadow=AMBER_DIM)
        if colon_on:
            draw.rectangle([45, 31, 48, 34], fill=AMBER)
            draw.rectangle([45, 39, 48, 42], fill=AMBER)
        else:
            draw.rectangle([45, 31, 48, 34], fill=AMBER_DIM)
            draw.rectangle([45, 39, 48, 42], fill=AMBER_DIM)
        _draw_pixel_text(draw, 52, 25, mm, FG, scale=3, spacing=2, shadow=(28, 34, 48))

        # Seconds badge + date line
        _draw_pixel_text(draw, 96, 28, sec_str, CYAN, scale=2, spacing=1)
        _draw_pixel_text(draw, 9, 51, date_str, MUTED, scale=1, spacing=1)
        np_info = metrics.get("now_playing") or {}
        if np_info.get("playing"):
            draw.rectangle([108, 52, 110, 57], fill=MINT)
            draw.rectangle([112, 50, 114, 57], fill=MINT)
            draw.rectangle([116, 53, 118, 57], fill=MINT)

        draw.line([(6, 62), (121, 62)], fill=BORDER)

        # CPU bar
        cpu = float(metrics.get("cpu_pct") or 0.0)
        cpu_col = _metric_color(cpu)
        _draw_pixel_text(draw, 8, 68, "CPU", MUTED, scale=1)
        cpu_lbl = f"{int(round(cpu)):3d}%"
        _draw_pixel_text(draw, 120 - _pixel_text_width(cpu_lbl), 68, cpu_lbl, cpu_col, scale=1)
        _draw_meter_bar(draw, 8, 77, 112, 10, cpu, cpu_col)

        # MEM bar
        mem = float(metrics.get("mem_pct") or 0.0)
        mem_col = _metric_color(mem)
        _draw_pixel_text(draw, 8, 92, "MEM", MUTED, scale=1)
        mem_lbl = f"{int(round(mem)):3d}%"
        _draw_pixel_text(draw, 120 - _pixel_text_width(mem_lbl), 92, mem_lbl, mem_col, scale=1)
        _draw_meter_bar(draw, 8, 101, 112, 10, mem, mem_col)

        # Bottom network RX / TX footer
        rx_txt = _format_rate(float(metrics.get("net_rx_kbs") or 0.0))
        tx_txt = _format_rate(float(metrics.get("net_tx_kbs") or 0.0))
        draw.line([(6, 114), (121, 114)], fill=BORDER)
        _draw_pixel_text(draw, 7, 117, f"v{rx_txt}", MINT, scale=1, spacing=1)
        _draw_pixel_text(draw, 68, 117, f"^{tx_txt}", AMBER, scale=1, spacing=1)
        return img

    def _render_clock(self, metrics: dict[str, Any]) -> Image.Image:
        img = Image.new("RGB", (128, 128), BG)
        draw = ImageDraw.Draw(img)

        # Subtle dot-matrix grid background
        for gy in range(8, 124, 8):
            for gx in range(8, 124, 8):
                draw.point((gx, gy), fill=(22, 26, 36))

        # Corner hardware brackets
        for (x0, y0, dx, dy) in ((4, 4, 1, 1), (123, 4, -1, 1), (4, 123, 1, -1), (123, 123, -1, -1)):
            draw.line([(x0, y0), (x0 + dx * 10, y0)], fill=AMBER, width=2)
            draw.line([(x0, y0), (x0, y0 + dy * 10)], fill=AMBER, width=2)

        time_str = str(metrics.get("time_str") or "00:00")
        sec_str = str(metrics.get("sec_str") or "00")
        date_str = str(metrics.get("date_str") or "")
        hh, mm = (time_str.split(":", 1) + ["00"])[:2]
        sec = int(sec_str) if sec_str.isdigit() else 0

        # Giant stacked 2-line retro digital clock (scale=4 -> 20x28 per digit)
        hh_w = _pixel_text_width(hh, scale=4, spacing=4)
        mm_w = _pixel_text_width(mm, scale=4, spacing=4)
        _draw_pixel_text(draw, (128 - hh_w) // 2, 16, hh, AMBER, scale=4, spacing=4, shadow=AMBER_DIM)
        _draw_pixel_text(draw, (128 - mm_w) // 2, 54, mm, FG, scale=4, spacing=4, shadow=(34, 42, 60))

        # Glowing seconds progress bar + numeric seconds
        draw.rectangle([16, 90, 111, 93], fill=SURFACE)
        sec_w = int(round(96 * sec / 59.0)) if sec > 0 else 0
        if sec_w > 0:
            draw.rectangle([16, 90, 16 + sec_w - 1, 93], fill=MINT)

        # Date pill
        dw = _pixel_text_width(date_str, scale=1, spacing=1)
        _draw_pixel_text(draw, (128 - dw) // 2, 99, date_str, CYAN, scale=1, spacing=1)

        # Bottom battery bar
        bat = metrics.get("battery_pct")
        chg = bool(metrics.get("charging"))
        if bat is not None:
            col = MINT if chg or bat > 25 else CORAL
            _draw_meter_bar(draw, 16, 111, 72, 8, float(bat), col)
            _draw_pixel_text(draw, 92, 111, f"{bat}%", col, scale=1)
        else:
            _draw_pixel_text(draw, 44, 111, "AC POWER", MINT, scale=1)
        return img

    def _render_now_playing(self, metrics: dict[str, Any]) -> Image.Image:
        np_info = metrics.get("now_playing") or {}
        playing = bool(np_info.get("playing"))
        title = str(np_info.get("title") or ("NO MEDIA" if not playing else "UNKNOWN"))
        artist = str(np_info.get("artist") or ("PLAY MUSIC ON MAC" if not playing else ""))
        sec_str = str(metrics.get("sec_str") or "0")
        sec = int(sec_str) if sec_str.isdigit() else 0

        art_bytes = np_info.get("artwork_bytes")
        canvas: Image.Image | None = None
        if isinstance(art_bytes, (bytes, bytearray)) and len(art_bytes) > 64:
            try:
                with Image.open(io.BytesIO(art_bytes)) as art_im:
                    rgb = art_im.convert("RGB")
                    side = min(rgb.size)
                    left = (rgb.width - side) // 2
                    top = (rgb.height - side) // 2
                    canvas = rgb.crop((left, top, left + side, top + side)).resize((128, 128), Image.Resampling.LANCZOS)
            except Exception:
                canvas = None

        if canvas is None:
            canvas = _draw_vinyl_fallback(128, sec, playing)

        # Translucent dark bottom overlay scrim
        overlay = Image.new("RGBA", (128, 128), (0, 0, 0, 0))
        odraw = ImageDraw.Draw(overlay)
        odraw.rectangle([0, 90, 127, 127], fill=(10, 12, 18, 210))
        odraw.line([(0, 90), (127, 90)], fill=(*AMBER, 180) if playing else (*BORDER_HI, 180), width=1)
        img = Image.alpha_composite(canvas.convert("RGBA"), overlay).convert("RGB")
        draw = ImageDraw.Draw(img)

        # Top-left tiny app badge when playing
        if playing and np_info.get("app"):
            app_lbl = str(np_info["app"]).upper()[:7]
            bw = _pixel_text_width(app_lbl, scale=1) + 6
            draw.rectangle([4, 4, 4 + bw, 14], fill=(12, 14, 20), outline=MINT, width=1)
            _draw_pixel_text(draw, 7, 6, app_lbl, MINT, scale=1)

        # Animated mini equalizer bars in bottom-right
        if playing:
            heights = [3 + ((sec * 3 + i * 5) % 8) for i in range(4)]
            for i, h in enumerate(heights):
                bx = 109 + i * 4
                draw.rectangle([bx, 122 - h, bx + 2, 122], fill=MINT if i % 2 == 0 else AMBER)

        title_font = _load_ui_font(12)
        artist_font = _load_ui_font(10)
        max_w = 100 if playing else 118
        draw.text((6, 95), _truncate_text(title, draw, title_font, max_w), fill=FG, font=title_font)
        draw.text((6, 111), _truncate_text(artist, draw, artist_font, max_w), fill=AMBER if playing else MUTED, font=artist_font)
        return img

    def _draw_work_spinner(self, draw: ImageDraw.ImageDraw, x: int, y: int, frame_idx: int, col: tuple[int, int, int], size: int = 8) -> None:
        """Draw a crisp animated 4-bar / orbiting pixel work indicator."""
        half = size // 2
        # 4 orbiting quadrants in 2x2 grid
        quads = [
            (x, y, x + half - 1, y + half - 1),
            (x + half, y, x + size - 1, y + half - 1),
            (x + half, y + half, x + size - 1, y + size - 1),
            (x, y + half, x + half - 1, y + size - 1),
        ]
        head = frame_idx % 4
        trail = (frame_idx - 1) % 4
        dim_col = (col[0] // 3, col[1] // 3, col[2] // 3)
        for idx, box in enumerate(quads):
            if idx == head:
                draw.rectangle(box, fill=FG)
            elif idx == trail:
                draw.rectangle(box, fill=col)
            else:
                draw.rectangle(box, fill=dim_col)

    def _draw_eq_bars(self, draw: ImageDraw.ImageDraw, x: int, y_bottom: int, frame_idx: int, col: tuple[int, int, int], bars: int = 4, max_h: int = 10) -> None:
        """Draw animated vertical equalizer/activity bars."""
        for i in range(bars):
            phase = (frame_idx * 2 + i * 3) % 6
            h = 2 + int(((phase if phase <= 3 else 6 - phase) / 3.0) * (max_h - 2))
            bx = x + i * 4
            draw.rectangle([bx, y_bottom - h, bx + 2, y_bottom], fill=col if i % 2 == 0 else AMBER)

    def _render_agents_frame(self, metrics: dict[str, Any], frame_idx: int = 0) -> Image.Image:
        """Render one 160x128 full-screen frame of the live AI Fleet monitor (online agents only, full names, -ing states, animated)."""
        W, H = 160, 128
        img = Image.new("RGB", (W, H), BG)
        draw = ImageDraw.Draw(img)

        # Full-screen dark bezel + subtle corner ticks
        draw.rectangle([0, 0, W - 1, H - 1], outline=BORDER, width=1)
        for (px, py) in ((0, 0), (W - 1, 0), (0, H - 1), (W - 1, H - 1)):
            draw.point((px, py), fill=MINT)

        fleet = metrics.get("agent_fleet") or {}
        all_agents = fleet.get("agents") or []
        online = [a for a in all_agents if a.get("running") or a.get("active")]
        # Sort active agents to top
        online.sort(key=lambda a: (0 if a.get("active") else 1, a.get("age_s") if a.get("age_s") is not None else 99999))

        active_cnt = int(fleet.get("active_count") or 0)
        time_str = str(metrics.get("time_str") or "00:00")
        dots = "." * ((frame_idx % 3) + 1)

        # Top header bar (0..17)
        draw.rectangle([1, 1, W - 2, 16], fill=SURFACE)
        draw.line([(1, 17), (W - 2, 17)], fill=BORDER)
        hdr_dot = MINT if (active_cnt > 0 and frame_idx % 2 == 0) else (AMBER if active_cnt > 0 else CYAN)
        draw.rectangle([6, 6, 10, 10], fill=hdr_dot)
        hdr_font = _load_ui_font(10)
        draw.text((15, 3), f"AI ONLINE ({len(online)})", fill=FG, font=hdr_font)
        tw = _pixel_text_width(time_str, scale=1)
        _draw_pixel_text(draw, W - 6 - tw, 5, time_str, AMBER, scale=1)

        state_meta: dict[str, tuple[str, tuple[int, int, int], tuple[int, int, int]]] = {
            "coding": ("Coding", MINT, (14, 52, 40)),
            "running": ("Running", CYAN, (16, 40, 68)),
            "thinking": ("Thinking", AMBER, (58, 40, 12)),
            "working": ("Working", MINT, (14, 52, 40)),
            "waiting": ("Waiting", CYAN, (16, 28, 46)),
            "failing": ("Failing", CORAL, (66, 20, 28)),
        }

        if not online:
            # Calm standby screen when no AI agents are online
            f_title = _load_ui_font(14)
            f_sub = _load_ui_font(11)
            breath = MINT if frame_idx % 2 == 0 else CYAN
            draw.ellipse([72, 34, 88, 50], outline=breath, width=2)
            draw.ellipse([77, 39, 83, 45], fill=breath)
            t1 = "Waiting" + dots
            draw.text((48, 60), t1, fill=FG, font=f_title)
            draw.text((34, 82), "No AI Online", fill=MUTED, font=f_sub)
            return img

        n = len(online)
        top_y = 21
        avail_h = H - top_y - 4  # 103px

        if n == 1:
            # Hero full-screen single-agent card
            a = online[0]
            st = str(a.get("state") or "waiting")
            base_lbl, col, pill_bg = state_meta.get(st, ("Waiting", CYAN, (16, 28, 46)))
            is_act = bool(a.get("active"))
            disp_lbl = f"{base_lbl}{dots}" if is_act else base_lbl
            full_name = str(a.get("label") or "Agent")

            draw.rectangle([5, top_y, W - 6, H - 5], fill=(18, 22, 32), outline=col if is_act else BORDER_HI, width=1)
            # Animated icon + Full Name
            f_name = _load_ui_font(17)
            f_state = _load_ui_font(14)
            f_det = _load_ui_font(10)
            if is_act:
                self._draw_work_spinner(draw, 13, top_y + 12, frame_idx, col, size=12)
            else:
                draw.ellipse([13, top_y + 13, 23, top_y + 23], fill=col if frame_idx % 2 == 0 else BORDER_HI)
            draw.text((31, top_y + 8), _truncate_text(full_name, draw, f_name, W - 44), fill=FG, font=f_name)

            # Big -ing status pill
            draw.rectangle([13, top_y + 38, W - 14, top_y + 64], fill=pill_bg, outline=col)
            draw.text((22, top_y + 42), disp_lbl, fill=col, font=f_state)
            if is_act:
                self._draw_eq_bars(draw, W - 36, top_y + 58, frame_idx, col, bars=4, max_h=14)

            # Animated scanning bar + detail
            bar_x0, bar_x1, bar_y = 13, W - 14, top_y + 74
            draw.rectangle([bar_x0, bar_y, bar_x1, bar_y + 5], fill=(10, 12, 18), outline=BORDER)
            if is_act:
                seg_w = 34
                span = (bar_x1 - bar_x0 - 2) - seg_w
                sx = bar_x0 + 1 + int((frame_idx / 5.0) * max(1, span))
                draw.rectangle([sx, bar_y + 1, min(bar_x1 - 1, sx + seg_w), bar_y + 4], fill=col)
            else:
                draw.rectangle([bar_x0 + 1, bar_y + 1, bar_x1 - 1, bar_y + 4], fill=(24, 44, 68))

            det = str(a.get("detail") or ("Listening for input" if not is_act else "Working"))
            draw.text((13, top_y + 84), _truncate_text(det, draw, f_det, W - 26), fill=MUTED, font=f_det)
            return img

        # 2..5 online agents: adaptive full-screen vertical stack
        gap = 4 if n <= 2 else (3 if n == 3 else 2)
        card_h = max(18, (avail_h - gap * (n - 1)) // n)
        f_name = _load_ui_font(13 if n == 2 else (12 if n == 3 else 10))
        f_state = _load_ui_font(12 if n == 2 else (10 if n == 3 else 9))

        for idx, a in enumerate(online[:5]):
            y0 = top_y + idx * (card_h + gap)
            y1 = min(H - 4, y0 + card_h - 1)
            st = str(a.get("state") or "waiting")
            base_lbl, col, pill_bg = state_meta.get(st, ("Waiting", CYAN, (16, 28, 46)))
            is_act = bool(a.get("active"))
            disp_lbl = f"{base_lbl}{dots}" if is_act else base_lbl
            full_name = str(a.get("label") or "Agent")

            card_bg = (20, 26, 38) if is_act else (15, 18, 26)
            card_bd = col if is_act else BORDER
            draw.rectangle([4, y0, W - 5, y1], fill=card_bg, outline=card_bd)

            if n == 2:
                # Two roomy cards: Line 1 = spinner + Full Name, Line 2 = big -ing pill + animated eq bars
                if is_act:
                    self._draw_work_spinner(draw, 10, y0 + 7, frame_idx + idx, col, size=10)
                else:
                    draw.ellipse([11, y0 + 8, 19, y0 + 16], fill=col)
                draw.text((25, y0 + 5), _truncate_text(full_name, draw, f_name, W - 36), fill=FG, font=f_name)

                # Bottom status pill + animated scan shimmer
                draw.rectangle([10, y0 + 23, W - 11, y1 - 5], fill=pill_bg)
                draw.text((16, y0 + 25), disp_lbl, fill=col, font=f_state)
                if is_act:
                    self._draw_eq_bars(draw, W - 32, y1 - 8, frame_idx + idx, col, bars=4, max_h=11)
                    # Animated shimmer line at very bottom of card
                    span = W - 24
                    sx = 8 + ((frame_idx * 24 + idx * 17) % max(1, span - 24))
                    draw.line([(sx, y1 - 1), (sx + 24, y1 - 1)], fill=col, width=1)
            else:
                # 3..5 compact full-width rows: [spinner] [Full Name]   [Coding...]
                mid_y = y0 + (y1 - y0) // 2
                if is_act:
                    self._draw_work_spinner(draw, 8, mid_y - 4, frame_idx + idx, col, size=8)
                else:
                    draw.rectangle([9, mid_y - 3, 14, mid_y + 2], fill=col)

                # Measure status pill on right
                sb = draw.textbbox((0, 0), disp_lbl, font=f_state)
                sw = sb[2] - sb[0]
                sh = sb[3] - sb[1]
                pill_x0 = W - 8 - sw - 8
                draw.rectangle([pill_x0, y0 + 3, W - 8, y1 - 3], fill=pill_bg)
                draw.text((pill_x0 + 4, mid_y - sh // 2 - 1), disp_lbl, fill=col, font=f_state)

                # Full name on left (uses all space up to status pill)
                max_name_w = max(40, pill_x0 - 24)
                nb = draw.textbbox((0, 0), full_name, font=f_name)
                nh = nb[3] - nb[1]
                draw.text((20, mid_y - nh // 2 - 1), _truncate_text(full_name, draw, f_name, max_name_w), fill=FG, font=f_name)

                # Animated progress shimmer along bottom border of active row
                if is_act:
                    span = W - 18
                    sx = 6 + ((frame_idx * 22 + idx * 19) % max(1, span - 22))
                    draw.line([(sx, y1 - 1), (sx + 22, y1 - 1)], fill=col, width=1)

        return img

    def _render_agents(self, metrics: dict[str, Any]) -> Image.Image:
        return self._render_agents_frame(metrics, frame_idx=0)

    def render_frames(self, mode: str, metrics: dict[str, Any]) -> tuple[list[Image.Image], int, int, int]:
        """Return (frames, width, height, speed_ms) for the given dashboard mode."""
        m = (mode or "auto").lower().strip()
        if m == "auto":
            fleet = metrics.get("agent_fleet") or {}
            np_info = metrics.get("now_playing") or {}
            if int(fleet.get("active_count") or 0) > 0:
                m = "agents"
            elif np_info.get("playing"):
                m = "now_playing"
            else:
                m = "overview"

        if m == "agents":
            # 4 frames x 160x128x3 = 245,760 B (strictly within MiniToo's 256 KiB Zstd decode buffer)
            frames = [self._render_agents_frame(metrics, frame_idx=i) for i in range(4)]
            return frames, 160, 128, 220
        if m == "clock":
            return [self._render_clock(metrics)], 128, 128, 1000
        if m == "now_playing":
            return [self._render_now_playing(metrics)], 128, 128, 1000
        return [self._render_overview(metrics)], 128, 128, 1000

    def render_frame(self, mode: str, metrics: dict[str, Any]) -> Image.Image:
        """Render a single preview PIL image for the given mode and metrics."""
        frames, _, _, _ = self.render_frames(mode, metrics)
        return frames[0]

    # ------------------------------------------------------------------
    # Pushing & background loop
    # ------------------------------------------------------------------
    def _send_frames(self, frames: list[Image.Image], width: int, height: int, speed_ms: int) -> tuple[bool, str | None]:
        try:
            raws = [
                img.convert("RGB").resize((width, height), Image.Resampling.NEAREST).tobytes("raw", "RGB")
                for img in frames
            ]
            payload = encode_zstd_payload(raws, width=width, height=height, speed=speed_ms, level=12, window_log=17)
            transport = getattr(self.media_ctrl, "transport", None)
            if transport is None:
                return False, "transport unavailable"
            if not transport.is_connected():
                if not transport.connect():
                    return False, "MiniTooTransport is not connected"
            res = transport.stream_chunked(CMD_NEW_GIF, payload, delay=0.012)
            ok = bool(res.get("ok", True)) if isinstance(res, dict) else True
            return ok, None if ok else str(res)
        except Exception as exc:
            return False, str(exc)

    def _send_image(self, img: Image.Image) -> tuple[bool, str | None]:
        return self._send_frames([img], img.width, img.height, 1000)

    def _compute_sig(self, mode: str, metrics: dict[str, Any]) -> Any:
        m = (mode or "auto").lower().strip()
        fleet = metrics.get("agent_fleet") or {}
        if m == "auto":
            np_info = metrics.get("now_playing") or {}
            if int(fleet.get("active_count") or 0) > 0:
                m = "agents"
            elif np_info.get("playing"):
                m = "now_playing"
            else:
                m = "overview"
        if m == "agents":
            online = tuple(
                (a.get("id"), a.get("state"), a.get("detail"))
                for a in (fleet.get("agents") or [])
                if a.get("running") or a.get("active")
            )
            return ("agents", metrics.get("time_str"), online)
        return (m, time.time())

    def push_once(self, mode: str | None = None, *, force: bool = True) -> dict[str, Any]:
        """Collect metrics, render frame(s), push to MiniToo, and return preview + status."""
        use_mode = (mode or self._mode or "auto").lower().strip()
        if use_mode not in VALID_MODES:
            raise ValueError(f"mode must be one of {VALID_MODES}, got {mode!r}")

        metrics = self.collect_metrics()
        sig = self._compute_sig(use_mode, metrics)
        safe_metrics = _sanitize_metrics(metrics)

        # Auto-fire 0x50 notification on agent completion/error transitions
        if self._auto_notify and self.tools_ctrl is not None:
            transitions = (metrics.get("agent_fleet") or {}).get("transitions") or []
            for tr in transitions[:2]:
                try:
                    self.tools_ctrl.send_notification(13, str(tr.get("message") or "Agent Waiting!"))
                except Exception:
                    pass

        with self._lock:
            same_sig = (not force) and (sig == self._last_render_sig) and bool(self._last_preview_b64)

        if same_sig:
            with self._lock:
                self._last_metrics = safe_metrics
                prev = self._last_preview_b64
            return {"ok": True, "skipped": True, "mode": use_mode, "metrics": safe_metrics, "preview_b64": prev}

        frames, w, h, speed_ms = self.render_frames(use_mode, metrics)
        preview_b64 = _image_to_b64_png(frames[0])
        ok, err = self._send_frames(frames, w, h, speed_ms)

        with self._lock:
            self._last_metrics = safe_metrics
            self._last_preview_b64 = preview_b64
            self._last_error = err
            if ok:
                self._last_push_at = time.time()
                self._last_render_sig = sig

        out: dict[str, Any] = {
            "ok": ok,
            "mode": use_mode,
            "metrics": safe_metrics,
            "preview_b64": preview_b64,
        }
        if err:
            out["error"] = err
        return out

    def _worker_loop(self) -> None:
        first = True
        while not self._stop_event.is_set():
            with self._lock:
                mode = self._mode
                interval = self._interval
            t0 = time.monotonic()
            try:
                self.push_once(mode=mode, force=first)
                first = False
            except Exception as exc:
                with self._lock:
                    self._last_error = str(exc)
            elapsed = time.monotonic() - t0
            wait_for = max(0.5, interval - elapsed)
            self._stop_event.wait(wait_for)

    def start(self, mode: str = "auto", interval: float = 3.0, auto_notify: bool | None = None) -> dict[str, Any]:
        """Start (or reconfigure) the background dashboard pusher thread."""
        use_mode = (mode or "auto").lower().strip()
        if use_mode not in VALID_MODES:
            raise ValueError(f"mode must be one of {VALID_MODES}, got {mode!r}")
        use_interval = max(1.0, min(60.0, float(interval)))

        with self._lock:
            if use_mode != self._mode:
                self._last_render_sig = None
            self._mode = use_mode
            self._interval = use_interval
            if auto_notify is not None:
                self._auto_notify = bool(auto_notify)
            already_running = self._thread is not None and self._thread.is_alive()

        if not already_running:
            self._stop_event.clear()
            th = threading.Thread(target=self._worker_loop, name="minitoo-dashboard", daemon=True)
            with self._lock:
                self._thread = th
            th.start()
        return self.status()

    def stop(self) -> dict[str, Any]:
        """Stop the background dashboard pusher thread."""
        self._stop_event.set()
        with self._lock:
            th = self._thread
            self._thread = None
        if th is not None and th.is_alive():
            th.join(timeout=2.5)
        return self.status()

    def status(self) -> dict[str, Any]:
        """Return current dashboard state, latest metrics, and base64 PNG preview."""
        with self._lock:
            running = self._thread is not None and self._thread.is_alive()
            metrics = dict(self._last_metrics) if self._last_metrics else {}
            return {
                "running": running,
                "mode": self._mode,
                "interval": self._interval,
                "auto_notify": self._auto_notify,
                "metrics": metrics,
                "preview_b64": self._last_preview_b64,
                "last_push_at": self._last_push_at,
                "last_error": self._last_error,
            }
