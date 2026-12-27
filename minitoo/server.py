"""Local HTTP REST + static Web Control Center server for Divoom MiniToo Hub."""

from __future__ import annotations

import argparse
import base64
import json
import mimetypes
import tempfile
import traceback
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

from .hub import DEFAULT_ADDRESS, MiniTooHub

WEB_DIR = Path(__file__).resolve().parent.parent / "web"


class MiniTooHTTPServer(ThreadingHTTPServer):
    allow_reuse_address = True
    daemon_threads = True

    def __init__(self, server_address: tuple[str, int], hub: MiniTooHub) -> None:
        self.hub = hub
        super().__init__(server_address, MiniTooRequestHandler)


class MiniTooRequestHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, format: str, *args: Any) -> None:
        # Suppress noisy per-request stderr spam; errors still logged explicitly
        pass

    @property
    def hub(self) -> MiniTooHub:
        return self.server.hub  # type: ignore[attr-defined]

    def _send_json(self, data: Any, status: int = HTTPStatus.OK) -> None:
        body = json.dumps(data, ensure_ascii=False, default=str).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(body)

    def _send_bytes(self, data: bytes, content_type: str, status: int = HTTPStatus.OK) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        self.wfile.write(data)

    def _read_json(self) -> dict[str, Any]:
        length = int(self.headers.get("Content-Length", "0") or "0")
        if length <= 0:
            return {}
        raw = self.rfile.read(length)
        if not raw:
            return {}
        parsed = json.loads(raw.decode("utf-8"))
        if not isinstance(parsed, dict):
            raise ValueError("JSON body must be an object")
        return parsed

    def _serve_static(self, rel_path: str) -> None:
        clean = rel_path.lstrip("/") or "index.html"
        target = (WEB_DIR / clean).resolve()
        if not str(target).startswith(str(WEB_DIR.resolve())) or not target.is_file():
            self._send_json({"ok": False, "error": f"Not found: {rel_path}"}, HTTPStatus.NOT_FOUND)
            return
        ctype, _ = mimetypes.guess_type(str(target))
        if target.suffix == ".js":
            ctype = "application/javascript; charset=utf-8"
        elif target.suffix == ".css":
            ctype = "text/css; charset=utf-8"
        elif target.suffix == ".html":
            ctype = "text/html; charset=utf-8"
        self._send_bytes(target.read_bytes(), ctype or "application/octet-stream")

    def do_OPTIONS(self) -> None:
        self.send_response(HTTPStatus.NO_CONTENT)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, DELETE, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.send_header("Content-Length", "0")
        self.end_headers()

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path
        qs = parse_qs(parsed.query)
        try:
            if not path.startswith("/api/"):
                self._serve_static(path)
                return
            self._handle_get(path, qs)
        except Exception as exc:
            traceback.print_exc()
            self._send_json({"ok": False, "error": str(exc)}, HTTPStatus.INTERNAL_SERVER_ERROR)

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path
        try:
            body = self._read_json()
            self._handle_post(path, body)
        except ValueError as exc:
            self._send_json({"ok": False, "error": str(exc)}, HTTPStatus.BAD_REQUEST)
        except Exception as exc:
            traceback.print_exc()
            self._send_json({"ok": False, "error": str(exc)}, HTTPStatus.INTERNAL_SERVER_ERROR)

    def do_DELETE(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path
        try:
            body = self._read_json()
            self._handle_delete(path, body)
        except ValueError as exc:
            self._send_json({"ok": False, "error": str(exc)}, HTTPStatus.BAD_REQUEST)
        except Exception as exc:
            traceback.print_exc()
            self._send_json({"ok": False, "error": str(exc)}, HTTPStatus.INTERNAL_SERVER_ERROR)

    def _ensure_connected(self) -> None:
        if not self.hub.is_connected():
            ok = self.hub.connect()
            if not ok:
                raise RuntimeError(f"Failed to connect to MiniToo ({self.hub.address})")

    # ── GET routes ───────────────────────────────────────────────────────
    def _handle_get(self, path: str, qs: dict[str, list[str]]) -> None:
        h = self.hub
        if path == "/api/status":
            self._send_json(h.status_snapshot())
            return
        if path == "/api/logs":
            limit = int((qs.get("limit") or ["120"])[0])
            self._send_json({"ok": True, "logs": h.transport.get_logs(limit=limit)})
            return
        if path == "/api/lyric/config":
            self._ensure_connected()
            self._send_json({"ok": True, "config": h.media.get_lyric_config()})
            return
        if path == "/api/tool/stopwatch":
            self._ensure_connected()
            self._send_json({"ok": True, "data": h.tools.get_stopwatch()})
            return
        if path == "/api/tool/countdown":
            self._ensure_connected()
            self._send_json({"ok": True, "data": h.tools.get_countdown()})
            return
        if path == "/api/tool/scoreboard":
            self._ensure_connected()
            self._send_json({"ok": True, "data": h.tools.get_scoreboard()})
            return
        if path == "/api/tool/noise":
            self._ensure_connected()
            self._send_json({"ok": True, "data": h.tools.get_noise_meter()})
            return
        if path == "/api/power/schedules":
            self._ensure_connected()
            self._send_json({"ok": True, "slots": h.tools.get_power_schedules()})
            return
        if path == "/api/power/delay":
            self._ensure_connected()
            self._send_json({"ok": True, "data": h.tools.get_delay_power_off()})
            return
        if path == "/api/schedules":
            self._send_json(
                {
                    "ok": True,
                    "tomatoes": h.schedules.list_tomatoes(),
                    "alarms": h.schedules.list_alarms(),
                    "time_plans": h.schedules.list_time_plans(),
                    "memorials": h.schedules.list_memorials(),
                }
            )
            return
        if path == "/api/audio/sd/status":
            self._ensure_connected()
            self._send_json({"ok": True, "sd": h.audio.get_sd_status(), "mode": h.audio.get_sd_mode()})
            return
        if path == "/api/audio/sd/tracks":
            self._ensure_connected()
            self._send_json({"ok": True, "tracks": h.audio.list_sd_tracks()})
            return
        if path == "/api/audio/sd/info":
            self._ensure_connected()
            self._send_json({"ok": True, "info": h.audio.get_sd_info()})
            return
        if path == "/api/audio/volume":
            self._ensure_connected()
            self._send_json({"ok": True, "volume": h.audio.get_volume()})
            return
        if path == "/api/audio/whitenoise":
            self._ensure_connected()
            self._send_json({"ok": True, "data": h.audio.get_white_noise()})
            return
        if path == "/api/settings":
            self._send_json({"ok": True, "sys_conf": h.state.get_sys_conf()})
            return
        if path == "/api/settings/storage":
            self._ensure_connected()
            self._send_json({"ok": True, "storage": h.settings.get_storage_status()})
            return
        if path == "/api/dashboard/status":
            if h.dashboard is None:
                self._send_json({"ok": False, "error": "Dashboard module unavailable"}, HTTPStatus.SERVICE_UNAVAILABLE)
                return
            self._send_json({"ok": True, **h.dashboard.status()})
            return
        if path == "/api/agent/status":
            if h.agent is None:
                self._send_json({"ok": False, "error": "Agent module unavailable"}, HTTPStatus.SERVICE_UNAVAILABLE)
                return
            self._send_json({"ok": True, **h.agent.get_status()})
            return
        if path == "/api/agents/live":
            if h.dashboard is None:
                self._send_json({"ok": False, "error": "Dashboard/monitor unavailable"}, HTTPStatus.SERVICE_UNAVAILABLE)
                return
            self._send_json({"ok": True, **h.dashboard.agent_monitor.collect()})
            return
        self._send_json({"ok": False, "error": f"Unknown GET endpoint: {path}"}, HTTPStatus.NOT_FOUND)

    # ── POST routes ──────────────────────────────────────────────────────
    def _handle_post(self, path: str, body: dict[str, Any]) -> None:
        h = self.hub
        if path == "/api/connect":
            ok = h.connect()
            self._send_json({"ok": ok, "connected": h.is_connected(), "address": h.address})
            return
        if path == "/api/disconnect":
            h.disconnect()
            self._send_json({"ok": True, "connected": False})
            return

        # Media & Display (#1, #2, #3, #4, #5, #7, #8)
        if path == "/api/media/upload":
            self._ensure_connected()
            target = str(body.get("target", "live"))
            filename = str(body.get("filename", "upload.png"))
            data_b64 = str(body.get("data_b64", ""))
            if "," in data_b64 and data_b64.startswith("data:"):
                data_b64 = data_b64.split(",", 1)[1]
            raw = base64.b64decode(data_b64)
            suffix = Path(filename).suffix.lower() or ".png"
            size = int(body.get("size") or 128)
            fps = float(body.get("fps") or 8.0)
            speed = int(body["speed"]) if body.get("speed") not in (None, "") else None
            max_frames = int(body.get("max_frames") or 24)
            posterize = int(body["posterize_bits"]) if body.get("posterize_bits") not in (None, "") else None
            codec = str(body.get("codec") or "zstd")

            with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tf:
                tf.write(raw)
                tmp_path = Path(tf.name)
            try:
                if target == "boot":
                    res = h.media.set_boot_logo(
                        tmp_path,
                        size=size,
                        fps=fps,
                        speed=speed,
                        max_frames=max_frames,
                        posterize_bits=posterize,
                    )
                elif target == "photo":
                    res = h.media.send_photo(tmp_path, size=size, enter_photo=bool(body.get("enter_photo", True)))
                elif target == "eq":
                    res = h.media.send_local_eq(
                        tmp_path,
                        size=size,
                        fps=fps,
                        speed=speed,
                        max_frames=max_frames,
                        posterize_bits=posterize,
                    )
                else:
                    res = h.media.send_live_media(
                        tmp_path,
                        size=size,
                        fps=fps,
                        speed=speed,
                        max_frames=max_frames,
                        posterize_bits=posterize,
                        codec=codec,
                    )
            finally:
                tmp_path.unlink(missing_ok=True)
            self._send_json({"ok": bool(res.get("ok", True)) if isinstance(res, dict) else True, "result": res})
            return

        if path == "/api/media/gif-speed":
            self._ensure_connected()
            h.media.set_gif_speed(int(body["speed"]))
            self._send_json({"ok": True})
            return
        if path == "/api/media/photo-cancel":
            self._ensure_connected()
            h.media.cancel_photo()
            self._send_json({"ok": True})
            return
        if path == "/api/lyric/enter":
            self._ensure_connected()
            h.media.enter_lyric()
            self._send_json({"ok": True})
            return
        if path == "/api/lyric/config":
            self._ensure_connected()
            h.media.set_lyric_config(int(body.get("background", 0)), int(body.get("text_effect", 0)))
            self._send_json({"ok": True})
            return
        if path == "/api/weather/send":
            self._ensure_connected()
            h.media.send_weather(int(body["temp"]), int(body["code"]))
            self._send_json({"ok": True})
            return
        if path == "/api/weather/auto":
            self._ensure_connected()
            res = h.media.fetch_and_send_weather(
                city=body.get("city") or None,
                lat=float(body["lat"]) if body.get("lat") is not None else None,
                lon=float(body["lon"]) if body.get("lon") is not None else None,
            )
            self._send_json({"ok": True, "weather": res})
            return
        if path == "/api/eq/position":
            self._ensure_connected()
            h.media.set_eq_position(int(body["position"]))
            self._send_json({"ok": True})
            return
        if path == "/api/eq/time":
            self._ensure_connected()
            h.media.set_eq_time(int(body["seconds"]))
            self._send_json({"ok": True})
            return
        if path == "/api/clock/select":
            self._ensure_connected()
            h.media.select_clock(int(body["clock_id"]))
            self._send_json({"ok": True})
            return
        if path == "/api/clock/startup":
            self._ensure_connected()
            h.media.set_startup_clock(
                int(body["clock_id"]),
                on_off=int(body.get("on_off", 1)),
                image_file_id=str(body.get("image_file_id", "")),
            )
            self._send_json({"ok": True})
            return
        if path == "/api/clock/style":
            self._ensure_connected()
            h.media.set_pixel_style(int(body["style_id"]), str(body.get("image_id", "")))
            self._send_json({"ok": True})
            return

        # Tools & Notifications (#10..#16)
        if path == "/api/notify/send":
            self._ensure_connected()
            h.tools.send_notification(int(body.get("icon", 13)), str(body.get("text", "")))
            self._send_json({"ok": True})
            return
        if path == "/api/notify/color":
            self._ensure_connected()
            h.tools.set_notification_color(int(body["index"]), int(body["r"]), int(body["g"]), int(body["b"]))
            self._send_json({"ok": True})
            return
        if path == "/api/notify/reset":
            self._ensure_connected()
            h.tools.reset_notifications()
            self._send_json({"ok": True})
            return
        if path == "/api/tool/stopwatch":
            self._ensure_connected()
            h.tools.set_stopwatch(int(body["status"]))
            self._send_json({"ok": True})
            return
        if path == "/api/tool/countdown":
            self._ensure_connected()
            h.tools.set_countdown(int(body.get("on_off", 1)), int(body.get("minutes", 0)), int(body.get("seconds", 0)))
            self._send_json({"ok": True})
            return
        if path == "/api/tool/scoreboard":
            self._ensure_connected()
            h.tools.set_scoreboard(int(body.get("on_off", 1)), int(body.get("red", 0)), int(body.get("blue", 0)))
            self._send_json({"ok": True})
            return
        if path == "/api/tool/noise":
            self._ensure_connected()
            h.tools.set_noise_meter(bool(body.get("enabled", True)))
            self._send_json({"ok": True})
            return
        if path == "/api/power/schedule":
            self._ensure_connected()
            rgb = body.get("rgb", [255, 255, 255])
            h.tools.set_power_schedule(
                slot=int(body["slot"]),
                enable=bool(body.get("enable", True)),
                mode=int(body.get("mode", 1)),
                hour=int(body.get("hour", 8)),
                minute=int(body.get("minute", 0)),
                week_mask=int(body.get("week_mask", 0x7F)),
                rgb=(int(rgb[0]), int(rgb[1]), int(rgb[2])),
            )
            self._send_json({"ok": True})
            return
        if path == "/api/power/delay":
            self._ensure_connected()
            h.tools.set_delay_power_off(int(body["seconds"]))
            self._send_json({"ok": True})
            return

        # Arcade Games (#17)
        if path == "/api/game/enter":
            self._ensure_connected()
            h.tools.enter_game(int(body["game_id"]))
            self._send_json({"ok": True})
            return
        if path == "/api/game/exit":
            self._ensure_connected()
            h.tools.exit_game()
            self._send_json({"ok": True})
            return
        if path == "/api/game/key":
            self._ensure_connected()
            action = str(body.get("action", "tap"))
            if action == "start":
                h.tools.game_start_or_shake()
            elif action == "down":
                h.tools.game_key_down(int(body["key"]))
            elif action == "up":
                h.tools.game_key_up(int(body["key"]))
            else:
                h.tools.game_key_tap(int(body["key"]))
            self._send_json({"ok": True})
            return

        # Schedules (#18..#21)
        if path == "/api/schedules/tomato":
            self._ensure_connected()
            item = h.schedules.upsert_tomato(body)
            self._send_json({"ok": True, "item": item, "tomatoes": h.schedules.list_tomatoes()})
            return
        if path == "/api/schedules/tomato/start":
            self._ensure_connected()
            h.schedules.start_tomato(int(body["id"]))
            self._send_json({"ok": True})
            return
        if path == "/api/schedules/alarm":
            self._ensure_connected()
            item = h.schedules.upsert_alarm(body)
            self._send_json({"ok": True, "item": item, "alarms": h.schedules.list_alarms()})
            return
        if path == "/api/schedules/planner":
            self._ensure_connected()
            item = h.schedules.upsert_time_plan(body)
            self._send_json({"ok": True, "item": item, "time_plans": h.schedules.list_time_plans()})
            return
        if path == "/api/schedules/memorial":
            self._ensure_connected()
            item = h.schedules.upsert_memorial(body)
            self._send_json({"ok": True, "item": item, "memorials": h.schedules.list_memorials()})
            return
        if path == "/api/schedules/sync":
            self._ensure_connected()
            kind = str(body.get("kind", "all"))
            if kind in ("all", "tomato"):
                h.schedules.sync_tomatoes()
            if kind in ("all", "alarm"):
                h.schedules.sync_alarms()
            if kind in ("all", "planner"):
                h.schedules.sync_time_plans()
            if kind in ("all", "memorial"):
                h.schedules.sync_memorials()
            self._send_json({"ok": True, "synced": kind})
            return

        # Audio & Mixer (#22..#25)
        if path == "/api/audio/sd/play":
            self._ensure_connected()
            h.audio.play_sd_track(int(body["track_id"]))
            self._send_json({"ok": True})
            return
        if path == "/api/audio/sd/seek":
            self._ensure_connected()
            h.audio.seek_sd(int(body["seconds"]))
            self._send_json({"ok": True})
            return
        if path == "/api/audio/sd/mode":
            self._ensure_connected()
            h.audio.set_play_mode(body["play_mode"])
            self._send_json({"ok": True})
            return
        if path == "/api/audio/control":
            self._ensure_connected()
            action = str(body.get("action", "toggle"))
            if action == "play":
                h.audio.set_play_status(True)
            elif action == "pause":
                h.audio.set_play_status(False)
            elif action == "prev":
                h.audio.prev_track()
            elif action == "next":
                h.audio.next_track()
            else:
                h.audio.toggle_play_pause()
            self._send_json({"ok": True})
            return
        if path == "/api/audio/source":
            self._ensure_connected()
            h.audio.set_audio_mode(body["mode"])
            self._send_json({"ok": True})
            return
        if path == "/api/audio/volume":
            self._ensure_connected()
            h.audio.set_volume(int(body["volume"]))
            self._send_json({"ok": True})
            return
        if path == "/api/audio/whitenoise":
            self._ensure_connected()
            h.audio.set_white_noise(
                on_off=int(body.get("on_off", 1)),
                volumes=[int(v) for v in body.get("volumes", [0] * 8)],
                time_min=int(body.get("time_min", 0)),
                end_status=int(body.get("end_status", 1)),
            )
            self._send_json({"ok": True})
            return
        if path == "/api/audio/mixer":
            self._ensure_connected()
            action = str(body.get("action", ""))
            if action == "enter":
                h.audio.enter_mixer()
            elif action == "exit":
                h.audio.exit_mixer()
            elif action == "pad":
                h.audio.trigger_mix_pad(int(body["track"]), int(body["button"]), bool(body.get("on", True)))
            elif action == "instrument":
                h.audio.select_mix_instrument(int(body["tab"]))
            elif action == "note":
                h.audio.trigger_mix_note(int(body["tab"]), int(body["note"]))
            else:
                raise ValueError(f"Unknown mixer action: {action}")
            self._send_json({"ok": True})
            return

        # System Settings (#28)
        if path == "/api/settings/brightness":
            self._ensure_connected()
            h.settings.set_brightness(int(body["level"]), binary=bool(body.get("binary", False)))
            self._send_json({"ok": True})
            return
        if path == "/api/settings/screen":
            self._ensure_connected()
            h.settings.set_screen_on(bool(body.get("on", True)))
            self._send_json({"ok": True})
            return
        if path == "/api/settings/sync-time":
            self._ensure_connected()
            h.settings.sync_time()
            self._send_json({"ok": True})
            return
        if path == "/api/settings/update":
            self._ensure_connected()
            if "language" in body:
                h.settings.set_language(int(body["language"]))
            if "time_24h" in body:
                h.settings.set_24h(bool(body["time_24h"]))
            if "date_format" in body:
                h.settings.set_date_format(int(body["date_format"]))
            if "temp_fahrenheit" in body:
                h.settings.set_temp_unit(bool(body["temp_fahrenheit"]))
            if "lock_screen_time" in body:
                h.settings.set_lock_screen_time(int(body["lock_screen_time"]))
            if "notification_volume" in body:
                h.settings.set_notification_volume(int(body["notification_volume"]))
            if "auto_power_off" in body:
                h.settings.set_auto_power_off(int(body["auto_power_off"]))
            if "bt_auto_connect" in body:
                h.settings.set_bt_auto_connect(bool(body["bt_auto_connect"]))
            if "save_volume" in body:
                h.settings.set_save_volume(bool(body["save_volume"]))
            if "song_display" in body:
                h.settings.set_song_display(bool(body["song_display"]))
            self._send_json({"ok": True, "sys_conf": h.state.get_sys_conf()})
            return
        if path == "/api/settings/clear-storage":
            if not body.get("confirm"):
                raise ValueError("confirm=true is required to clear storage")
            self._ensure_connected()
            h.settings.clear_storage()
            self._send_json({"ok": True})
            return

        # Mac Dashboard & AI Companion
        if path == "/api/dashboard/start":
            if h.dashboard is None:
                raise RuntimeError("Dashboard module unavailable")
            self._ensure_connected()
            res = h.dashboard.start(
                mode=str(body.get("mode", "auto")),
                interval=float(body.get("interval", 3.0)),
                auto_notify=body.get("auto_notify", None),
            )
            self._send_json({"ok": True, **(res if isinstance(res, dict) else h.dashboard.status())})
            return
        if path == "/api/dashboard/stop":
            if h.dashboard is not None:
                h.dashboard.stop()
            self._send_json({"ok": True, "running": False})
            return
        if path == "/api/dashboard/snapshot":
            if h.dashboard is None:
                raise RuntimeError("Dashboard module unavailable")
            self._ensure_connected()
            res = h.dashboard.push_once(mode=body.get("mode") or None)
            self._send_json({"ok": True, **(res if isinstance(res, dict) else {})})
            return
        if path == "/api/agent/state":
            if h.agent is None:
                raise RuntimeError("Agent status module unavailable")
            self._ensure_connected()
            res = h.agent.set_state(
                state=str(body.get("state", "idle")),
                message=str(body.get("message", "")),
                notify=body.get("notify", None),
                icon=int(body.get("icon", 13)),
            )
            self._send_json({"ok": True, **(res if isinstance(res, dict) else {})})
            return

        self._send_json({"ok": False, "error": f"Unknown POST endpoint: {path}"}, HTTPStatus.NOT_FOUND)

    # ── DELETE routes ────────────────────────────────────────────────────
    def _handle_delete(self, path: str, body: dict[str, Any]) -> None:
        h = self.hub
        if path == "/api/schedules/tomato":
            self._ensure_connected()
            h.schedules.delete_tomato(int(body["id"]))
            self._send_json({"ok": True, "tomatoes": h.schedules.list_tomatoes()})
            return
        if path == "/api/schedules/alarm":
            self._ensure_connected()
            h.schedules.delete_alarm(int(body["id"]))
            self._send_json({"ok": True, "alarms": h.schedules.list_alarms()})
            return
        if path == "/api/schedules/planner":
            self._ensure_connected()
            h.schedules.delete_time_plan(int(body["id"]))
            self._send_json({"ok": True, "time_plans": h.schedules.list_time_plans()})
            return
        if path == "/api/schedules/memorial":
            self._ensure_connected()
            h.schedules.delete_memorial(int(body["id"]))
            self._send_json({"ok": True, "memorials": h.schedules.list_memorials()})
            return
        self._send_json({"ok": False, "error": f"Unknown DELETE endpoint: {path}"}, HTTPStatus.NOT_FOUND)


def main() -> int:
    parser = argparse.ArgumentParser(description="Divoom MiniToo Hub Web Control Center Server")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--address", default=DEFAULT_ADDRESS, help="MiniToo Bluetooth MAC address")
    parser.add_argument("--channel", type=int, default=1)
    parser.add_argument("--no-connect", action="store_true", help="Do not connect Bluetooth on startup")
    parser.add_argument("--dry-run", action="store_true", help="Run without Bluetooth hardware")
    args = parser.parse_args()

    hub = MiniTooHub(address=args.address, channel=args.channel, dry_run=args.dry_run)
    if not args.no_connect:
        try:
            ok = hub.connect()
            print(f"[MiniTooHub] Bluetooth connect({args.address} ch={args.channel}): {ok}", flush=True)
        except Exception as exc:
            print(f"[MiniTooHub] Initial connect failed (will retry on demand): {exc}", flush=True)

    srv = MiniTooHTTPServer((args.host, args.port), hub)
    print(f"[MiniTooHub] Web Control Center running at http://{args.host}:{args.port}", flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()
        hub.disconnect()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
