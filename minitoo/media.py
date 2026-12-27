"""Display, visual, animation, photo, lyric, weather, EQ, and clock controller for Divoom MiniToo."""

from __future__ import annotations

import io
import json
import shutil
import subprocess
import time
import urllib.parse
import urllib.request
from collections.abc import Sequence
from datetime import datetime
from pathlib import Path
from typing import Any

import zstandard as zstd
from PIL import Image, ImageOps

from .protocol import (
    CMD_JSON,
    CMD_LOCAL_PICTURE,
    CMD_NEW_GIF,
    CMD_SET_GIF_SPEED,
    CMD_WEATHER_CUR,
    CMD_WEATHER_FORECAST,
    EXT_GET_DECODE_FILE,
    EXT_GET_JPEG_PIXEL_FILE,
    EXT_GET_NORMAL_FILE,
    EXT_GET_ZSTD_FILE,
    make_json_frame,
    u16be,
    u16le,
    u32be,
)

MAX_BOOT_ZSTD_BYTES = 204800  # 200 KiB MiniToo boot budget (bluetooth/g.java)
MAX_LIVE_BYTES = 614400  # 600 KiB threshold before JPEG 0x1F fallback (W3/c.f())
LYRIC_BG_COUNT = 21  # MiniToo (f16527d0=True) exposes backgrounds 0..20
LYRIC_EFFECT_COUNT = 6  # Text effects 0..5
VIDEO_SUFFIXES = {".mp4", ".mov", ".m4v", ".webm", ".mkv", ".avi", ".apng"}
ANIMATED_IMAGE_SUFFIXES = {".gif", ".webp"}

# WeatherUtils.returnType() mapping (1..18 -> OpenWeatherMap icon codes / descriptions)
WEATHER_TYPES: dict[int, str] = {
    1: "Clear sky (day, 01d)",
    2: "Few clouds (day, 02d)",
    3: "Scattered clouds (day, 03d)",
    4: "Broken/overcast clouds (day, 04d)",
    5: "Shower rain (day, 09d)",
    6: "Rain (day, 10d)",
    7: "Thunderstorm (day, 11d)",
    8: "Snow (day, 13d)",
    9: "Mist/fog (day, 50d)",
    10: "Clear sky (night, 01n)",
    11: "Few clouds (night, 02n)",
    12: "Scattered clouds (night, 03n)",
    13: "Broken/overcast clouds (night, 04n)",
    14: "Shower rain (night, 09n)",
    15: "Rain (night, 10n)",
    16: "Thunderstorm (night, 11n)",
    17: "Snow (night, 13n)",
    18: "Mist/fog (night, 50n)",
}

# Open-Meteo WMO weather_code -> daytime Divoom code (1..9); night adds +9 (10..18)
WMO_TO_DIVOOM_DAY: dict[int, int] = {
    0: 1,   # Clear sky
    1: 2,   # Mainly clear
    2: 3,   # Partly cloudy
    3: 4,   # Overcast
    45: 9,  # Fog
    48: 9,  # Depositing rime fog
    51: 5,  # Light drizzle
    53: 5,  # Moderate drizzle
    55: 5,  # Dense drizzle
    56: 5,  # Light freezing drizzle
    57: 5,  # Dense freezing drizzle
    61: 6,  # Slight rain
    63: 6,  # Moderate rain
    65: 6,  # Heavy rain
    66: 6,  # Light freezing rain
    67: 6,  # Heavy freezing rain
    71: 8,  # Slight snow
    73: 8,  # Moderate snow
    75: 8,  # Heavy snow
    77: 8,  # Snow grains
    80: 5,  # Slight rain showers
    81: 5,  # Moderate rain showers
    82: 5,  # Violent rain showers
    85: 8,  # Slight snow showers
    86: 8,  # Heavy snow showers
    95: 7,  # Thunderstorm
    96: 7,  # Thunderstorm with slight hail
    99: 7,  # Thunderstorm with heavy hail
}


def _normalize_size(size: int) -> int:
    if size <= 0 or size % 16 != 0 or size > 128:
        raise ValueError("size must be a positive multiple of 16 up to 128")
    return size


