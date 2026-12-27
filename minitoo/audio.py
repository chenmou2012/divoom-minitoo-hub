"""Audio, TF/SD card, white noise, and DJ mixer controls for Divoom MiniToo.

All methods talk directly over local Bluetooth RFCOMM (SPP binary frames,
`0xBD` extended commands, and `0x01` SPP_JSON) with no Divoom cloud dependency.
"""

from __future__ import annotations

from typing import Any

from .protocol import (
    CMD_CHANGE_MODE,
    CMD_EXT,
    CMD_GET_PLAY_STATUS,
    CMD_GET_SD_LIST,
    CMD_GET_STDB_MODE,
    CMD_GET_VOL,
    CMD_JSON,
    CMD_MIX_MODE,
    CMD_NEED_MUSIC_LIST,
    CMD_NEW_MIX_MODE,
    CMD_SD_LIST_OVER,
    CMD_SD_MUSIC_INFO,
    CMD_SD_PLAY_MODE,
    CMD_SD_SEEK,
    CMD_SD_TF_STATUS,
    CMD_SD_TOTAL_NUM,
    CMD_SET_LAST_NEXT,
    CMD_SET_PLAY_STATUS,
    CMD_SET_SD_PLAY_ID,
    CMD_SET_VOL,
    EXT_APP_GET_VOL,
    EXT_APP_PLAY_PAUSE,
    EXT_APP_SET_VOL,
    make_ext_frame,
    make_frame,
    make_json_frame,
    u16le,
)

# Audio input / playback modes supported by Divoom MiniToo (FM=1 is NOT supported).
AUDIO_MODES: dict[str, int] = {
    "bt": 0,
    "linein": 2,
    "sd": 3,
    "uac": 7,
}
_AUDIO_MODE_NAMES: dict[int, str] = {v: k for k, v in AUDIO_MODES.items()}

# SD/TF card repeat/shuffle modes (MusicBaseFragment.MusicBaseMode).
PLAY_MODES: dict[str, int] = {
    "circle": 1,
    "single": 2,
    "random": 3,
}
_PLAY_MODE_NAMES: dict[int, str] = {v: k for k, v in PLAY_MODES.items()}

# 8-channel white noise mixer (WhiteNoiseMainFragment uses white_noise_pic_1..8).
WHITE_NOISE_CHANNELS: list[dict[str, Any]] = [
    {"index": i, "id": f"ch_{i + 1}", "name": f"Channel {i + 1}", "icon": f"white_noise_pic_{i + 1}"}
    for i in range(8)
]
WHITE_NOISE_TIMES: tuple[int, ...] = (0, 10, 15, 30, 45, 60, 90)  # minutes; 0 = permanent
WHITE_NOISE_END_STATUS: dict[str, int] = {"shutdown": 0, "standby": 1}

# DJ Mixer beat-pad bank tracks (MixSoundModel.j: 0..7 -> command mode 1..8).
MIXER_TRACKS: list[dict[str, Any]] = [
    {"mode": 1, "id": "drum", "name": "Drum"},
    {"mode": 2, "id": "percussion", "name": "Percussion"},
    {"mode": 3, "id": "bass", "name": "Bass"},
    {"mode": 4, "id": "melodic", "name": "Melodic"},
    {"mode": 5, "id": "loop", "name": "Loop"},
    {"mode": 6, "id": "fx", "name": "FX"},
    {"mode": 7, "id": "synth", "name": "Synth"},
    {"mode": 8, "id": "vocal", "name": "Vocal"},
]

# DJ Mixer instrument tabs 1..7 (MixerMainFragment.java:53-60, 135: {0, 3, 1, 2, 4, 5, 7, 6}).
MIXER_INSTRUMENTS: list[dict[str, Any]] = [
    {"tab": 1, "mode": 3, "id": "piano", "name": "Piano"},
    {"tab": 2, "mode": 1, "id": "xy", "name": "XY"},
    {"tab": 3, "mode": 2, "id": "drum", "name": "Drum"},
    {"tab": 4, "mode": 4, "id": "bell", "name": "Bell"},
    {"tab": 5, "mode": 5, "id": "orchestral", "name": "Orchestral"},
    {"tab": 6, "mode": 7, "id": "wind", "name": "Wind"},
    {"tab": 7, "mode": 6, "id": "orff", "name": "Orff"},
]
_MIXER_TAB_TO_MODE: dict[int, int] = {item["tab"]: item["mode"] for item in MIXER_INSTRUMENTS}


def _match_orig_cmd(cmd: int):
    return lambda msg: msg.get("orig_cmd") == cmd


def _clamp(value: int, low: int, high: int) -> int:
    return max(low, min(high, int(value)))


