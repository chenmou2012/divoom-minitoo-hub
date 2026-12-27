"""Divoom MiniToo SPP binary framing, parser, and opcode constants.

Verified against Divoom Android APK v3.8.50 (BlueModeEnum.NewMode, no escaping)
and real MiniToo hardware:
  [0x01][len_lo][len_hi][cmd][body...][sum_lo][sum_hi][0x02]
  declared_len = len(body) + 3  (i.e. total_len - 4)
  checksum     = sum(frame[1:-3]) & 0xFFFF  (little-endian)
"""

from __future__ import annotations

import json
import struct
from typing import Any

# --- Byte / integer helpers ---

def u16le(n: int) -> bytes:
    return struct.pack("<H", n & 0xFFFF)


def u32le(n: int) -> bytes:
    return struct.pack("<I", n & 0xFFFFFFFF)


def u16be(n: int) -> bytes:
    return struct.pack(">H", n & 0xFFFF)


def u32be(n: int) -> bytes:
    return struct.pack(">I", n & 0xFFFFFFFF)


def i8(n: int) -> int:
    """Convert an unsigned byte (0..255) or int to signed 8-bit (-128..127)."""
    v = n & 0xFF
    return v - 256 if v >= 128 else v


# --- Frame constants ---

FRAME_START = 0x01
FRAME_END = 0x02
ACK_OK = 0x55
MIN_FRAME_LEN = 7       # 01 len_lo len_hi cmd sum_lo sum_hi 02
MAX_DECLARED_LEN = 16384

# --- SppProc$CMD_TYPE opcodes ---

CMD_JSON = 0x01
CMD_CHECK = 0x04
CMD_CHANGE_MODE = 0x05
CMD_GET_SD_LIST = 0x07
CMD_SET_VOL = 0x08
CMD_GET_VOL = 0x09
CMD_SET_PLAY_STATUS = 0x0A
CMD_GET_PLAY_STATUS = 0x0B
CMD_SET_SD_PLAY_ID = 0x11
CMD_SET_LAST_NEXT = 0x12
CMD_GET_STDB_MODE = 0x13
CMD_SD_LIST_OVER = 0x14
CMD_SD_TF_STATUS = 0x15
CMD_SET_GIF_SPEED = 0x16
CMD_GAME_KEY_DOWN = 0x17
CMD_SET_TIME = 0x18
CMD_POWER_SCHEDULE = 0x1F
CMD_GAME_KEY_UP = 0x21
CMD_SET_TEMP_TYPE = 0x2B
CMD_LIGHT_BRIGHT = 0x32
CMD_ANCS_PIC = 0x3C
CMD_NEED_MUSIC_LIST = 0x47
CMD_ANCS_NOTIFY = 0x50
CMD_WEATHER_FORECAST = 0x5D
CMD_WEATHER_CUR = 0x5F
CMD_MIX_MODE = 0x6A
CMD_GET_TOOL = 0x71
CMD_SET_TOOL = 0x72
CMD_SYS_BRIGHT = 0x74
CMD_SD_TOTAL_NUM = 0x7D
CMD_SONG_DIS_CTRL = 0x83
CMD_RESET_NOTIFY = 0x84
CMD_GAME_SHARK = 0x88
CMD_NEW_GIF = 0x8B
CMD_LOCAL_PICTURE = 0x8F
CMD_SET_GAME = 0xA0
CMD_SET_AUTO_POWER_OFF = 0xAB
CMD_GET_AUTO_POWER_OFF = 0xAC
CMD_SD_MUSIC_INFO = 0xB4
CMD_SD_SEEK = 0xB8
CMD_SD_PLAY_MODE = 0xB9
CMD_NEW_MIX_MODE = 0xBC
CMD_EXT = 0xBD
CMD_SERVER_FILE = 0xBE

# --- SppProc$EXT_CMD_TYPE sub-commands (inside CMD_EXT = 0xBD) ---