def _signed_i8_byte(value: int) -> int:
    clamped = max(-128, min(127, int(round(value))))
    return clamped & 0xFF


def _center_crop_resize(img: Image.Image, size: int) -> Image.Image:
    img = ImageOps.exif_transpose(img).convert("RGB")
    side = min(img.size)
    left = (img.width - side) // 2
    top = (img.height - side) // 2
    return img.crop((left, top, left + side, top + side)).resize((size, size), Image.Resampling.LANCZOS)


def _apply_posterize(img: Image.Image, posterize_bits: int | None) -> Image.Image:
    if posterize_bits is None or posterize_bits >= 8:
        return img
    if not 1 <= posterize_bits <= 7:
        raise ValueError("posterize_bits must be in 1..8")
    return ImageOps.posterize(img, posterize_bits)


def _wmo_to_divoom(wmo_code: int, *, is_day: bool = True) -> int:
    day_code = WMO_TO_DIVOOM_DAY.get(int(wmo_code), 1)
    return day_code if is_day else day_code + 9


def load_media_frames(
    path: str | Path,
    *,
    size: int = 128,
    fps: float = 8.0,
    speed: int | None = None,
    max_frames: int = 24,
    posterize_bits: int | None = None,
) -> tuple[list[bytes], int]:
    """Load an image, animated GIF/WebP, or video as RGB24 frames plus frame delay in ms."""
    media_path = Path(path)
    if not media_path.exists():
        raise FileNotFoundError(f"media file not found: {media_path}")
    size = _normalize_size(size)
    if fps <= 0:
        raise ValueError("fps must be positive")
    if not 1 <= max_frames <= 255:
        raise ValueError("max_frames must be in 1..255")
    if posterize_bits is not None and not 1 <= posterize_bits <= 8:
        raise ValueError("posterize_bits must be in 1..8")

    default_speed = max(40, int(round(1000.0 / fps))) if speed is None else int(speed)
    if not 0 <= default_speed <= 0xFFFF:
        raise ValueError("speed must fit uint16 milliseconds")

    suffix = media_path.suffix.lower()

    if suffix in ANIMATED_IMAGE_SUFFIXES:
        with Image.open(media_path) as im:
            n_frames = int(getattr(im, "n_frames", 1))
            step = max(1, (n_frames + max_frames - 1) // max_frames) if n_frames > max_frames else 1
            frames: list[bytes] = []
            durations: list[int] = []
            for idx in range(0, n_frames, step):
                if len(frames) >= max_frames:
                    break
                im.seek(idx)
                frame_img = _apply_posterize(_center_crop_resize(im.copy(), size), posterize_bits)
                frames.append(frame_img.tobytes("raw", "RGB"))
                dur = int(im.info.get("duration", default_speed))
                durations.append(max(40, dur * step))
        if not frames:
            raise ValueError(f"no frames decoded from {media_path}")
        resolved_speed = (
            int(speed)
            if speed is not None
            else (int(round(sum(durations) / len(durations))) if len(frames) > 1 else 1000)
        )
        return frames, max(0, min(0xFFFF, resolved_speed))

    if suffix in VIDEO_SUFFIXES:
        ffmpeg = shutil.which("ffmpeg")
        if not ffmpeg:
            raise RuntimeError("ffmpeg is required for video input; install it or use an image/GIF")
        vf = f"fps={fps},scale={size}:{size}:force_original_aspect_ratio=increase,crop={size}:{size}"
        cmd = [
            ffmpeg,
            "-hide_banner",
            "-loglevel",
            "error",
            "-i",
            str(media_path),
            "-vf",
            vf,
            "-frames:v",
            str(max_frames),
            "-an",
            "-f",
            "rawvideo",
            "-pix_fmt",
            "rgb24",
            "-",
        ]
        proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False)
        if proc.returncode != 0:
            err = proc.stderr.decode(errors="replace").strip()
            raise RuntimeError(f"ffmpeg failed: {err}")
        frame_len = size * size * 3
        count = len(proc.stdout) // frame_len
        if count == 0:
            raise RuntimeError(f"ffmpeg produced no complete frames from {media_path}")
        frames = []
        for i in range(count):
            raw = proc.stdout[i * frame_len : (i + 1) * frame_len]
            if posterize_bits is not None and posterize_bits < 8:
                img = Image.frombytes("RGB", (size, size), raw)
                raw = _apply_posterize(img, posterize_bits).tobytes("raw", "RGB")
            frames.append(raw)
        return frames, default_speed

    with Image.open(media_path) as im:
        frame_img = _apply_posterize(_center_crop_resize(im, size), posterize_bits)
        still_speed = 1000 if speed is None else int(speed)
        return [frame_img.tobytes("raw", "RGB")], max(0, min(0xFFFF, still_speed))


