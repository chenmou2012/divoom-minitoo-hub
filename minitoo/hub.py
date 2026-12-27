"""Unified facade aggregating all Divoom MiniToo Hub controllers."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from .audio import (
    AUDIO_MODES,
    MIXER_INSTRUMENTS,
    MIXER_TRACKS,
    PLAY_MODES,
    WHITE_NOISE_CHANNELS,
    AudioController,
)
from .media import LYRIC_BG_COUNT, LYRIC_EFFECT_COUNT, WEATHER_TYPES, MediaController
from .schedules import SchedulesController
from .settings import AUTO_OFF_MINS, DATE_FORMATS, LANGUAGES, LOCK_TIMES, SettingsController
from .state import HubState
from .tools import DELAY_POWER_OFF_OPTIONS, GAME_KEYS, GAMES, NOTIFICATION_ICONS, ToolsController
from .transport import DEFAULT_ADDRESS, MiniTooTransport


class MiniTooHub:
    """Single-connection coordinator for all MiniToo features."""

    def __init__(
        self,
        address: str = DEFAULT_ADDRESS,
        channel: int = 1,
        bridge_path: Path | None = None,
        state_path: Path | None = None,
        dry_run: bool = False,
    ) -> None:
        if bridge_path is None:
            candidate = Path(__file__).resolve().parent.parent / "bridge" / "divoom-bridge"
            bridge_path = candidate if candidate.exists() else None
        self.address = address
        self.channel = channel
        self.state = HubState(path=state_path)
        self.transport = MiniTooTransport(
            address=address,
            channel=channel,
            bridge_path=bridge_path,
            dry_run=dry_run,
        )
        self.media = MediaController(self.transport, self.state)
        self.tools = ToolsController(self.transport)
        self.schedules = SchedulesController(self.transport, self.state)
        self.audio = AudioController(self.transport)
        self.settings = SettingsController(self.transport, self.state)

        # Optional Mac power-user extensions (dashboard + AI companion)
        self.dashboard: Any = None
        self.agent: Any = None
        try:
            from .dashboard import MacDashboardController

            self.dashboard = MacDashboardController(self.media, tools_ctrl=self.tools)
        except Exception:
            self.dashboard = None
        try:
            from .agent_status import AgentStatusController

            self.agent = AgentStatusController(self.media, self.tools)
        except Exception:
            self.agent = None

        self.schedules.attach_auto_sync()
        self.settings.attach_auto_sync()

    def connect(self) -> bool:
        return self.transport.connect()

    def disconnect(self) -> None:
        if self.dashboard is not None:
            try:
                self.dashboard.stop()
            except Exception:
                pass
        self.transport.disconnect()

    def is_connected(self) -> bool:
        return self.transport.is_connected()

    def meta(self) -> dict[str, Any]:
        return {
            "weather_types": WEATHER_TYPES,
            "lyric_bg_count": LYRIC_BG_COUNT,
            "lyric_effect_count": LYRIC_EFFECT_COUNT,
            "notification_icons": NOTIFICATION_ICONS,
            "games": GAMES,
            "game_keys": GAME_KEYS,
            "delay_power_off_options": list(DELAY_POWER_OFF_OPTIONS),
            "languages": LANGUAGES,
            "date_formats": DATE_FORMATS,
            "lock_times": list(LOCK_TIMES),
            "auto_off_mins": list(AUTO_OFF_MINS),
            "audio_modes": AUDIO_MODES,
            "play_modes": PLAY_MODES,
            "white_noise_channels": WHITE_NOISE_CHANNELS,
            "mixer_tracks": MIXER_TRACKS,
            "mixer_instruments": MIXER_INSTRUMENTS,
        }

    def status_snapshot(self) -> dict[str, Any]:
        return {
            "connected": self.is_connected(),
            "address": self.transport.address,
            "channel": self.channel,
            "state": {
                "sys_conf": self.state.get_sys_conf(),
                "tomatoes": self.schedules.list_tomatoes(),
                "alarms": self.schedules.list_alarms(),
                "time_plans": self.schedules.list_time_plans(),
                "memorials": self.schedules.list_memorials(),
            },
            "dashboard": self.dashboard.status() if self.dashboard else None,
            "agent": self.agent.get_status() if self.agent else None,
            "meta": self.meta(),
        }
