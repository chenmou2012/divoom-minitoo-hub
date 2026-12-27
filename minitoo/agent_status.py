"""Retro pixel-art AI companion animations & notification bridge for Divoom MiniToo."""

from __future__ import annotations

import base64
import io
import math
import threading
import time
from typing import Any

from PIL import Image, ImageDraw

from .dashboard import _draw_pixel_text, _pixel_text_width
from .media import encode_zstd_payload
from .protocol import CMD_NEW_GIF

STATES: tuple[str, ...] = (
    "idle",
    "thinking",
    "coding",
    "running",
    "waiting",
    "success",
    "error",
)

DEFAULT_NOTIFY_STATES = frozenset({"success", "error", "waiting"})

BG = (10, 12, 18)
CRT_BG = (16, 20, 30)
CRT_FRAME = (46, 54, 74)
CRT_HIGHLIGHT = (82, 94, 122)
WHITE = (240, 245, 255)
AMBER = (255, 176, 32)
AMBER_SOFT = (255, 214, 112)
MINT = (44, 229, 167)
CYAN = (84, 166, 255)
CORAL = (255, 91, 110)
MUTED = (112, 122, 144)

STATE_META: dict[str, dict[str, Any]] = {
    "idle": {"color": MINT, "label": "IDLE", "speed_ms": 260},
    "thinking": {"color": AMBER, "label": "THINKING", "speed_ms": 170},
    "coding": {"color": CYAN, "label": "CODING", "speed_ms": 140},
    "running": {"color": AMBER_SOFT, "label": "RUNNING", "speed_ms": 130},
    "waiting": {"color": AMBER, "label": "WAITING", "speed_ms": 220},
    "success": {"color": MINT, "label": "SUCCESS", "speed_ms": 160},
    "error": {"color": CORAL, "label": "ERROR", "speed_ms": 140},
}


