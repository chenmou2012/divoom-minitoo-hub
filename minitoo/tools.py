"""Productivity tools, notifications, power schedules, and GameTypeV5 controls for Divoom MiniToo."""

from __future__ import annotations

import time
from typing import Any

from .protocol import (
    CMD_ANCS_NOTIFY,
    CMD_ANCS_PIC,
    CMD_GAME_KEY_DOWN,
    CMD_GAME_KEY_UP,
    CMD_GAME_SHARK,
    CMD_GET_TOOL,
    CMD_POWER_SCHEDULE,
    CMD_RESET_NOTIFY,
    CMD_SET_GAME,
    CMD_SET_TOOL,
    make_frame,
    make_json_frame,
    u16le,
)

# Constant.NOTIFICATION enum codes used in 0x50 (SPP_SET_ANDROID_ANCS).
NOTIFICATION_ICONS: dict[int, str] = {
    0: "Kakao",
    1: "Instagram",
    2: "Snapchat",
    3: "Facebook",
    4: "Twitter",
    5: "Incoming Call",
    6: "Missed Call",
    7: "WhatsApp",
    8: "SMS / MMS",
    9: "Skype",
    10: "LINE",
    11: "WeChat",
    12: "QQ",
    13: "Divoom",
    14: "Viber",
    15: "Messenger",
    16: "OK",
    17: "VK",
    18: "Telegram",
    19: "TikTok",
    20: "Discord",
    21: "GroupMe",
    22: "Douyin",
    23: "TamTam",
}

# GameTypeV5 built-in games (gameId = adapterIndex + 1 in GameHorizontalMainFragment).
GAMES: dict[int, str] = {
    1: "Slot",
    2: "Dice",
    3: "8-Ball",
    4: "Catch",
    5: "Little Bird",
    6: "Snake",
    7: "Racing Car",
    8: "Rubbish Sort",
    9: "Game 10",
    10: "Game 11",
    11: "Game 12",
    12: "Game 13",
    13: "Game 14",
    14: "Game 15",
    15: "Game 16",
}

GAME_KEYS: dict[int, str] = {
    1: "left",
    2: "right",
    3: "up",
    4: "down",
    5: "action",
}

DELAY_POWER_OFF_OPTIONS: tuple[int, ...] = (0, 900, 1800, 3600, 5400, 7200)

POWER_SLOT_COUNT = 9

TOOL_STOPWATCH = 0
TOOL_SCOREBOARD = 1
TOOL_NOISE = 2
TOOL_COUNTDOWN = 3


def _truncate_utf8(text: str, max_bytes: int = 128) -> bytes:
    """Encode text as UTF-8 and truncate cleanly at a character boundary."""
    raw = text.encode("utf-8")
    if len(raw) <= max_bytes:
        return raw
    out = bytearray()
    for ch in text:
        encoded = ch.encode("utf-8")
        if len(out) + len(encoded) > max_bytes:
            break
        out.extend(encoded)
    return bytes(out)


def _match_tool_reply(sub_cmd: int):
    def _matcher(rx: dict[str, Any]) -> bool:
        data = rx.get("data") or b""
        return rx.get("orig_cmd") == CMD_GET_TOOL and len(data) >= 1 and data[0] == sub_cmd

    return _matcher


def _match_json_cmd(command: str):
    def _matcher(rx: dict[str, Any]) -> bool:
        payload = rx.get("json")
        if isinstance(payload, dict) and payload.get("Command") == command:
            return True
        return False

    return _matcher


def _empty_power_slots() -> list[dict[str, Any]]:
    return [
        {
            "slot": i,
            "enable": False,
            "mode": 0,
            "hour": 0,
            "minute": 0,
            "week_mask": 0,
            "rgb": [255, 255, 255],
        }
        for i in range(POWER_SLOT_COUNT)
    ]


