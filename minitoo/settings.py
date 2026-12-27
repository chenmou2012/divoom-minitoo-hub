"""System settings, display config, hardware toggles, and maintenance for Divoom MiniToo."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Callable

from .protocol import (
    CMD_EXT,
    CMD_GET_AUTO_POWER_OFF,
    CMD_JSON,
    CMD_LIGHT_BRIGHT,
    CMD_SET_AUTO_POWER_OFF,
    CMD_SET_TEMP_TYPE,
    CMD_SET_TIME,
    CMD_SONG_DIS_CTRL,
    CMD_SYS_BRIGHT,
    EXT_AUTO_CONNECT,
    EXT_GET_SYS_TIME,
    EXT_LANGUAGE,
    EXT_SAVE_VOL,
    EXT_SCREEN_CTRL,
    make_ext_frame,
    make_frame,
    make_json_frame,
    u16le,
)

# Exact order from SysConfigModel.java:37-54 (indices 0..17)
LANGUAGES: dict[int, str] = {
    0: "English",
    1: "简体中文",
    2: "繁體中文",
    3: "日本語",
    4: "Deutsch",
    5: "ภาษาไทย",
    6: "Русский",
    7: "한국어",
    8: "Tiếng Việt",
    9: "Français",
    10: "Türkçe",
    11: "Español",
    12: "Português",
    13: "Bahasa Indonesia",
    14: "Italiano",
    15: "Україна",
    16: "Svenska",
    17: "Dansk",
}

# Exact order from WifiSysSettingsFragment.java:810-815 (MiniToo has f16514U=false -> 0..5 only)
DATE_FORMATS: dict[int, str] = {
    0: "yyyy-mm-dd",
    1: "dd-mm-yyyy",
    2: "mm-dd-yyyy",
    3: "yyyy.mm.dd",
    4: "dd.mm.yyyy",
    5: "mm.dd.yyyy",
}

# Seconds; 0 means always on (WifiSysLockScreenFragment.java)
LOCK_TIMES: tuple[int, ...] = (0, 30, 60, 180, 300, 600)

# Minutes; 0 means never auto power off (WifiSysSettingsAdapter.java itemType=36)
AUTO_OFF_MINS: tuple[int, ...] = (0, 30, 60, 180, 360, 720)

# Mapping from device-initiated Sys/DevUpdateConf JSON keys -> Sys/SetConf keys
# (SysConfigModel.java:114-130)
_DEV_UPDATE_FIELD_MAP: dict[str, str] = {
    "Time24Flag": "Time24Flag",
    "TemperatureMode": "TemperatureMode",
    "DateFormat": "DateFormat",
    "NotificationSound": "NotificationSound",
    "OnOffVolume": "OnOffVolume",
    "BluetoothAutoConnect": "BluetoothAutoConnect",
    "AutoPowerOff": "AutoPowerOff",
    "Language": "Language",
    "LTime": "LockScreenTime",
    "SProt": "ScreenProtection",
    "GyrateAngle": "GyrateAngle",
    "MirrorFlag": "MirrorFlag",
}


def _clamp(value: int, low: int, high: int) -> int:
    return max(low, min(high, int(value)))


def _match_cmd(frame: dict[str, Any], cmd: int) -> bool:
    return frame.get("orig_cmd") == cmd or frame.get("cmd") == cmd


def _match_ext(frame: dict[str, Any], ext_cmd: int, min_len: int = 2) -> bool:
    data: bytes = frame.get("data") or b""
    return _match_cmd(frame, CMD_EXT) and len(data) >= min_len and data[0] == ext_cmd


def _extract_json(frame: dict[str, Any]) -> dict[str, Any] | None:
    payload = frame.get("json")
    if isinstance(payload, dict):
        return payload
    if _match_cmd(frame, CMD_JSON):
        import json

        data: bytes = frame.get("data") or b""
        if data:
            try:
                parsed = json.loads(data.decode("utf-8"))
                if isinstance(parsed, dict):
                    return parsed
            except (UnicodeDecodeError, json.JSONDecodeError):
                return None
    return None


class SettingsController:
    """Controls MiniToo system settings, display config, and maintenance commands."""

    def __init__(self, transport: Any, state: Any) -> None:
        self.transport = transport
        self.state = state
        self._listener: Callable[[dict[str, Any]], None] | None = None

    # ------------------------------------------------------------------
    # Generic Sys/SetConf helper
    # ------------------------------------------------------------------

    def apply_sys_conf(self, patch: dict[str, Any]) -> dict[str, Any]:
        """Merge *patch* into persisted sys_conf and send full Sys/SetConf over BT JSON."""
        merged = dict(self.state.update_sys_conf(patch))
        payload = dict(merged)
        payload["Command"] = "Sys/SetConf"
        self.transport.send_json(payload)
        return merged

    # ------------------------------------------------------------------
    # Display & brightness
    # ------------------------------------------------------------------

    def set_brightness(self, level: int, binary: bool = False) -> dict[str, Any]:
        """Set display brightness (0..100).

        Uses ``Channel/SetBrightness`` JSON by default (matching WifiChannelModel.o0),
        or ``SPP_SET_SYSTEM_BRIGHT`` (0x74) when ``binary=True``.
        """
        clamped = _clamp(level, 0, 100)
        self.state.set_meta("brightness", clamped)
        if binary:
            self.transport.send_cmd(CMD_SYS_BRIGHT, bytes([clamped]))
        else:
            self.transport.send_json(
                {"Command": "Channel/SetBrightness", "Brightness": clamped}
            )
        return {"Brightness": clamped, "binary": binary}

    def set_light_brightness(self, level: int) -> None:
        """Set lamp/light adjust level (0..100) via binary opcode 0x32."""
        clamped = _clamp(level, 0, 100)
        self.transport.send_cmd(CMD_LIGHT_BRIGHT, bytes([clamped]))

    def set_screen_on(self, on: bool) -> None:
        """Turn the MiniToo screen on or off via 0xBD 0x2F (SPP_SECOND_OPEN_SCREEN_CTRL)."""
        self.transport.send_ext(EXT_SCREEN_CTRL, bytes([1 if on else 0]))

    def get_screen_on(self, timeout: float = 3.0) -> bool | None:
        """Query current screen on/off state via 0xBD 0x2F 0x02."""
        frame = make_ext_frame(EXT_SCREEN_CTRL, bytes([0x02]))
        resp = self.transport.request(
            frame,
            lambda f: _match_ext(f, EXT_SCREEN_CTRL, min_len=2),
            timeout=timeout,
        )
        if resp is None:
            return None
        return bool(resp["data"][1])

    # ------------------------------------------------------------------
    # Time & localization
    # ------------------------------------------------------------------

    @staticmethod
    def build_time_frame(dt: datetime | None = None) -> bytes:
        """Build 8-byte binary SPP_SET_SYSTEM_TIME (0x18) frame (CmdManager.X0).

        Byte layout: [yy, century, month, day, hour, minute, second, week(0=Sun..6=Sat)].
        """
        now = dt or datetime.now()
        week_sun0 = (now.weekday() + 1) % 7
        body = bytes(
            [
                now.year % 100,
                now.year // 100,
                now.month,
                now.day,
                now.hour,
                now.minute,
                now.second,
                week_sun0,
            ]
        )
        return make_frame(CMD_SET_TIME, body)

    def sync_time(self, dt: datetime | None = None) -> dict[str, Any]:
        """Synchronize device clock using both binary 0x18 and Device/SetUTC JSON."""
        now = dt or datetime.now()
        self.transport.send_frame(self.build_time_frame(now))
        utc_payload = {
            "Command": "Device/SetUTC",
            "Utc": int(now.timestamp()),
            "Time": now.strftime("%Y-%m-%d %H:%M:%S"),
        }
        self.transport.send_json(utc_payload)
        return utc_payload

    def set_temp_unit(self, fahrenheit: bool) -> dict[str, Any]:
        """Set temperature unit: False = Celsius (0), True = Fahrenheit (1)."""
        flag = 1 if fahrenheit else 0
        self.transport.send_cmd(CMD_SET_TEMP_TYPE, bytes([flag]))
        return self.apply_sys_conf({"TemperatureMode": flag})

    def set_language(self, lang_idx: int) -> dict[str, Any]:
        """Set device UI language (0..17, see LANGUAGES)."""
        if lang_idx not in LANGUAGES:
            raise ValueError(
                f"Invalid language index {lang_idx!r}; expected 0..{len(LANGUAGES) - 1}"
            )
        self.transport.send_ext(EXT_LANGUAGE, bytes([lang_idx]))
        return self.apply_sys_conf({"Language": lang_idx})

    def set_24h(self, enabled: bool) -> dict[str, Any]:
        """Set 24-hour (True -> 1) or 12-hour (False -> 0) clock display."""
        return self.apply_sys_conf({"Time24Flag": 1 if enabled else 0})

    def set_date_format(self, fmt_idx: int) -> dict[str, Any]:
        """Set date display format (0..5, see DATE_FORMATS)."""
        if fmt_idx not in DATE_FORMATS:
            raise ValueError(
                f"Invalid date format index {fmt_idx!r}; expected 0..{len(DATE_FORMATS) - 1}"
            )
        return self.apply_sys_conf({"DateFormat": fmt_idx})

    def set_lock_screen_time(self, seconds: int) -> dict[str, Any]:
        """Set screen lock timeout in seconds (0=always on, 30, 60, 180, 300, 600)."""
        if seconds not in LOCK_TIMES:
            raise ValueError(
                f"Invalid lock screen time {seconds!r}; expected one of {LOCK_TIMES}"
            )
        return self.apply_sys_conf({"LockScreenTime": seconds})

    def set_notification_volume(self, vol: int) -> dict[str, Any]:
        """Set notification sound volume (0..100)."""
        return self.apply_sys_conf({"NotificationSound": _clamp(vol, 0, 100)})

    # ------------------------------------------------------------------
    # Power & Bluetooth hardware toggles
    # ------------------------------------------------------------------

    def get_auto_power_off(self, timeout: float = 3.0) -> int | None:
        """Query auto power-off duration in minutes via 0xAC (SPP_GET_AUTO_POWER_OFF)."""
        frame = make_frame(CMD_GET_AUTO_POWER_OFF)
        resp = self.transport.request(
            frame,
            lambda f: _match_cmd(f, CMD_GET_AUTO_POWER_OFF)
            and len(f.get("data") or b"") >= 2,
            timeout=timeout,
        )
        if resp is None:
            return None
        data = resp["data"]
        minutes = data[0] | (data[1] << 8)
        self.state.update_sys_conf({"AutoPowerOff": minutes})
        return minutes

    def set_auto_power_off(self, minutes: int) -> dict[str, Any]:
        """Set auto power-off duration in minutes (0, 30, 60, 180, 360, 720)."""
        if minutes not in AUTO_OFF_MINS:
            raise ValueError(
                f"Invalid auto power-off {minutes!r}; expected one of {AUTO_OFF_MINS}"
            )
        self.transport.send_cmd(CMD_SET_AUTO_POWER_OFF, u16le(minutes))
        return self.apply_sys_conf({"AutoPowerOff": minutes})

    def get_bt_auto_connect(self, timeout: float = 3.0) -> bool | None:
        """Query Bluetooth auto-connect setting via 0xBD 0x1A 0xFF."""
        frame = make_ext_frame(EXT_AUTO_CONNECT, b"\xff")
        resp = self.transport.request(
            frame,
            lambda f: _match_ext(f, EXT_AUTO_CONNECT, min_len=2),
            timeout=timeout,
        )
        if resp is None:
            return None
        enabled = bool(resp["data"][1])
        self.state.update_sys_conf({"BluetoothAutoConnect": int(enabled)})
        return enabled

    def set_bt_auto_connect(self, enabled: bool) -> dict[str, Any]:
        """Set Bluetooth auto-connect toggle via 0xBD 0x1A + Sys/SetConf."""
        flag = 1 if enabled else 0
        self.transport.send_ext(EXT_AUTO_CONNECT, bytes([flag]))
        return self.apply_sys_conf({"BluetoothAutoConnect": flag})

    def get_save_volume(self, timeout: float = 3.0) -> bool | None:
        """Query save power-on/off volume toggle via 0xBD 0x19 0xFF."""
        frame = make_ext_frame(EXT_SAVE_VOL, b"\xff")
        resp = self.transport.request(
            frame,
            lambda f: _match_ext(f, EXT_SAVE_VOL, min_len=2),
            timeout=timeout,
        )
        if resp is None:
            return None
        enabled = bool(resp["data"][1])
        self.state.update_sys_conf({"OnOffVolume": int(enabled)})
        return enabled

    def set_save_volume(self, enabled: bool) -> dict[str, Any]:
        """Set save power-on/off volume toggle via 0xBD 0x19 + Sys/SetConf."""
        flag = 1 if enabled else 0
        self.transport.send_ext(EXT_SAVE_VOL, bytes([flag]))
        return self.apply_sys_conf({"OnOffVolume": flag})

    def get_song_display(self, timeout: float = 3.0) -> bool | None:
        """Query song title display toggle via 0x83 0xFF (SPP_SET_SONG_DIS_CTRL)."""
        frame = make_frame(CMD_SONG_DIS_CTRL, b"\xff")
        resp = self.transport.request(
            frame,
            lambda f: _match_cmd(f, CMD_SONG_DIS_CTRL)
            and len(f.get("data") or b"") >= 1,
            timeout=timeout,
        )
        if resp is None:
            return None
        return bool(resp["data"][0])

    def set_song_display(self, enabled: bool) -> None:
        """Set song title display toggle via 0x83 [0/1]."""
        self.transport.send_cmd(CMD_SONG_DIS_CTRL, bytes([1 if enabled else 0]))

    # ------------------------------------------------------------------
    # Storage & maintenance
    # ------------------------------------------------------------------

    def get_storage_status(self, timeout: float = 3.0) -> dict[str, Any] | None:
        """Query device storage status via Device/GetStorageStatus JSON."""
        frame = make_json_frame({"Command": "Device/GetStorageStatus"})
        resp = self.transport.request(
            frame,
            lambda f: (
                (j := _extract_json(f)) is not None
                and j.get("Command") == "Device/GetStorageStatus"
            ),
            timeout=timeout,
        )
        if resp is None:
            return None
        return _extract_json(resp)

    def clear_storage(self) -> None:
        """Clear stored device data via Device/DeleteResetAll JSON."""
        self.transport.send_json({"Command": "Device/DeleteResetAll"})

    # ------------------------------------------------------------------
    # Device-initiated auto-sync listener
    # ------------------------------------------------------------------

    def attach_auto_sync(self) -> None:
        """Register RX listener to answer time requests and absorb Sys/DevUpdateConf."""
        if self._listener is not None:
            return

        def _on_frame(frame: dict[str, Any]) -> None:
            # 1) Device requests current time: 0xBD 0x2E (SPP_GET_SYSTEM_TIME)
            if _match_ext(frame, EXT_GET_SYS_TIME, min_len=1):
                self.transport.send_frame(self.build_time_frame())
                return

            # 2) Device reports user-changed system settings: Sys/DevUpdateConf
            payload = _extract_json(frame)
            if payload and payload.get("Command") == "Sys/DevUpdateConf":
                patch: dict[str, Any] = {}
                for src_key, dst_key in _DEV_UPDATE_FIELD_MAP.items():
                    if src_key in payload:
                        patch[dst_key] = payload[src_key]
                if patch:
                    self.state.update_sys_conf(patch)

        self._listener = _on_frame
        self.transport.add_listener(self._listener)

    def detach_auto_sync(self) -> None:
        """Remove previously registered auto-sync listener."""
        if self._listener is not None:
            self.transport.remove_listener(self._listener)
            self._listener = None