EXT_SAVE_VOL = 0x19
EXT_AUTO_CONNECT = 0x1A
EXT_LANGUAGE = 0x26
EXT_GET_DECODE_FILE = 0x28
EXT_GET_NORMAL_FILE = 0x29
EXT_GET_SYS_TIME = 0x2E
EXT_SCREEN_CTRL = 0x2F
EXT_GET_ZSTD_FILE = 0x30
EXT_APP_SET_VOL = 0x34
EXT_APP_GET_VOL = 0x35
EXT_APP_PLAY_PAUSE = 0x36
EXT_GET_JPEG_PIXEL_FILE = 0x3A


# --- Frame builders ---

def make_frame(cmd: int, body: bytes = b"") -> bytes:
    """Build a NewMode (unescaped) Divoom SPP frame."""
    declared_len = len(body) + 3  # == total_len - 4
    inner = u16le(declared_len) + bytes([cmd & 0xFF]) + body
    checksum = sum(inner) & 0xFFFF
    return bytes([FRAME_START]) + inner + u16le(checksum) + bytes([FRAME_END])


def make_json_frame(payload: dict[str, Any]) -> bytes:
    """Build a CMD_JSON (0x01) UTF-8 JSON tunnel frame."""
    raw = json.dumps(payload, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    return make_frame(CMD_JSON, raw)


def make_ext_frame(ext_cmd: int, args: bytes = b"") -> bytes:
    """Build a CMD_EXT (0xBD) extended command frame."""
    return make_frame(CMD_EXT, bytes([ext_cmd & 0xFF]) + args)


# --- Frame parser & decoder ---

def parse_frames(buf: bytearray) -> list[bytes]:
    """Extract all complete, valid frames from ``buf`` in-place.

    Discards leading garbage before 0x01 and resynchronizes on invalid length,
    missing 0x02 terminator, or checksum mismatch.
    """
    frames: list[bytes] = []
    while len(buf) >= MIN_FRAME_LEN:
        if buf[0] != FRAME_START:
            idx = buf.find(FRAME_START)
            if idx == -1:
                buf.clear()
                break
            del buf[:idx]
            if len(buf) < MIN_FRAME_LEN:
                break

        declared_len = buf[1] | (buf[2] << 8)
        if declared_len < 3 or declared_len > MAX_DECLARED_LEN:
            del buf[:1]
            continue

        total_len = declared_len + 4
        if len(buf) < total_len:
            break

        candidate = bytes(buf[:total_len])
        expected_sum = candidate[-3] | (candidate[-2] << 8)
        actual_sum = sum(candidate[1:-3]) & 0xFFFF
        if candidate[-1] != FRAME_END or actual_sum != expected_sum:
            del buf[:1]
            continue

        frames.append(candidate)
        del buf[:total_len]

    return frames


def decode_frame(frame: bytes) -> dict[str, Any]:
    """Decode a validated SPP frame into a structured dictionary."""
    if len(frame) < MIN_FRAME_LEN:
        raise ValueError(f"Frame too short: {len(frame)} bytes")

    cmd = frame[3]
    orig_cmd: int | None = None
    ack_marker: int | None = None
    data: bytes
    parsed_json: dict[str, Any] | None = None

    if cmd == CMD_CHECK and len(frame) >= 9:
        orig_cmd = frame[4]
        ack_marker = frame[5]
        data = frame[6:-3]
        if orig_cmd == CMD_JSON and data:
            try:
                obj = json.loads(data.decode("utf-8"))
                if isinstance(obj, dict):
                    parsed_json = obj
            except (UnicodeDecodeError, json.JSONDecodeError):
                parsed_json = None
    else:
        data = frame[4:-3]
        if cmd == CMD_JSON and data:
            try:
                obj = json.loads(data.decode("utf-8"))
                if isinstance(obj, dict):
                    parsed_json = obj
            except (UnicodeDecodeError, json.JSONDecodeError):
                parsed_json = None

    return {
        "raw": frame,
        "hex": frame.hex(),
        "cmd": cmd,
        "orig_cmd": orig_cmd,
        "ack_marker": ack_marker,
        "data": data,
        "json": parsed_json,
    }