def encode_zstd_payload(
    raw_frames: Sequence[bytes],
    *,
    size: int = 128,
    width: int | None = None,
    height: int | None = None,
    speed: int = 1000,
    level: int = 17,
    window_log: int = 17,
    max_bytes: int | None = None,
) -> bytes:
    """Encode RGB24 frames into Divoom 0x25 Zstd payload (supports 128x128 and full-screen 160x128).

    Header layout (from W3/c.f()):
      [0x25, frame_count_u8, speed_u16be, row_blocks_u8, col_blocks_u8, zstd_len_u32be] + zstd_frame
    Use window_log=17 for live 0x8B animations and window_log=16 (<=200 KiB) for 0xBE server files.
    """
    if not raw_frames:
        raise ValueError("at least one frame is required")
    if len(raw_frames) > 255:
        raise ValueError("Divoom animation frame count is one byte; use <= 255 frames")
    w = width if width is not None else _normalize_size(size)
    h = height if height is not None else _normalize_size(size)
    if w <= 0 or w % 16 != 0 or w > 160 or h <= 0 or h % 16 != 0 or h > 160:
        raise ValueError(f"width/height must be positive multiples of 16 up to 160, got {w}x{h}")
    if not 0 <= speed <= 0xFFFF:
        raise ValueError("speed must fit uint16 milliseconds")

    frame_len = w * h * 3
    for idx, raw in enumerate(raw_frames):
        if len(raw) != frame_len:
            raise ValueError(f"frame {idx} has {len(raw)} bytes, expected {frame_len} ({w}x{h})")

    raw_blob = b"".join(raw_frames)
    params = zstd.ZstdCompressionParameters.from_level(
        level,
        window_log=window_log,
        write_content_size=True,
        write_checksum=False,
    )
    zbytes = zstd.ZstdCompressor(compression_params=params).compress(raw_blob)
    if max_bytes is not None and len(zbytes) > max_bytes:
        raise ValueError(
            f"compressed size {len(zbytes)} bytes exceeds limit ({max_bytes} bytes); "
            "reduce max_frames or use posterize_bits"
        )
    row_blocks = h // 16
    col_blocks = w // 16
    header = bytes([0x25, len(raw_frames)]) + u16be(speed) + bytes([row_blocks, col_blocks]) + u32be(len(zbytes))
    return header + zbytes