def _draw_cat_bot_shell(
    draw: ImageDraw.ImageDraw,
    accent: tuple[int, int, int],
    *,
    ox: int = 0,
    oy: int = 0,
    pulse: int = 0,
) -> None:
    """Draw a cute retro CRT cat-bot housing centered around the upper 128x100 area."""
    dim = (accent[0] // 5, accent[1] // 5, accent[2] // 5)
    # Cat ears
    left_ear = [(26 + ox, 34 + oy), (30 + ox, 14 + oy), (48 + ox, 28 + oy)]
    right_ear = [(102 + ox, 34 + oy), (98 + ox, 14 + oy), (80 + ox, 28 + oy)]
    draw.polygon(left_ear, fill=CRT_FRAME, outline=accent)
    draw.polygon(right_ear, fill=CRT_FRAME, outline=accent)
    # Inner ear accent triangles
    draw.polygon([(31 + ox, 30 + oy), (33 + ox, 20 + oy), (42 + ox, 28 + oy)], fill=dim)
    draw.polygon([(97 + ox, 30 + oy), (95 + ox, 20 + oy), (86 + ox, 28 + oy)], fill=dim)

    # Outer bezel
    x0, y0, x1, y1 = 18 + ox, 28 + oy, 110 + ox, 92 + oy
    draw.rounded_rectangle([x0 - 2, y0 - 2, x1 + 2, y1 + 2], radius=12, fill=dim)
    draw.rounded_rectangle([x0, y0, x1, y1], radius=10, fill=CRT_FRAME, outline=accent, width=2)
    # Inner CRT glass
    draw.rounded_rectangle([x0 + 6, y0 + 6, x1 - 6, y1 - 6], radius=6, fill=CRT_BG, outline=(28, 34, 48), width=1)
    # Tiny glass reflection corner
    draw.line([(x0 + 10, y0 + 11), (x0 + 18, y0 + 11)], fill=(48, 58, 78), width=2)
    # Status LED pixel on top forehead bezel
    led_col = accent if pulse % 2 == 0 else WHITE
    draw.rectangle([62 + ox, y0 + 1, 66 + ox, y0 + 3], fill=led_col)


def _draw_status_pill(draw: ImageDraw.ImageDraw, label: str, accent: tuple[int, int, int], frame_idx: int) -> None:
    """Draw the crisp bottom status label bar."""
    draw.rectangle([8, 102, 119, 121], fill=CRT_BG, outline=accent, width=1)
    tw = _pixel_text_width(label, scale=1, spacing=2)
    tx = (128 - tw) // 2
    _draw_pixel_text(draw, tx, 108, label, accent, scale=1, spacing=2)
    # Tiny animated corner heartbeat pixel
    if frame_idx % 2 == 0:
        draw.rectangle([12, 109, 14, 113], fill=accent)
        draw.rectangle([113, 109, 115, 113], fill=accent)


def _render_idle_frame(i: int) -> Image.Image:
    img = Image.new("RGB", (128, 128), BG)
    draw = ImageDraw.Draw(img)
    bob = [0, 0, 1, 2, 2, 1, 0, 0][i]
    _draw_cat_bot_shell(draw, MINT, oy=bob, pulse=i // 4)

    # Blink on frame 6
    if i == 6:
        draw.rectangle([38, 58 + bob, 52, 60 + bob], fill=MINT)
        draw.rectangle([76, 58 + bob, 90, 60 + bob], fill=MINT)
    else:
        draw.rounded_rectangle([39, 49 + bob, 51, 65 + bob], radius=3, fill=MINT)
        draw.rounded_rectangle([77, 49 + bob, 89, 65 + bob], radius=3, fill=MINT)
        # Eye sparkle pixels
        draw.rectangle([42, 52 + bob, 45, 55 + bob], fill=WHITE)
        draw.rectangle([80, 52 + bob, 83, 55 + bob], fill=WHITE)

    # Cute cat smile
    draw.point([(58, 71 + bob), (59, 72 + bob), (60, 72 + bob), (61, 71 + bob), (62, 70 + bob), (63, 71 + bob), (64, 72 + bob), (65, 72 + bob), (66, 71 + bob)], fill=MINT)

    # Floating subtle Zzz pixel on frames 2..5
    if 2 <= i <= 5:
        zy = 22 - (i - 2) * 3
        _draw_pixel_text(draw, 106, max(4, zy), "Z", MUTED, scale=1)

    _draw_status_pill(draw, "IDLE", MINT, i)
    return img


def _render_thinking_frame(i: int) -> Image.Image:
    img = Image.new("RGB", (128, 128), BG)
    draw = ImageDraw.Draw(img)
    _draw_cat_bot_shell(draw, AMBER, pulse=i)

    # Curious shifting pupils
    shift = [-4, -3, -1, 1, 4, 3, 1, -1][i]
    for ex in (40, 78):
        draw.rounded_rectangle([ex, 48, ex + 12, 64], radius=3, fill=CRT_BG, outline=AMBER, width=2)
        draw.rectangle([ex + 4 + (shift // 2), 53, ex + 8 + (shift // 2), 59], fill=AMBER_SOFT)

    # Thinking mouth line
    draw.rectangle([57, 72, 71, 74], fill=AMBER)

    # Orbiting thought dots around top-right ear
    for d in range(3):
        ang = (i / 8.0 + d / 3.0) * math.tau
        px = int(108 + math.cos(ang) * 9)
        py = int(18 + math.sin(ang) * 6)
        r = 3 if d == 0 else 2
        draw.ellipse([px - r, py - r, px + r, py + r], fill=AMBER if d == 0 else AMBER_SOFT)

    # Tiny floating '?' glyph
    _draw_pixel_text(draw, 60, 4 + (i % 2), "?", AMBER_SOFT, scale=2)
    _draw_status_pill(draw, "THINKING", AMBER, i)
    return img


def _render_coding_frame(i: int) -> Image.Image:
    img = Image.new("RGB", (128, 128), BG)
    draw = ImageDraw.Draw(img)
    _draw_cat_bot_shell(draw, CYAN, pulse=i)

    # Focused visor eyes scanning code lines
    scan = [0, 1, 2, 3, 2, 1, 0, -1][i]
    draw.rectangle([34, 46, 54, 54], fill=CYAN)
    draw.rectangle([74, 46, 94, 54], fill=CYAN)
    draw.rectangle([38 + scan, 48, 43 + scan, 52], fill=WHITE)
    draw.rectangle([78 + scan, 48, 83 + scan, 52], fill=WHITE)

    # Scrolling mini terminal code lines inside lower CRT
    line_specs = (
        (MINT, 24),
        (CYAN, 40),
        (AMBER, 30),
        (WHITE, 46),
        (MINT, 20),
    )
    for row in range(3):
        col, width = line_specs[(i + row) % len(line_specs)]
        y = 62 + row * 7
        draw.rectangle([32, y, 32 + width, y + 3], fill=col)
    # Blinking cursor block
    if i % 2 == 0:
        draw.rectangle([82, 76, 87, 80], fill=MINT)

    # Cute animated typing paws
    left_paw_y = 90 + (0 if i % 2 == 0 else 2)
    right_paw_y = 90 + (2 if i % 2 == 0 else 0)
    draw.rounded_rectangle([34, left_paw_y, 50, left_paw_y + 7], radius=3, fill=CRT_FRAME, outline=CYAN, width=1)
    draw.rounded_rectangle([78, right_paw_y, 94, right_paw_y + 7], radius=3, fill=CRT_FRAME, outline=CYAN, width=1)

    _draw_status_pill(draw, "CODING", CYAN, i)
    return img


def _render_running_frame(i: int) -> Image.Image:
    img = Image.new("RGB", (128, 128), BG)
    draw = ImageDraw.Draw(img)
    _draw_cat_bot_shell(draw, AMBER_SOFT, pulse=i)

    # Crisp spinning 8-segment pixel ring inside CRT
    cx, cy, radius = 64, 56, 17
    for seg in range(8):
        ang = seg * (math.tau / 8.0) - math.pi / 2.0
        px = int(round(cx + math.cos(ang) * radius))
        py = int(round(cy + math.sin(ang) * radius))
        dist = (seg - i) % 8
        if dist == 0:
            col = WHITE
        elif dist == 1:
            col = AMBER_SOFT
        elif dist == 2:
            col = AMBER
        elif dist == 3:
            col = (140, 96, 24)
        else:
            col = (44, 48, 60)
        draw.ellipse([px - 4, py - 4, px + 4, py + 4], fill=col)

    # Animated progress bar below ring
    draw.rectangle([34, 79, 93, 83], fill=(32, 36, 48))
    bar_w = int(round(56 * ((i + 1) / 8.0)))
    draw.rectangle([36, 80, 36 + bar_w - 1, 82], fill=MINT)

    _draw_status_pill(draw, "RUNNING", AMBER_SOFT, i)
    return img


def _render_waiting_frame(i: int) -> Image.Image:
    img = Image.new("RGB", (128, 128), BG)
    draw = ImageDraw.Draw(img)
    glow = AMBER if i % 2 == 0 else AMBER_SOFT
    _draw_cat_bot_shell(draw, glow, pulse=i)

    # Big expectant eyes
    draw.rounded_rectangle([38, 48, 52, 66], radius=4, fill=glow)
    draw.rounded_rectangle([76, 48, 90, 66], radius=4, fill=glow)
    draw.rectangle([42, 52, 46, 56], fill=WHITE)
    draw.rectangle([80, 52, 84, 56], fill=WHITE)

    # Animated waiting dots '...'
    active = (i // 2) % 4
    for d in range(3):
        dx = 54 + d * 10
        col = WHITE if d < active else (58, 64, 78)
        draw.rectangle([dx, 74, dx + 5, 79], fill=col)

    # Raised waving badge on top-right
    if i % 2 == 0:
        draw.rectangle([104, 8, 120, 24], fill=AMBER, outline=WHITE, width=1)
        _draw_pixel_text(draw, 110, 13, "!", BG, scale=1)

    _draw_status_pill(draw, "WAITING", glow, i)
    return img


def _render_success_frame(i: int) -> Image.Image:
    img = Image.new("RGB", (128, 128), BG)
    draw = ImageDraw.Draw(img)
    oy = -2 if i in (1, 2) else 0
    _draw_cat_bot_shell(draw, MINT, oy=oy, pulse=i)

    # Expanding celebratory sparkle rays around CRT
    ray_dist = 4 + (i % 4) * 3
    for (rx, ry, dx, dy) in (
        (16, 20, -1, -1),
        (112, 20, 1, -1),
        (14, 60, -1, 0),
        (114, 60, 1, 0),
    ):
        sx = max(2, min(124, rx + dx * ray_dist))
        sy = max(2, min(96, ry + dy * ray_dist))
        col = WHITE if i % 2 == 0 else MINT
        draw.rectangle([sx - 1, sy - 1, sx + 1, sy + 1], fill=col)

    # Happy '^ ^' eyes and big crisp checkmark burst
    draw.line([(36, 56 + oy), (44, 48 + oy), (52, 56 + oy)], fill=WHITE, width=3)
    draw.line([(76, 56 + oy), (84, 48 + oy), (92, 56 + oy)], fill=WHITE, width=3)

    # Checkmark stroke animated in
    draw.line([(46, 70 + oy), (59, 81 + oy)], fill=MINT, width=5)
    if i >= 1:
        end_frac = min(1.0, (i + 1) / 4.0)
        ex = int(59 + (84 - 59) * end_frac)
        ey = int(81 + (60 - 81) * end_frac)
        draw.line([(59, 81 + oy), (ex, ey + oy)], fill=MINT, width=5)

    _draw_status_pill(draw, "SUCCESS", MINT, i)
    return img


def _render_error_frame(i: int) -> Image.Image:
    img = Image.new("RGB", (128, 128), BG)
    draw = ImageDraw.Draw(img)
    # Subtle horizontal alert shake
    ox = [-3, 3, -2, 2, 0, -1, 1, 0][i]
    border_col = CORAL if i % 2 == 0 else (255, 138, 148)
    _draw_cat_bot_shell(draw, border_col, ox=ox, pulse=i)

    # Pulsing alert border around entire frame
    if i % 2 == 0:
        draw.rectangle([1, 1, 126, 126], outline=CORAL, width=2)

    # Crisp 'X X' eyes
    for ex in (38 + ox, 76 + ox):
        draw.line([(ex, 48), (ex + 14, 62)], fill=CORAL, width=4)
        draw.line([(ex + 14, 48), (ex, 62)], fill=CORAL, width=4)

    # Zigzag error mouth
    pts = [(48 + ox, 76), (54 + ox, 72), (60 + ox, 77), (66 + ox, 72), (72 + ox, 77), (78 + ox, 73)]
    draw.line(pts, fill=WHITE, width=2)

    _draw_status_pill(draw, "ERROR", border_col, i)
    return img


_RENDERERS = {
    "idle": _render_idle_frame,
    "thinking": _render_thinking_frame,
    "coding": _render_coding_frame,
    "running": _render_running_frame,
    "waiting": _render_waiting_frame,
    "success": _render_success_frame,
    "error": _render_error_frame,
}


def render_state_frames(state: str, frame_count: int = 8) -> list[Image.Image]:
    """Generate an 8-frame 128x128 pixel-art animation for the given agent state."""
    key = state.lower().strip()
    if key not in _RENDERERS:
        raise ValueError(f"unknown state {state!r}; expected one of {STATES}")
    fn = _RENDERERS[key]
    return [fn(i % 8) for i in range(frame_count)]


def _image_to_b64_png(img: Image.Image) -> str:
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return base64.b64encode(buf.getvalue()).decode("ascii")


class AgentStatusController:
    """Display cute AI companion animations and optional notifications on Divoom MiniToo."""

    STATES = STATES

    def __init__(self, media_ctrl: Any, tools_ctrl: Any | None = None) -> None:
        self.media_ctrl = media_ctrl
        self.tools_ctrl = tools_ctrl
        self._lock = threading.Lock()
        self._state = "idle"
        self._message = ""
        self._icon = 13
        self._updated_at: float | None = None
        self._last_ok = True
        self._last_error: str | None = None
        self._preview_cache: dict[str, str] = {}
        self._payload_cache: dict[str, bytes] = {}
        self._preview_b64 = self._get_preview_b64("idle")

    def _get_preview_b64(self, state: str) -> str:
        if state not in self._preview_cache:
            frames = render_state_frames(state, frame_count=1)
            self._preview_cache[state] = _image_to_b64_png(frames[0])
        return self._preview_cache[state]

    def _get_zstd_payload(self, state: str) -> bytes:
        if state not in self._payload_cache:
            frames = render_state_frames(state, frame_count=8)
            raw_frames = [im.convert("RGB").tobytes("raw", "RGB") for im in frames]
            speed_ms = int(STATE_META[state]["speed_ms"])
            self._payload_cache[state] = encode_zstd_payload(
                raw_frames,
                size=128,
                speed=speed_ms,
                level=17,
                window_log=17,
            )
        return self._payload_cache[state]

    def set_state(
        self,
        state: str,
        message: str = "",
        notify: bool | None = None,
        icon: int = 13,
    ) -> dict[str, Any]:
        """Push the state's looping pixel-art animation to MiniToo and optionally notify."""
        key = (state or "idle").lower().strip()
        if key not in STATES:
            raise ValueError(f"state must be one of {STATES}, got {state!r}")

        msg = str(message or "")
        should_notify = (key in DEFAULT_NOTIFY_STATES) if notify is None else bool(notify)
        icon_code = max(0, min(24, int(icon)))
        preview_b64 = self._get_preview_b64(key)
        payload = self._get_zstd_payload(key)

        ok = False
        err: str | None = None
        try:
            transport = getattr(self.media_ctrl, "transport", None)
            if transport is None:
                raise RuntimeError("transport unavailable")
            res = transport.stream_chunked(CMD_NEW_GIF, payload, delay=0.012)
            ok = bool(res.get("ok", True)) if isinstance(res, dict) else True
            if not ok:
                err = str(res)
        except Exception as exc:
            ok = False
            err = str(exc)

        notified = False
        if should_notify and msg and self.tools_ctrl is not None:
            if ok:
                time.sleep(0.4)
            try:
                self.tools_ctrl.send_notification(icon_code, msg)
                notified = True
            except Exception as exc:
                err = err or f"notify failed: {exc}"

        now = time.time()
        with self._lock:
            self._state = key
            self._message = msg
            self._icon = icon_code
            self._updated_at = now
            self._preview_b64 = preview_b64
            self._last_ok = ok
            self._last_error = err

        out: dict[str, Any] = {
            "ok": ok,
            "state": key,
            "message": msg,
            "icon": icon_code,
            "notified": notified,
            "updated_at": now,
            "preview_b64": preview_b64,
            "available_states": list(STATES),
        }
        if err:
            out["error"] = err
        return out

    def get_status(self) -> dict[str, Any]:
        """Return current AI companion state, preview PNG base64, and available states."""
        with self._lock:
            return {
                "state": self._state,
                "message": self._message,
                "icon": self._icon,
                "updated_at": self._updated_at,
                "preview_b64": self._preview_b64,
                "available_states": list(STATES),
                "ok": self._last_ok,
                "error": self._last_error,
            }