class ToolsController:
    """Controller for MiniToo tools (#10-#17) over Classic Bluetooth RFCOMM."""

    NOTIFICATION_ICONS = NOTIFICATION_ICONS
    GAMES = GAMES
    GAME_KEYS = GAME_KEYS
    DELAY_POWER_OFF_OPTIONS = DELAY_POWER_OFF_OPTIONS

    def __init__(self, transport: Any) -> None:
        self.transport = transport

    # ------------------------------------------------------------------
    # #10 Notifications (0x50, 0x3C, 0x84)
    # ------------------------------------------------------------------
    def send_notification(self, icon_code: int, text: str = "") -> dict[str, Any]:
        """Push an ANCS-style notification icon and optional UTF-8 text (<=128B)."""
        code = int(icon_code)
        if not 0 <= code <= 24:
            raise ValueError(f"icon_code must be in 0..24, got {icon_code}")
        msg = _truncate_utf8(text or "", 128)
        body = bytes([code, len(msg)]) + msg
        self.transport.send_cmd(CMD_ANCS_NOTIFY, body)
        return {
            "ok": True,
            "icon_code": code,
            "icon_name": NOTIFICATION_ICONS.get(code, "Custom"),
            "text": msg.decode("utf-8"),
        }

    def set_notification_color(self, index: int, r: int, g: int, b: int) -> dict[str, Any]:
        """Set notification icon background/accent RGB color via 0x3C."""
        idx = int(index)
        if not 0 <= idx <= 255:
            raise ValueError(f"index must be in 0..255, got {index}")
        rgb = [max(0, min(255, int(c))) for c in (r, g, b)]
        self.transport.send_cmd(CMD_ANCS_PIC, bytes([idx, rgb[0], rgb[1], rgb[2]]))
        return {"ok": True, "index": idx, "rgb": rgb}

    def reset_notifications(self) -> dict[str, Any]:
        """Reset all custom notification icons on the device via 0x84."""
        self.transport.send_cmd(CMD_RESET_NOTIFY, b"")
        return {"ok": True}

    # ------------------------------------------------------------------
    # #11 Stopwatch (0x71 / 0x72, sub = 0)
    # ------------------------------------------------------------------
    def get_stopwatch(self) -> dict[str, Any]:
        """Query stopwatch status via 0x71 [0]."""
        frame = make_frame(CMD_GET_TOOL, bytes([TOOL_STOPWATCH]))
        rx = self.transport.request(frame, _match_tool_reply(TOOL_STOPWATCH))
        if not rx or len(rx.get("data") or b"") < 2:
            return {"ok": False, "status": 0}
        return {"ok": True, "status": int(rx["data"][1])}

    def set_stopwatch(self, status: int) -> dict[str, Any]:
        """Control stopwatch (0=pause/stop, 1=start, 2=reset) via 0x72 [0, status]."""
        val = int(status) & 0xFF
        self.transport.send_cmd(CMD_SET_TOOL, bytes([TOOL_STOPWATCH, val]))
        return {"ok": True, "status": val}

    # ------------------------------------------------------------------
    # #12 Countdown timer (0x71 / 0x72, sub = 3)
    # ------------------------------------------------------------------
    def get_countdown(self) -> dict[str, Any]:
        """Query countdown timer state via 0x71 [3]."""
        frame = make_frame(CMD_GET_TOOL, bytes([TOOL_COUNTDOWN]))
        rx = self.transport.request(frame, _match_tool_reply(TOOL_COUNTDOWN))
        data = rx.get("data") if rx else b""
        if not rx or len(data) < 4:
            return {"ok": False, "on_off": 0, "minutes": 0, "seconds": 0}
        # Per u.java:786: device byte 0 -> status=1 (running/enabled), non-zero -> 0
        on_off = 1 if data[1] == 0 else 0
        return {
            "ok": True,
            "on_off": on_off,
            "minutes": int(data[2]),
            "seconds": int(data[3]),
        }

    def set_countdown(self, on_off: int, minutes: int, seconds: int) -> dict[str, Any]:
        """Set and start/stop countdown timer via 0x72 [3, on_off, minutes, seconds]."""
        flag = 1 if on_off else 0
        mins = max(0, min(255, int(minutes)))
        secs = max(0, min(59, int(seconds)))
        self.transport.send_cmd(CMD_SET_TOOL, bytes([TOOL_COUNTDOWN, flag, mins, secs]))
        return {"ok": True, "on_off": flag, "minutes": mins, "seconds": secs}

    # ------------------------------------------------------------------
    # #13 Scoreboard (0x71 / 0x72, sub = 1)
    # ------------------------------------------------------------------
    def get_scoreboard(self) -> dict[str, Any]:
        """Query red/blue scoreboard values via 0x71 [1]."""
        frame = make_frame(CMD_GET_TOOL, bytes([TOOL_SCOREBOARD]))
        rx = self.transport.request(frame, _match_tool_reply(TOOL_SCOREBOARD))
        data = rx.get("data") if rx else b""
        if not rx or len(data) < 6:
            return {"ok": False, "red": 0, "blue": 0}
        red = int.from_bytes(data[2:4], "little", signed=False)
        blue = int.from_bytes(data[4:6], "little", signed=False)
        return {"ok": True, "red": red, "blue": blue}

    def set_scoreboard(self, on_off: int, red: int, blue: int) -> dict[str, Any]:
        """Show/update scoreboard via 0x72 [1, on_off, rL, rH, bL, bH]."""
        flag = 1 if on_off else 0
        r_score = max(0, min(999, int(red)))
        b_score = max(0, min(999, int(blue)))
        body = bytes([TOOL_SCOREBOARD, flag]) + u16le(r_score) + u16le(b_score)
        self.transport.send_cmd(CMD_SET_TOOL, body)
        return {"ok": True, "on_off": flag, "red": r_score, "blue": b_score}

    # ------------------------------------------------------------------
    # #14 Noise meter (0x71 / 0x72, sub = 2)
    # ------------------------------------------------------------------
    def get_noise_meter(self) -> dict[str, Any]:
        """Query noise meter status via 0x71 [2]."""
        frame = make_frame(CMD_GET_TOOL, bytes([TOOL_NOISE]))
        rx = self.transport.request(frame, _match_tool_reply(TOOL_NOISE))
        data = rx.get("data") if rx else b""
        if not rx or len(data) < 2:
            return {"ok": False, "enabled": False, "status": 0}
        enabled = data[1] == 1
        return {"ok": True, "enabled": enabled, "status": 1 if enabled else 0}

    def set_noise_meter(self, enabled: bool) -> dict[str, Any]:
        """Enable (mode=1) or disable (mode=2) noise meter via 0x72 [2, mode]."""
        mode = 1 if enabled else 2
        self.transport.send_cmd(CMD_SET_TOOL, bytes([TOOL_NOISE, mode]))
        return {"ok": True, "enabled": bool(enabled), "mode": mode}

    # ------------------------------------------------------------------
    # #15 Scheduled power on/off (0x1F, 9 slots)
    # ------------------------------------------------------------------
    def get_power_schedules(self) -> list[dict[str, Any]]:
        """Query all 9 power schedule slots via 0x1F [0]."""
        frame = make_frame(CMD_POWER_SCHEDULE, bytes([0]))
        rx = self.transport.request(
            frame,
            lambda r: r.get("orig_cmd") == CMD_POWER_SCHEDULE,
        )
        data = (rx.get("data") or b"") if rx else b""
        if not data:
            return _empty_power_slots()
        slots: list[dict[str, Any]] = []
        for idx in range(POWER_SLOT_COUNT):
            off = idx * 8
            if off + 8 <= len(data):
                chunk = data[off : off + 8]
                slots.append(
                    {
                        "slot": idx,
                        "enable": chunk[0] == 1,
                        "mode": int(chunk[1]),
                        "hour": int(chunk[2]),
                        "minute": int(chunk[3]),
                        "week_mask": int(chunk[4]),
                        "rgb": [int(chunk[5]), int(chunk[6]), int(chunk[7])],
                    }
                )
            else:
                slots.append(
                    {
                        "slot": idx,
                        "enable": False,
                        "mode": 0,
                        "hour": 0,
                        "minute": 0,
                        "week_mask": 0,
                        "rgb": [255, 255, 255],
                    }
                )
        return slots

    def set_power_schedule(
        self,
        slot: int,
        enable: bool,
        mode: int,
        hour: int,
        minute: int,
        week_mask: int,
        rgb: tuple[int, int, int] | list[int] = (255, 255, 255),
    ) -> dict[str, Any]:
        """Configure one power schedule slot (0..8) via 0x1F [1, ...].

        mode: 0=off, 1=on.
        week_mask: bit0=Sun, bit1=Mon, bit2=Tue, bit3=Wed, bit4=Thu, bit5=Fri, bit6=Sat.
        """
        slot_idx = int(slot)
        if not 0 <= slot_idx < POWER_SLOT_COUNT:
            raise ValueError(f"slot must be in 0..{POWER_SLOT_COUNT - 1}, got {slot}")
        mode_val = 1 if mode else 0
        hr = max(0, min(23, int(hour)))
        mn = max(0, min(59, int(minute)))
        wm = int(week_mask) & 0x7F
        r, g, b = (max(0, min(255, int(c))) for c in rgb)
        body = bytes([1, slot_idx, 1 if enable else 0, mode_val, hr, mn, wm, r, g, b])
        self.transport.send_cmd(CMD_POWER_SCHEDULE, body)
        return {
            "ok": True,
            "slot": slot_idx,
            "enable": bool(enable),
            "mode": mode_val,
            "hour": hr,
            "minute": mn,
            "week_mask": wm,
            "rgb": [r, g, b],
        }

    # ------------------------------------------------------------------
    # #16 Delay power-off (SPP_JSON Device/Get|SetDelayPowerOff)
    # ------------------------------------------------------------------
    def get_delay_power_off(self) -> dict[str, Any]:
        """Query delayed shutdown timer (seconds) via Device/GetDelayPowerOff."""
        frame = make_json_frame({"Command": "Device/GetDelayPowerOff"})
        rx = self.transport.request(frame, _match_json_cmd("Device/GetDelayPowerOff"))
        payload = rx.get("json") if rx else None
        if not isinstance(payload, dict):
            return {"ok": False, "DelayPowerOff": 0}
        return {"ok": True, "DelayPowerOff": int(payload.get("DelayPowerOff", 0)), "raw": payload}

    def set_delay_power_off(self, seconds: int) -> dict[str, Any]:
        """Set delayed shutdown timer (0/900/1800/3600/5400/7200 seconds)."""
        sec = int(seconds)
        if sec not in DELAY_POWER_OFF_OPTIONS:
            raise ValueError(
                f"seconds must be one of {DELAY_POWER_OFF_OPTIONS}, got {seconds}"
            )
        self.transport.send_json({"Command": "Device/SetDelayPowerOff", "DelayPowerOff": sec})
        return {"ok": True, "DelayPowerOff": sec}

    # ------------------------------------------------------------------
    # #17 Games (GameTypeV5, SupportMultiGameKey: 0xA0, 0x17, 0x21, 0x88)
    # ------------------------------------------------------------------
    def enter_game(self, game_id: int) -> dict[str, Any]:
        """Enter built-in GameTypeV5 game (1..15) via 0xA0 [1, game_id]."""
        gid = int(game_id)
        if not 1 <= gid <= 15:
            raise ValueError(f"game_id must be in 1..15, got {game_id}")
        self.transport.send_cmd(CMD_SET_GAME, bytes([1, gid]))
        return {"ok": True, "game_id": gid, "name": GAMES.get(gid, f"Game {gid}")}

    def exit_game(self) -> dict[str, Any]:
        """Exit game mode via 0xA0 [0, 0]."""
        self.transport.send_cmd(CMD_SET_GAME, bytes([0, 0]))
        return {"ok": True}

    def game_key_down(self, key_code: int) -> dict[str, Any]:
        """Send game key press via 0x17 [key_code] (1=L,2=R,3=U,4=D,5=Action)."""
        code = int(key_code)
        if code not in GAME_KEYS:
            raise ValueError(f"key_code must be one of {tuple(GAME_KEYS)}, got {key_code}")
        self.transport.send_cmd(CMD_GAME_KEY_DOWN, bytes([code]))
        return {"ok": True, "key_code": code, "key": GAME_KEYS[code], "action": "down"}

    def game_key_up(self, key_code: int) -> dict[str, Any]:
        """Send game key release via 0x21 [key_code] (1=L,2=R,3=U,4=D,5=Action)."""
        code = int(key_code)
        if code not in GAME_KEYS:
            raise ValueError(f"key_code must be one of {tuple(GAME_KEYS)}, got {key_code}")
        self.transport.send_cmd(CMD_GAME_KEY_UP, bytes([code]))
        return {"ok": True, "key_code": code, "key": GAME_KEYS[code], "action": "up"}

    def game_key_tap(self, key_code: int, hold: float = 0.06) -> dict[str, Any]:
        """Press and release a game key with a short hold duration."""
        self.game_key_down(key_code)
        if hold and hold > 0:
            time.sleep(hold)
        self.game_key_up(key_code)
        code = int(key_code)
        return {"ok": True, "key_code": code, "key": GAME_KEYS[code], "hold": hold}

    def game_start_or_shake(self) -> dict[str, Any]:
        """Trigger game Start / Go / Shake action via 0x88."""
        self.transport.send_cmd(CMD_GAME_SHARK, b"")
        return {"ok": True}