def encode_jpeg_0x1f_payload(
    raw_frames: Sequence[bytes | Image.Image],
    *,
    size: int = 128,
    speed: int = 1000,
    quality: int = 92,
    max_bytes: int | None = None,
) -> bytes:
    """Encode frames into Divoom 0x1F JPEG-array payload (from W3/c.m()).

    Header layout:
      [0x1F, frame_count_u8, speed_u16be, row_blocks_u8, col_blocks_u8]
      followed by [jpeg_len_u32be + jpeg_bytes] per frame.
    """
    if not raw_frames:
        raise ValueError("at least one frame is required")
    if len(raw_frames) > 255:
        raise ValueError("Divoom JPEG frame count is one byte; use <= 255 frames")
    size = _normalize_size(size)
    if not 0 <= speed <= 0xFFFF:
        raise ValueError("speed must fit uint16 milliseconds")
    if not 1 <= quality <= 100:
        raise ValueError("quality must be in 1..100")

    frame_len = size * size * 3
    per_frame_budget = (max_bytes // len(raw_frames)) if max_bytes else 0

    encoded_frames: list[bytes] = []
    for idx, item in enumerate(raw_frames):
        if isinstance(item, Image.Image):
            img = _center_crop_resize(item, size)
        else:
            if len(item) != frame_len:
                raise ValueError(f"frame {idx} has {len(item)} bytes, expected {frame_len}")
            img = Image.frombytes("RGB", (size, size), item)

        q = quality
        jpeg_bytes = b""
        for _ in range(8):
            buf = io.BytesIO()
            img.save(buf, format="JPEG", quality=q)
            jpeg_bytes = buf.getvalue()
            if not per_frame_budget or len(jpeg_bytes) <= per_frame_budget or q <= 20:
                break
            q = max(20, q - 5)
        encoded_frames.append(jpeg_bytes)

    blocks = size // 16
    out = bytearray(bytes([0x1F, len(encoded_frames)]) + u16be(speed) + bytes([blocks, blocks]))
    for jbytes in encoded_frames:
        out.extend(u32be(len(jbytes)))
        out.extend(jbytes)
    return bytes(out)


def _http_get_json(url: str, timeout: float = 8.0) -> dict[str, Any]:
    req = urllib.request.Request(url, headers={"User-Agent": "minitoo-hub/1.0"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


class MediaController:
    """High-level controller for MiniToo display, media, lyric, weather, EQ, and clock features."""

    def __init__(self, transport: Any, state: Any) -> None:
        self.transport = transport
        self.state = state

    # ------------------------------------------------------------------
    # #1 Live image / GIF / video playback (0x8B) & animation speed (0x16)
    # ------------------------------------------------------------------
    def send_live_media(
        self,
        path: str | Path,
        *,
        size: int = 128,
        fps: float = 8.0,
        speed: int | None = None,
        max_frames: int = 24,
        posterize_bits: int | None = None,
        codec: str = "zstd",
        delay: float = 0.012,
    ) -> dict[str, Any]:
        """Push a still image, GIF, or video to MiniToo over 0x8B (SPP_APP_NEW_GIF_CMD2020)."""
        codec_norm = codec.lower().strip()
        if codec_norm not in {"zstd", "jpeg"}:
            raise ValueError("codec must be 'zstd' or 'jpeg'")

        raw_frames, resolved_speed = load_media_frames(
            path,
            size=size,
            fps=fps,
            speed=speed,
            max_frames=max_frames,
            posterize_bits=posterize_bits,
        )

        if codec_norm == "jpeg":
            payload = encode_jpeg_0x1f_payload(raw_frames, size=size, speed=resolved_speed)
            used_codec = "jpeg"
        else:
            payload = encode_zstd_payload(
                raw_frames,
                size=size,
                speed=resolved_speed,
                level=17,
                window_log=17,
            )
            used_codec = "zstd"
            if size == 128 and len(payload) > MAX_LIVE_BYTES:
                # Mirror W3/c.f(): fallback to 0x1F JPEG frames when 128x128 Zstd exceeds 600 KiB.
                payload = encode_jpeg_0x1f_payload(
                    raw_frames,
                    size=size,
                    speed=resolved_speed,
                    quality=100,
                    max_bytes=MAX_LIVE_BYTES,
                )
                used_codec = "jpeg"

        result = self.transport.stream_chunked(CMD_NEW_GIF, payload, delay=delay)
        return {
            **result,
            "frames": len(raw_frames),
            "speed_ms": resolved_speed,
            "codec": used_codec,
            "payload_bytes": len(payload),
        }

    def set_gif_speed(self, speed_ms: int) -> None:
        """Set playback speed (ms per frame) of the currently displayed animation (0x16)."""
        if not 0 <= int(speed_ms) <= 0xFFFF:
            raise ValueError("speed_ms must fit uint16 milliseconds")
        self.transport.send_cmd(CMD_SET_GIF_SPEED, u16le(int(speed_ms)))

    # ------------------------------------------------------------------
    # #2 Persistent boot logo / startup animation (Sys/SetConf + 0xBE)
    # ------------------------------------------------------------------
    def set_boot_logo(
        self,
        path: str | Path,
        *,
        size: int = 128,
        fps: float = 8.0,
        speed: int | None = None,
        max_frames: int = 24,
        posterize_bits: int | None = None,
        file_id: str | None = None,
    ) -> dict[str, Any]:
        """Set persistent boot logo/animation via Sys/SetConf + 0xBD/0xBE server-file handshake."""
        raw_frames, resolved_speed = load_media_frames(
            path,
            size=size,
            fps=fps,
            speed=speed,
            max_frames=max_frames,
            posterize_bits=posterize_bits,
        )
        payload = encode_zstd_payload(
            raw_frames,
            size=size,
            speed=resolved_speed,
            level=19,
            window_log=16,
            max_bytes=MAX_BOOT_ZSTD_BYTES,
        )
        fid = file_id or f"minitoo-boot-{int(time.time())}"
        conf = self.state.update_sys_conf({"StartupFileId": fid})
        trigger_frame = make_json_frame({"Command": "Sys/SetConf", **conf})
        result = self.transport.stream_server_file(
            fid,
            payload,
            trigger_frame,
            expected_exts=(
                EXT_GET_ZSTD_FILE,
                EXT_GET_DECODE_FILE,
                EXT_GET_NORMAL_FILE,
                EXT_GET_JPEG_PIXEL_FILE,
            ),
            delay=0.015,
        )
        return {
            **result,
            "file_id": fid,
            "frames": len(raw_frames),
            "speed_ms": resolved_speed,
            "payload_bytes": len(payload),
        }

    # ------------------------------------------------------------------
    # #3 Local photo push (Photo/Enter + 0x8F 0x1F JPEG)
    # ------------------------------------------------------------------
    def send_photo(self, path: str | Path, *, size: int = 128, enter_photo: bool = True) -> dict[str, Any]:
        """Send a local photo via Photo/Enter + 0x8F (SPP_LOCAL_PICTURE) using 0x1F JPEG format."""
        raw_frames, _ = load_media_frames(path, size=size, max_frames=1)
        payload = encode_jpeg_0x1f_payload(raw_frames[:1], size=size, speed=2000, quality=92)
        if enter_photo:
            self.transport.send_json({"Command": "Photo/Enter"})
        result = self.transport.stream_chunked(CMD_LOCAL_PICTURE, payload, delay=0.012)
        return {
            **result,
            "size": size,
            "payload_bytes": len(payload),
        }

    def cancel_photo(self) -> None:
        """Cancel an active local picture transfer (CmdManager.D3(): 0x8F [0x02])."""
        self.transport.send_cmd(CMD_LOCAL_PICTURE, b"\x02")

    # ------------------------------------------------------------------
    # #4 Lyric display mode (Lyric/Enter, GetConfig, SetConfig)
    # ------------------------------------------------------------------
    def enter_lyric(self) -> None:
        """Switch MiniToo into lyric display mode."""
        self.transport.send_json({"Command": "Lyric/Enter"})

    def get_lyric_config(self, timeout: float = 3.0) -> dict[str, Any] | None:
        """Query current lyric background and text effect configuration."""
        frame = make_json_frame({"Command": "Lyric/GetConfig"})
        resp = self.transport.request(
            frame,
            lambda rx: rx.get("orig_cmd") == CMD_JSON
            and isinstance(rx.get("json"), dict)
            and rx["json"].get("Command") == "Lyric/GetConfig",
            timeout=timeout,
        )
        return resp["json"] if resp else None

    def set_lyric_config(self, background: int, text_effect: int) -> None:
        """Set lyric background (0..20 on MiniToo) and text effect (0..5)."""
        bg = int(background)
        eff = int(text_effect)
        if not 0 <= bg < LYRIC_BG_COUNT:
            raise ValueError(f"background must be in 0..{LYRIC_BG_COUNT - 1}")
        if not 0 <= eff < LYRIC_EFFECT_COUNT:
            raise ValueError(f"text_effect must be in 0..{LYRIC_EFFECT_COUNT - 1}")
        self.transport.send_json(
            {
                "Command": "Lyric/SetConfig",
                "Background": bg,
                "TextEffect": eff,
            }
        )

    # ------------------------------------------------------------------
    # #5 Weather push (0x5F current, 0x5D forecast) + Open-Meteo fetcher
    # ------------------------------------------------------------------
    def send_weather(self, temp_c: int, weather_code: int) -> None:
        """Push current temperature (°C, signed byte) and Divoom weather icon code (1..18) via 0x5F."""
        code = int(weather_code)
        if not 1 <= code <= 18:
            raise ValueError("weather_code must be in 1..18")
        body = bytes([_signed_i8_byte(temp_c), code & 0xFF])
        self.transport.send_cmd(CMD_WEATHER_CUR, body)

    def send_weather_forecast(
        self,
        entries: Sequence[tuple[int, int]],
        dt: datetime | None = None,
    ) -> None:
        """Push forecast entries [(temp_c, weather_code), ...] via 0x5D (CmdManager.N2())."""
        if not entries:
            raise ValueError("entries must not be empty")
        if len(entries) > 127:
            raise ValueError("forecast entry count must fit one byte (<=127)")
        now = dt or datetime.now()
        year = now.year
        # Match CmdManager.N2(): [yearLo, yearHi, mon, day, hour, min, cnt, (temp, code)*cnt, 0, 0, 0]
        body = bytearray(
            [
                year & 0xFF,
                (year >> 8) & 0xFF,
                now.month & 0xFF,
                now.day & 0xFF,
                now.hour & 0xFF,
                now.minute & 0xFF,
                len(entries) & 0xFF,
            ]
        )
        for temp_c, code in entries:
            c = int(code)
            if not 1 <= c <= 18:
                raise ValueError("weather_code must be in 1..18")
            body.append(_signed_i8_byte(temp_c))
            body.append(c & 0xFF)
        body.extend(b"\x00\x00\x00")
        self.transport.send_cmd(CMD_WEATHER_FORECAST, bytes(body))

    def fetch_and_send_weather(
        self,
        city: str | None = None,
        lat: float | None = None,
        lon: float | None = None,
    ) -> dict[str, Any]:
        """Fetch live weather from Open-Meteo (no API key) and push current + forecast to MiniToo."""
        resolved_city = city or ""
        if lat is None or lon is None:
            if not city:
                raise ValueError("Provide either city name or both lat and lon")
            geo_url = (
                "https://geocoding-api.open-meteo.com/v1/search?"
                + urllib.parse.urlencode({"name": city, "count": 1, "format": "json"})
            )
            geo = _http_get_json(geo_url)
            results = geo.get("results") or []
            if not results:
                raise ValueError(f"city not found via Open-Meteo geocoding: {city}")
            top = results[0]
            lat = float(top["latitude"])
            lon = float(top["longitude"])
            resolved_city = top.get("name", city)

        wx_url = (
            "https://api.open-meteo.com/v1/forecast?"
            + urllib.parse.urlencode(
                {
                    "latitude": f"{lat:.4f}",
                    "longitude": f"{lon:.4f}",
                    "current": "temperature_2m,weather_code,is_day",
                    "hourly": "temperature_2m,weather_code,is_day",
                    "forecast_days": 5,
                    "timezone": "auto",
                }
            )
        )
        data = _http_get_json(wx_url)
        current = data.get("current") or {}
        cur_temp = int(round(float(current["temperature_2m"])))
        cur_wmo = int(current["weather_code"])
        cur_is_day = bool(current.get("is_day", 1))
        cur_code = _wmo_to_divoom(cur_wmo, is_day=cur_is_day)
        self.send_weather(cur_temp, cur_code)

        hourly = data.get("hourly") or {}
        temps = hourly.get("temperature_2m") or []
        codes = hourly.get("weather_code") or []
        is_days = hourly.get("is_day") or []
        forecast_entries: list[tuple[int, int]] = []
        for idx in range(0, min(len(temps), len(codes)), 3):
            if len(forecast_entries) >= 40:
                break
            day_flag = bool(is_days[idx]) if idx < len(is_days) else True
            forecast_entries.append(
                (int(round(float(temps[idx]))), _wmo_to_divoom(int(codes[idx]), is_day=day_flag))
            )
        if forecast_entries:
            self.send_weather_forecast(forecast_entries)

        return {
            "city": resolved_city,
            "lat": lat,
            "lon": lon,
            "temp_c": cur_temp,
            "wmo_code": cur_wmo,
            "weather_code": cur_code,
            "weather_label": WEATHER_TYPES.get(cur_code, "Unknown"),
            "forecast_count": len(forecast_entries),
        }

    # ------------------------------------------------------------------
    # #7 Spectrum / EQ visualizers (Channel/SetEq*, Draw/LocalEq + 0xBE)
    # ------------------------------------------------------------------
    def set_eq_position(self, pos: int) -> None:
        """Select built-in EQ visualizer slot (Channel/SetEqPosition)."""
        self.transport.send_json({"Command": "Channel/SetEqPosition", "EqPosition": int(pos)})

    def set_eq_time(
        self,
        seconds: int,
        *,
        clock_id: int = 2,
        is_enable: int = 1,
        start_time: int = 0,
        end_time: int = 1439,
        voice_enable: int = 0,
        week_array: list[int] | None = None,
    ) -> None:
        """Configure EQ visualizer display duration / schedule (Channel/SetEqTime)."""
        payload: dict[str, Any] = {
            "Command": "Channel/SetEqTime",
            "ClockId": int(clock_id),
            "Time": int(seconds),
            "IsEnable": int(is_enable),
            "StartTime": int(start_time),
            "EndTime": int(end_time),
            "VoiceEnable": int(voice_enable),
            "WeekArray": week_array if week_array is not None else [1, 1, 1, 1, 1, 1, 1],
        }
        self.transport.send_json(payload)

    def send_local_eq(
        self,
        path: str | Path,
        *,
        size: int = 128,
        fps: float = 8.0,
        speed: int | None = None,
        max_frames: int = 24,
        posterize_bits: int | None = None,
        file_id: str | None = None,
        delay: float = 0.015,
    ) -> dict[str, Any]:
        """Push a custom EQ animation via Draw/LocalEq + 0xBD/0xBE local server file streaming."""
        raw_frames, resolved_speed = load_media_frames(
            path,
            size=size,
            fps=fps,
            speed=speed,
            max_frames=max_frames,
            posterize_bits=posterize_bits,
        )
        payload = encode_zstd_payload(
            raw_frames,
            size=size,
            speed=resolved_speed,
            level=19,
            window_log=16,
            max_bytes=MAX_BOOT_ZSTD_BYTES,
        )
        fid = file_id or f"minitoo-eq-{int(time.time())}"
        trigger_frame = make_json_frame({"Command": "Draw/LocalEq", "FileId": fid})
        result = self.transport.stream_server_file(
            fid,
            payload,
            trigger_frame,
            expected_exts=(
                EXT_GET_ZSTD_FILE,
                EXT_GET_DECODE_FILE,
                EXT_GET_NORMAL_FILE,
                EXT_GET_JPEG_PIXEL_FILE,
            ),
            delay=delay,
        )
        return {
            **result,
            "file_id": fid,
            "frames": len(raw_frames),
            "speed_ms": resolved_speed,
            "payload_bytes": len(payload),
        }

    # ------------------------------------------------------------------
    # #8 Clock faces, startup clock, and pixel border style
    # ------------------------------------------------------------------
    def select_clock(self, clock_id: int) -> None:
        """Switch active clock face by ID (Channel/SetClockSelectId)."""
        self.transport.send_json({"Command": "Channel/SetClockSelectId", "ClockId": int(clock_id)})

    def set_startup_clock(
        self,
        clock_id: int,
        on_off: int = 1,
        image_file_id: str = "",
    ) -> None:
        """Configure startup clock face (Channel/SetConfig)."""
        self.transport.send_json(
            {
                "Command": "Channel/SetConfig",
                "StartUpClockId": int(clock_id),
                "StartUpClockOnOff": 1 if on_off else 0,
                "StartUpClockImageFileId": str(image_file_id),
            }
        )

    def set_pixel_style(self, style_id: int, image_id: str = "") -> None:
        """Set pixel display border/style (Sys/SetPixelStyle)."""
        self.transport.send_json(
            {
                "Command": "Sys/SetPixelStyle",
                "StyleId": int(style_id),
                "StylePixelImageId": str(image_id),
            }
        )
