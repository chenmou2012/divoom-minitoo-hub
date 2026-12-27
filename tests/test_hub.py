"""End-to-end protocol, controller, dashboard, agent, and HTTP API tests for MiniToo Hub."""

from __future__ import annotations

import base64
import io
import json
import threading
import urllib.request
from pathlib import Path

import pytest
from PIL import Image

from minitoo import protocol
from minitoo.hub import MiniTooHub
from minitoo.server import MiniTooHTTPServer


def _make_test_png(path: Path) -> Path:
    img = Image.new("RGB", (32, 32), (20, 40, 80))
    img.save(path)
    return path


def test_frame_roundtrip_and_checksum() -> None:
    # Known golden frame: 0x8B start packet for len 11937 (0x2ea1)
    f = protocol.make_frame(protocol.CMD_NEW_GIF, b"\x00" + protocol.u32le(11937))
    assert f[0] == 0x01 and f[-1] == 0x02
    assert int.from_bytes(f[1:3], "little") == len(f) - 4
    buf = bytearray(b"\xff\x00noise" + f + b"\x99")
    parsed = protocol.parse_frames(buf)
    assert parsed == [f]
    dec = protocol.decode_frame(f)
    assert dec["cmd"] == protocol.CMD_NEW_GIF

    # JSON response frame decoding
    resp_body = b"\x01\x55" + json.dumps({"Command": "Device/GetStorageStatus", "Full": 0}).encode()
    rf = protocol.make_frame(protocol.CMD_CHECK, resp_body)
    dec_r = protocol.decode_frame(rf)
    assert dec_r["orig_cmd"] == 0x01
    assert dec_r["ack_marker"] == 0x55
    assert dec_r["json"]["Full"] == 0


def test_all_controllers_dry_run(tmp_path: Path) -> None:
    hub = MiniTooHub(state_path=tmp_path / "state.json", dry_run=True)
    assert hub.connect()
    png = _make_test_png(tmp_path / "pic.png")

    # #1, #2, #3, #4, #5, #7, #8
    r1 = hub.media.send_live_media(png, codec="zstd")
    assert r1["ok"]
    r1j = hub.media.send_live_media(png, codec="jpeg")
    assert r1j["ok"]
    hub.media.set_gif_speed(120)
    r2 = hub.media.set_boot_logo(png)
    assert r2["ok"]
    r3 = hub.media.send_photo(png)
    assert r3["ok"]
    hub.media.cancel_photo()
    hub.media.enter_lyric()
    hub.media.set_lyric_config(background=20, text_effect=5)
    hub.media.send_weather(-5, 8)
    hub.media.send_weather_forecast([(22, 1), (19, 3), (15, 6)])
    hub.media.set_eq_position(3)
    hub.media.set_eq_time(60)
    hub.media.select_clock(984)
    hub.media.set_startup_clock(984, 1)
    hub.media.set_pixel_style(828, "")

    # #10..#17
    hub.tools.send_notification(11, "Hello 微信测试")
    hub.tools.set_notification_color(11, 0, 255, 100)
    hub.tools.reset_notifications()
    hub.tools.set_stopwatch(1)
    hub.tools.set_countdown(1, 5, 30)
    hub.tools.set_scoreboard(1, 12, 8)
    hub.tools.set_noise_meter(True)
    hub.tools.set_power_schedule(0, True, 1, 7, 30, 0x3E, (255, 200, 100))
    hub.tools.set_delay_power_off(1800)
    hub.tools.enter_game(6)
    hub.tools.game_key_down(1)
    hub.tools.game_key_up(1)
    hub.tools.game_start_or_shake()
    hub.tools.exit_game()

    # #18..#21
    t = hub.schedules.upsert_tomato({"TomatoName": "Focus", "WorkTime": 25})
    assert t["TomatoId"] >= 1
    hub.schedules.start_tomato(t["TomatoId"])
    hub.schedules.sync_tomatoes()
    a = hub.schedules.upsert_alarm({"AlarmName": "Morning", "EnableFlag": 1})
    hub.schedules.sync_alarms()
    p = hub.schedules.upsert_time_plan({"PlanItems": []})
    hub.schedules.sync_time_plans()
    m = hub.schedules.upsert_memorial({"MemorialName": "Bday", "MemorialMoon": 5, "MemorialDay": 1})
    hub.schedules.sync_memorials()

    # #22..#25
    hub.audio.set_audio_mode("bt")
    hub.audio.set_volume(50)
    hub.audio.toggle_play_pause()
    hub.audio.play_sd_track(0)
    hub.audio.seek_sd(30)
    hub.audio.set_play_mode("random")
    hub.audio.set_white_noise(1, [40, 20, 0, 60, 0, 0, 0, 0], time_min=30, end_status=1)
    hub.audio.enter_mixer()
    hub.audio.trigger_mix_pad(1, 0, True)
    hub.audio.select_mix_instrument(1)
    hub.audio.trigger_mix_note(1, 2)
    hub.audio.exit_mixer()

    # #28
    hub.settings.set_brightness(75)
    hub.settings.set_screen_on(True)
    hub.settings.sync_time()
    hub.settings.set_language(1)
    hub.settings.set_24h(True)
    hub.settings.set_date_format(0)
    hub.settings.set_temp_unit(False)
    hub.settings.set_lock_screen_time(60)
    hub.settings.set_auto_power_off(30)
    hub.settings.set_bt_auto_connect(True)
    hub.settings.set_save_volume(True)
    hub.settings.set_song_display(True)

    # Dashboard & AI Companion
    assert hub.dashboard is not None
    dres = hub.dashboard.push_once(mode="overview")
    assert dres["ok"] and dres.get("preview_b64")
    assert hub.agent is not None
    ares = hub.agent.set_state("coding", message="Testing", notify=True)
    assert ares["ok"] and ares["state"] == "coding"
    hub.disconnect()


