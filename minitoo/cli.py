"""Command-line interface for Divoom MiniToo Hub (all 24 features + Dashboard + AI Companion)."""

from __future__ import annotations

import argparse
import json
import sys
import termios
import tty
import urllib.request
from pathlib import Path
from typing import Any

from .hub import DEFAULT_ADDRESS, MiniTooHub


def _pp(obj: Any) -> None:
    print(json.dumps(obj, ensure_ascii=False, indent=2, default=str))


def _post_local_server(port: int, path: str, payload: dict[str, Any]) -> dict[str, Any] | None:
    """Try forwarding quick commands to an already-running MiniToo Hub server."""
    req = urllib.request.Request(
        f"http://127.0.0.1:{port}{path}",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=2.0) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except Exception:
        return None


def _interactive_arcade(hub: MiniTooHub, game_id: int) -> int:
    hub.tools.enter_game(game_id)
    print(f"Entered game #{game_id}. Controls: WASD / Arrows = Move, Space = Action, Enter = Start/Shake, Q/Esc = Quit")
    fd = sys.stdin.fileno()
    old = termios.tcgetattr(fd)
    try:
        tty.setraw(fd)
        while True:
            ch = sys.stdin.read(1)
            if ch in ("q", "Q", "\x03"):
                break
            if ch == "\x1b":
                # Arrow escape sequence or bare Esc
                seq = sys.stdin.read(2) if sys.stdin.readable() else ""
                if seq == "[A":
                    hub.tools.game_key_tap(3)
                elif seq == "[B":
                    hub.tools.game_key_tap(4)
                elif seq == "[D":
                    hub.tools.game_key_tap(1)
                elif seq == "[C":
                    hub.tools.game_key_tap(2)
                else:
                    break
            elif ch in ("a", "A"):
                hub.tools.game_key_tap(1)
            elif ch in ("d", "D"):
                hub.tools.game_key_tap(2)
            elif ch in ("w", "W"):
                hub.tools.game_key_tap(3)
            elif ch in ("s", "S"):
                hub.tools.game_key_tap(4)
            elif ch in (" ", "j", "J"):
                hub.tools.game_key_tap(5)
            elif ch in ("\r", "\n"):
                hub.tools.game_start_or_shake()
    finally:
        termios.tcsetattr(fd, termios.TCSADRAIN, old)
        hub.tools.exit_game()
        print("\nExited game.")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="minitoo", description="Divoom MiniToo Hub CLI")
    parser.add_argument("--address", default=DEFAULT_ADDRESS)
    parser.add_argument("--channel", type=int, default=1)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--server-port", type=int, default=8765, help="Forward agent/notify to running server if available")

    sub = parser.add_subparsers(dest="cmd", required=True)

    # Server
    p_srv = sub.add_parser("serve", help="Start Web Control Center server")
    p_srv.add_argument("--host", default="127.0.0.1")
    p_srv.add_argument("--port", type=int, default=8765)

    # Media (#1, #2, #3, #4, #5, #7, #8)
    p_live = sub.add_parser("live", help="#1 Push image/GIF/video to live screen")
    p_live.add_argument("media", type=Path)
    p_live.add_argument("--codec", choices=("zstd", "jpeg"), default="zstd")
    p_live.add_argument("--fps", type=float, default=8.0)
    p_live.add_argument("--max-frames", type=int, default=24)
    p_live.add_argument("--posterize-bits", type=int, default=None)

    p_boot = sub.add_parser("boot", help="#2 Set persistent boot logo/animation")
    p_boot.add_argument("media", type=Path)
    p_boot.add_argument("--fps", type=float, default=8.0)
    p_boot.add_argument("--speed", type=int, default=None)
    p_boot.add_argument("--max-frames", type=int, default=24)
    p_boot.add_argument("--posterize-bits", type=int, default=None)

    p_photo = sub.add_parser("photo", help="#3 Push photo via 0x8F")
    p_photo.add_argument("media", type=Path)

    p_lyric = sub.add_parser("lyric", help="#4 Enter/configure lyric mode")
    p_lyric.add_argument("--bg", type=int, default=None)
    p_lyric.add_argument("--effect", type=int, default=None)

    p_weather = sub.add_parser("weather", help="#5 Push weather (manual or --city auto)")
    p_weather.add_argument("--temp", type=int, default=None)
    p_weather.add_argument("--code", type=int, default=1)
    p_weather.add_argument("--city", default=None)

    p_clock = sub.add_parser("clock", help="#8 Select clock face")
    p_clock.add_argument("clock_id", type=int)

    # Tools (#10..#17)
    p_notify = sub.add_parser("notify", help="#10 Send notification popup (0x50)")
    p_notify.add_argument("text")
    p_notify.add_argument("--icon", type=int, default=13)

    p_score = sub.add_parser("score", help="#13 Update scoreboard")
    p_score.add_argument("red", type=int)
    p_score.add_argument("blue", type=int)

    p_noise = sub.add_parser("noise", help="#14 Toggle noise meter")
    p_noise.add_argument("state", choices=("on", "off"))

    p_game = sub.add_parser("game", help="#17 Play built-in retro pixel game with keyboard")
    p_game.add_argument("game_id", type=int, help="1..15 (6=Snake, 7=Racing, 5=Bird, 1=Slot)")

    # Audio (#22..#25)
    p_src = sub.add_parser("source", help="#23 Switch audio source (bt/sd/linein/uac)")
    p_src.add_argument("mode", choices=("bt", "linein", "sd", "uac"))

    p_vol = sub.add_parser("volume", help="#23 Get or set volume")
    p_vol.add_argument("level", type=int, nargs="?")

    p_wn = sub.add_parser("whitenoise", help="#24 Control 8-channel white noise")
    p_wn.add_argument("--on", type=int, choices=(0, 1), default=None)
    p_wn.add_argument("--volumes", default=None, help="8 comma-separated ints 0..100")
    p_wn.add_argument("--time", type=int, default=0)

    p_sd = sub.add_parser("sd", help="#22 Inspect/control TF card music")
    p_sd.add_argument("action", choices=("status", "tracks", "info", "play"))
    p_sd.add_argument("--id", type=int, default=0)

    # Settings (#28)
    p_br = sub.add_parser("brightness", help="#28 Set screen brightness 0..100")
    p_br.add_argument("level", type=int)

    p_scr = sub.add_parser("screen", help="#28 Turn screen on/off")
    p_scr.add_argument("state", choices=("on", "off"))

    sub.add_parser("sync-time", help="#28 Sync Mac time to MiniToo")
    sub.add_parser("storage", help="#28 Query device storage status")

    # Mac Dashboard & AI Companion
    p_dash = sub.add_parser("dashboard", help="Push Mac dashboard snapshot or start live loop")
    p_dash.add_argument("--mode", choices=("auto", "agents", "overview", "clock", "now_playing"), default="auto")
    p_dash.add_argument("--once", action="store_true")
    p_dash.add_argument("--interval", type=float, default=3.0)

    p_agent = sub.add_parser("agent", help="Set AI coding assistant state (+ optional notification)")
    p_agent.add_argument("state", choices=("idle", "thinking", "coding", "running", "waiting", "success", "error"))
    p_agent.add_argument("--message", "-m", default="")
    p_agent.add_argument("--icon", type=int, default=13)
    p_agent.add_argument("--no-notify", action="store_true")

    args = parser.parse_args(argv)

    if args.cmd == "serve":
        from .server import main as serve_main

        sys.argv = ["minitoo-server", "--host", args.host, "--port", str(args.port), "--address", args.address]
        if args.dry_run:
            sys.argv.append("--dry-run")
        return serve_main()

    # Fast-path forwarding for agent/notify when background Hub server is already holding RFCOMM
    if not args.dry_run and args.cmd in ("agent", "notify"):
        if args.cmd == "agent":
            forwarded = _post_local_server(
                args.server_port,
                "/api/agent/state",
                {
                    "state": args.state,
                    "message": args.message,
                    "notify": False if args.no_notify else None,
                    "icon": args.icon,
                },
            )
        else:
            forwarded = _post_local_server(
                args.server_port,
                "/api/notify/send",
                {"icon": args.icon, "text": args.text},
            )
        if forwarded is not None:
            _pp(forwarded)
            return 0

    hub = MiniTooHub(address=args.address, channel=args.channel, dry_run=args.dry_run)
    if not hub.connect():
        print(f"Failed to connect to MiniToo at {args.address}", file=sys.stderr)
        return 2

    try:
        if args.cmd == "live":
            _pp(
                hub.media.send_live_media(
                    args.media,
                    codec=args.codec,
                    fps=args.fps,
                    max_frames=args.max_frames,
                    posterize_bits=args.posterize_bits,
                )
            )
        elif args.cmd == "boot":
            _pp(
                hub.media.set_boot_logo(
                    args.media,
                    fps=args.fps,
                    speed=args.speed,
                    max_frames=args.max_frames,
                    posterize_bits=args.posterize_bits,
                )
            )
        elif args.cmd == "photo":
            _pp(hub.media.send_photo(args.media))
        elif args.cmd == "lyric":
            hub.media.enter_lyric()
            if args.bg is not None or args.effect is not None:
                hub.media.set_lyric_config(args.bg or 0, args.effect or 0)
            _pp({"ok": True})
        elif args.cmd == "weather":
            if args.city:
                _pp(hub.media.fetch_and_send_weather(city=args.city))
            elif args.temp is not None:
                hub.media.send_weather(args.temp, args.code)
                _pp({"ok": True, "temp": args.temp, "code": args.code})
            else:
                _pp(hub.media.fetch_and_send_weather())
        elif args.cmd == "clock":
            hub.media.select_clock(args.clock_id)
            _pp({"ok": True, "clock_id": args.clock_id})
        elif args.cmd == "notify":
            hub.tools.send_notification(args.icon, args.text)
            _pp({"ok": True})
        elif args.cmd == "score":
            hub.tools.set_scoreboard(1, args.red, args.blue)
            _pp({"ok": True, "red": args.red, "blue": args.blue})
        elif args.cmd == "noise":
            hub.tools.set_noise_meter(args.state == "on")
            _pp({"ok": True})
        elif args.cmd == "game":
            return _interactive_arcade(hub, args.game_id)
        elif args.cmd == "source":
            hub.audio.set_audio_mode(args.mode)
            _pp({"ok": True, "mode": args.mode})
        elif args.cmd == "volume":
            if args.level is None:
                _pp({"volume": hub.audio.get_volume()})
            else:
                hub.audio.set_volume(args.level)
                _pp({"ok": True, "volume": args.level})
        elif args.cmd == "whitenoise":
            if args.on is None and args.volumes is None:
                _pp(hub.audio.get_white_noise())
            else:
                vols = [int(x) for x in args.volumes.split(",")] if args.volumes else [50] * 8
                hub.audio.set_white_noise(args.on if args.on is not None else 1, vols, time_min=args.time)
                _pp({"ok": True})
        elif args.cmd == "sd":
            if args.action == "status":
                _pp({"sd": hub.audio.get_sd_status(), "mode": hub.audio.get_sd_mode()})
            elif args.action == "tracks":
                _pp({"tracks": hub.audio.list_sd_tracks()})
            elif args.action == "info":
                _pp({"info": hub.audio.get_sd_info()})
            elif args.action == "play":
                hub.audio.play_sd_track(args.id)
                _pp({"ok": True, "track_id": args.id})
        elif args.cmd == "brightness":
            hub.settings.set_brightness(args.level)
            _pp({"ok": True, "level": args.level})
        elif args.cmd == "screen":
            hub.settings.set_screen_on(args.state == "on")
            _pp({"ok": True, "screen": args.state})
        elif args.cmd == "sync-time":
            hub.settings.sync_time()
            _pp({"ok": True})
        elif args.cmd == "storage":
            _pp(hub.settings.get_storage_status())
        elif args.cmd == "dashboard":
            if hub.dashboard is None:
                raise RuntimeError("Dashboard module unavailable")
            if args.once:
                res = hub.dashboard.push_once(mode=args.mode)
                res.pop("preview_b64", None)
                _pp(res)
            else:
                hub.dashboard.start(mode=args.mode, interval=args.interval)
                print(f"Mac dashboard running (mode={args.mode}, interval={args.interval}s). Ctrl+C to stop.")
                try:
                    import time

                    while True:
                        time.sleep(1.0)
                except KeyboardInterrupt:
                    hub.dashboard.stop()
        elif args.cmd == "agent":
            if hub.agent is None:
                raise RuntimeError("Agent module unavailable")
            res = hub.agent.set_state(
                args.state,
                message=args.message,
                notify=False if args.no_notify else None,
                icon=args.icon,
            )
            res.pop("preview_b64", None)
            _pp(res)
    finally:
        hub.disconnect()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