class AudioController:
    """High-level controller for MiniToo audio, TF/SD card, white noise, and DJ mixer."""

    def __init__(self, transport: Any) -> None:
        self.transport = transport

    # ------------------------------------------------------------------
    # #22 TF/SD card music control
    # ------------------------------------------------------------------

    def get_sd_status(self, timeout: float = 3.0) -> dict[str, Any] | None:
        """Query whether a TF/SD card is inserted (`0x15` `SPP_SEND_SD_TF_STATUS`)."""
        resp = self.transport.request(
            make_frame(CMD_SD_TF_STATUS),
            _match_orig_cmd(CMD_SD_TF_STATUS),
            timeout=timeout,
        )
        if not resp or not resp.get("data"):
            return None
        inserted = resp["data"][0] == 1
        return {"inserted": inserted}

    def get_sd_mode(self, timeout: float = 3.0) -> dict[str, Any] | None:
        """Query current speaker work mode (`0x13` `SPP_GET_STDB_MODE`)."""
        resp = self.transport.request(
            make_frame(CMD_GET_STDB_MODE),
            _match_orig_cmd(CMD_GET_STDB_MODE),
            timeout=timeout,
        )
        if not resp or not resp.get("data"):
            return None
        mode_val = resp["data"][0]
        return {
            "mode": mode_val,
            "mode_name": _AUDIO_MODE_NAMES.get(mode_val, f"unknown_{mode_val}"),
            "is_sd": mode_val == AUDIO_MODES["sd"],
        }

    def get_sd_track_count(self, timeout: float = 4.0) -> int | None:
        """Trigger SD list readiness (`0x47`) and query track count (`0x7D`)."""
        # APK sends 0x47 first, then requests 0x7D once the device is ready.
        self.transport.request(
            make_frame(CMD_NEED_MUSIC_LIST),
            _match_orig_cmd(CMD_NEED_MUSIC_LIST),
            timeout=min(1.5, timeout),
        )
        resp = self.transport.request(
            make_frame(CMD_SD_TOTAL_NUM),
            _match_orig_cmd(CMD_SD_TOTAL_NUM),
            timeout=timeout,
        )
        if not resp or len(resp.get("data", b"")) < 2:
            return None
        data = resp["data"]
        return int(data[0] | (data[1] << 8))

    def list_sd_tracks(
        self,
        start: int = 0,
        end: int | None = None,
        timeout: float = 8.0,
    ) -> list[dict[str, Any]]:
        """List TF/SD tracks (`0x07` `SPP_GET_SD_MUSIC_LIST`, 0-based IDs, UTF-16BE titles).

        Note: Divoom APK `SdModel.D(count)` requests `(0, count - 1)`.
        """
        start_id = max(0, int(start))
        if end is None:
            total = self.get_sd_track_count(timeout=min(4.0, timeout))
            if not total:
                return []
            end_id = total - 1
        else:
            end_id = int(end)

        if end_id < start_id:
            return []

        frame = make_frame(CMD_GET_SD_LIST, u16le(start_id) + u16le(end_id))
        msgs = self.transport.collect(
            frame,
            lambda msg: msg.get("orig_cmd") in (CMD_GET_SD_LIST, CMD_SD_LIST_OVER),
            lambda msg: msg.get("orig_cmd") == CMD_SD_LIST_OVER,
            timeout=timeout,
        )

        tracks: dict[int, str] = {}
        for msg in msgs:
            if msg.get("orig_cmd") != CMD_GET_SD_LIST:
                continue
            data = msg.get("data", b"")
            if len(data) < 4:
                continue
            track_id = data[0] | (data[1] << 8)
            title_len = data[2] | (data[3] << 8)
            raw_title = data[4 : 4 + title_len]
            title = raw_title.decode("utf-16-be", errors="replace").rstrip("\x00")
            tracks[track_id] = title

        return [{"id": tid, "title": tracks[tid]} for tid in sorted(tracks)]

    def get_sd_info(self, timeout: float = 3.0) -> dict[str, Any] | None:
        """Query current TF/SD playback state (`0xB4` `SPP_GET_SD_MUSIC_INFO`)."""
        resp = self.transport.request(
            make_frame(CMD_SD_MUSIC_INFO),
            _match_orig_cmd(CMD_SD_MUSIC_INFO),
            timeout=timeout,
        )
        data = resp.get("data", b"") if resp else b""
        if len(data) < 9:
            return None
        play_mode = data[8]
        return {
            "cur_time": data[0] | (data[1] << 8),
            "total_time": data[2] | (data[3] << 8),
            "track_id": data[4] | (data[5] << 8),
            "playing": data[6] == 1,
            "volume": data[7],
            "play_mode": play_mode,
            "play_mode_name": _PLAY_MODE_NAMES.get(play_mode, f"unknown_{play_mode}"),
        }

    def play_sd_track(self, track_id: int) -> None:
        """Start playing a TF/SD track by 0-based ID (`0x11` `SPP_SET_SD_PLAY_MUSIC_ID`)."""
        self.transport.send_cmd(CMD_SET_SD_PLAY_ID, u16le(max(0, int(track_id))))

    def set_play_status(self, playing: bool) -> None:
        """Set playback status (`0x0A` `SPP_SET_PLAY_STATUS`: 1=play, 0=pause)."""
        self.transport.send_cmd(CMD_SET_PLAY_STATUS, bytes([1 if playing else 0]))

    def get_play_status(self, timeout: float = 3.0) -> bool | None:
        """Query playback status (`0x0B` `SPP_GET_PLAY_STATUS`)."""
        resp = self.transport.request(
            make_frame(CMD_GET_PLAY_STATUS),
            lambda msg: msg.get("orig_cmd") in (CMD_GET_PLAY_STATUS, CMD_SET_PLAY_STATUS),
            timeout=timeout,
        )
        if not resp or not resp.get("data"):
            return None
        return resp["data"][0] == 1

    def prev_track(self) -> None:
        """Skip to previous track (`0x12` `SPP_SET_LAST_NEXT` `[0]`)."""
        self.transport.send_cmd(CMD_SET_LAST_NEXT, b"\x00")

    def next_track(self) -> None:
        """Skip to next track (`0x12` `SPP_SET_LAST_NEXT` `[1]`)."""
        self.transport.send_cmd(CMD_SET_LAST_NEXT, b"\x01")

    def seek_sd(self, seconds: int) -> None:
        """Seek within current TF/SD track (`0xB8` `SPP_SET_SD_MUSIC_POSITION`)."""
        self.transport.send_cmd(CMD_SD_SEEK, u16le(max(0, int(seconds))))

    def set_play_mode(self, mode: int | str) -> None:
        """Set SD repeat/shuffle mode (`0xB9`: 1=circle, 2=single, 3=random)."""
        if isinstance(mode, str):
            key = mode.strip().lower()
            if key not in PLAY_MODES:
                raise ValueError(f"Unsupported play mode: {mode!r} (expected one of {sorted(PLAY_MODES)})")
            mode_val = PLAY_MODES[key]
        else:
            mode_val = int(mode)
            if mode_val not in _PLAY_MODE_NAMES:
                raise ValueError(f"Unsupported play mode: {mode_val} (expected 1=circle, 2=single, 3=random)")
        self.transport.send_cmd(CMD_SD_PLAY_MODE, bytes([mode_val]))

    # ------------------------------------------------------------------
    # #23 Audio source switching & volume control
    # ------------------------------------------------------------------

    def set_audio_mode(self, mode: int | str) -> None:
        """Switch audio source (`0x05` `SPP_CHANGE_MODE`: bt=0, linein=2, sd=3, uac=7)."""
        if isinstance(mode, str):
            key = mode.strip().lower()
            if key not in AUDIO_MODES:
                raise ValueError(f"Unsupported MiniToo audio mode: {mode!r} (expected one of {sorted(AUDIO_MODES)})")
            mode_val = AUDIO_MODES[key]
        else:
            mode_val = int(mode)
            if mode_val not in _AUDIO_MODE_NAMES:
                raise ValueError(
                    f"Unsupported MiniToo audio mode: {mode_val} (expected one of {sorted(_AUDIO_MODE_NAMES)})"
                )
        self.transport.send_cmd(CMD_CHANGE_MODE, bytes([mode_val]))

    def set_volume(self, vol: int, use_ext: bool = False) -> None:
        """Set device volume via `0x08` (`SPP_SET_VOL`) or `0xBD 0x34` (`EXT_APP_SET_VOL`)."""
        level = _clamp(vol, 0, 100)
        if use_ext:
            self.transport.send_ext(EXT_APP_SET_VOL, bytes([level]))
        else:
            self.transport.send_cmd(CMD_SET_VOL, bytes([level]))

    def get_volume(self, use_ext: bool = False, timeout: float = 3.0) -> int | None:
        """Query device volume via `0x09` (`SPP_GET_VOL`) or `0xBD 0x35` (`EXT_APP_GET_VOL`)."""
        if use_ext:
            resp = self.transport.request(
                make_ext_frame(EXT_APP_GET_VOL),
                lambda msg: (
                    msg.get("orig_cmd") == CMD_EXT
                    and len(msg.get("data", b"")) >= 2
                    and msg["data"][0] == EXT_APP_GET_VOL
                ),
                timeout=timeout,
            )
            if not resp:
                return None
            return int(resp["data"][1])

        resp = self.transport.request(
            make_frame(CMD_GET_VOL),
            _match_orig_cmd(CMD_GET_VOL),
            timeout=timeout,
        )
        if not resp or not resp.get("data"):
            return None
        return int(resp["data"][0])

    def toggle_play_pause(self) -> None:
        """Toggle music play/pause (`0xBD 0x36` `EXT_APP_PLAY_PAUSE`)."""
        self.transport.send_ext(EXT_APP_PLAY_PAUSE)

    # ------------------------------------------------------------------
    # #24 8-channel white noise mixer (SPP_JSON)
    # ------------------------------------------------------------------

    def get_white_noise(self, timeout: float = 3.0) -> dict[str, Any] | None:
        """Query white noise mixer state (`0x01` `WhiteNoise/Get`)."""
        resp = self.transport.request(
            make_json_frame({"Command": "WhiteNoise/Get"}),
            lambda msg: (
                msg.get("orig_cmd") == CMD_JSON or msg.get("cmd") == CMD_JSON
            )
            and isinstance(msg.get("json"), dict)
            and msg["json"].get("Command") == "WhiteNoise/Get",
            timeout=timeout,
        )
        if not resp:
            return None
        return resp["json"]

    def set_white_noise(
        self,
        on_off: int,
        volumes: list[int],
        time_min: int = 0,
        end_status: int = 1,
    ) -> dict[str, Any]:
        """Set 8-channel white noise mixer (`0x01` `WhiteNoise/Set`).

        Args:
            on_off: 1 to enable, 0 to disable.
            volumes: 8 channel volumes (0..100). Shorter lists are zero-padded.
            time_min: Auto-stop timer in minutes (0 = permanent; UI presets: 0,10,15,30,45,60,90).
            end_status: Action when timer ends (0 = shutdown, 1 = standby).
        """
        if len(volumes) != 8:
            padded = list(volumes[:8]) + [0] * max(0, 8 - len(volumes))
        else:
            padded = list(volumes)
        clean_vols = [_clamp(v, 0, 100) for v in padded]
        payload = {
            "Command": "WhiteNoise/Set",
            "OnOff": 1 if int(on_off) else 0,
            "Time": max(0, int(time_min)),
            "EndStatus": 1 if int(end_status) else 0,
            "Volume": clean_vols,
        }
        self.transport.send_json(payload)
        return payload

    # ------------------------------------------------------------------
    # #25 DJ mixer / beat pads (0x6A & 0xBC)
    # ------------------------------------------------------------------

    def enter_mixer(self) -> None:
        """Enter DJ mixer mode (`0x6A [0, 0, 1]`)."""
        self.transport.send_cmd(CMD_MIX_MODE, bytes([0, 0, 1]))

    def exit_mixer(self) -> None:
        """Exit DJ mixer mode (`0x6A [0, 0, 0]`)."""
        self.transport.send_cmd(CMD_MIX_MODE, bytes([0, 0, 0]))

    def trigger_mix_pad(self, track_mode: int, button_idx: int, on: bool) -> None:
        """Trigger or stop a DJ mixer bank pad (`0x6A [track_mode, button_idx, on]`)."""
        mode = _clamp(track_mode, 0, 8)
        idx = _clamp(button_idx, 0, 255)
        self.transport.send_cmd(CMD_MIX_MODE, bytes([mode, idx, 1 if on else 0]))

    def select_mix_instrument(self, tab_idx: int) -> None:
        """Switch DJ mixer instrument tab (`0x6A [0,0,1]` for tab 0, else `0xBC [mode, 0xFF]`)."""
        tab = int(tab_idx)
        if tab == 0:
            self.enter_mixer()
            return
        if tab not in _MIXER_TAB_TO_MODE:
            raise ValueError(f"Unsupported mixer tab: {tab} (expected 0..7)")
        self.transport.send_cmd(CMD_NEW_MIX_MODE, bytes([_MIXER_TAB_TO_MODE[tab], 0xFF]))

    def trigger_mix_note(self, tab_idx: int, note_idx: int) -> None:
        """Trigger an instrument note/hit (`0xBC [mode, note_idx]`)."""
        tab = int(tab_idx)
        if tab not in _MIXER_TAB_TO_MODE:
            raise ValueError(f"Unsupported mixer instrument tab: {tab} (expected 1..7)")
        mode = _MIXER_TAB_TO_MODE[tab]
        idx = _clamp(note_idx, 0, 254)
        # Matches MixDeviceCmd.f: mode==2 without f16559t0 clamps >=5 to 0 on MiniToo.
        if mode == 2 and idx >= 5:
            idx = 0
        self.transport.send_cmd(CMD_NEW_MIX_MODE, bytes([mode, idx]))