def test_http_server_endpoints(tmp_path: Path) -> None:
    hub = MiniTooHub(state_path=tmp_path / "srv_state.json", dry_run=True)
    hub.connect()
    srv = MiniTooHTTPServer(("127.0.0.1", 0), hub)
    port = srv.server_address[1]
    th = threading.Thread(target=srv.serve_forever, daemon=True)
    th.start()

    def get(path: str) -> dict:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}{path}", timeout=5) as r:
            return json.loads(r.read().decode())

    def post(path: str, payload: dict) -> dict:
        req = urllib.request.Request(
            f"http://127.0.0.1:{port}{path}",
            data=json.dumps(payload).encode(),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=5) as r:
            return json.loads(r.read().decode())

    try:
        st = get("/api/status")
        assert st["connected"] is True
        assert "games" in st["meta"]

        # Upload PNG via base64 JSON API
        buf = io.BytesIO()
        Image.new("RGB", (16, 16), (255, 100, 0)).save(buf, format="PNG")
        b64 = base64.b64encode(buf.getvalue()).decode()
        assert post("/api/media/upload", {"target": "live", "filename": "a.png", "data_b64": b64})["ok"]
        assert post("/api/media/upload", {"target": "boot", "filename": "a.png", "data_b64": b64})["ok"]
        assert post("/api/notify/send", {"icon": 11, "text": "Hi"})["ok"]
        assert post("/api/game/enter", {"game_id": 6})["ok"]
        assert post("/api/game/key", {"action": "down", "key": 1})["ok"]
        assert post("/api/game/exit", {})["ok"]
        assert post("/api/audio/whitenoise", {"on_off": 1, "volumes": [50] * 8, "time_min": 15, "end_status": 1})["ok"]
        assert post("/api/settings/brightness", {"level": 80})["ok"]
        assert post("/api/dashboard/snapshot", {"mode": "clock"})["ok"]
        assert post("/api/dashboard/snapshot", {"mode": "agents"})["ok"]
        fleet = get("/api/agents/live")
        assert fleet["ok"] and len(fleet["agents"]) == 5
        assert post("/api/agent/state", {"state": "success", "message": "Done!", "notify": True})["ok"]
        assert len(get("/api/logs")["logs"]) > 0
    finally:
        srv.shutdown()
        srv.server_close()
        hub.disconnect()
