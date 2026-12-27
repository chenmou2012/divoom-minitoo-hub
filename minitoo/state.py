"""Thread-safe persistent JSON state store for MiniToo Hub."""

from __future__ import annotations

import copy
import json
import os
import tempfile
import threading
from pathlib import Path
from typing import Any

DEFAULT_STATE_PATH = Path.home() / ".minitoo_hub_state.json"

DEFAULT_SYS_CONF: dict[str, Any] = {
    "Time24Flag": 1,
    "TemperatureMode": 0,
    "DateFormat": 0,
    "Language": 1,
    "LockScreenTime": 0,
    "ScreenProtection": 0,
    "NotificationSound": 80,
    "OnOffVolume": 1,
    "BluetoothAutoConnect": 1,
    "AutoPowerOff": 0,
    "StartupFileId": "",
    "GyrateAngle": 0,
    "MirrorFlag": 0,
    "Brightness": 80,
    "StyleId": 0,
    "StylePixelImageId": "",
}


class HubState:
    """Thread-safe JSON persistence for MiniToo settings, schedules, and metadata."""

    def __init__(self, path: Path | str | None = None) -> None:
        self.path = Path(path) if path is not None else DEFAULT_STATE_PATH
        self._lock = threading.RLock()
        self._data: dict[str, Any] = {
            "sys_conf": copy.deepcopy(DEFAULT_SYS_CONF),
            "lists": {},
            "meta": {},
        }
        self._load()

    def _load(self) -> None:
        with self._lock:
            if not self.path.exists():
                return
            try:
                raw = json.loads(self.path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                return
            if not isinstance(raw, dict):
                return
            sys_conf = copy.deepcopy(DEFAULT_SYS_CONF)
            if isinstance(raw.get("sys_conf"), dict):
                sys_conf.update(raw["sys_conf"])
            lists = raw.get("lists") if isinstance(raw.get("lists"), dict) else {}
            meta = raw.get("meta") if isinstance(raw.get("meta"), dict) else {}
            self._data = {
                "sys_conf": sys_conf,
                "lists": copy.deepcopy(lists),
                "meta": copy.deepcopy(meta),
            }

    def _save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        payload = json.dumps(self._data, indent=2, ensure_ascii=False)
        fd, tmp_name = tempfile.mkstemp(
            dir=str(self.path.parent), prefix=".minitoo_state_", suffix=".tmp"
        )
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                fh.write(payload)
            os.replace(tmp_name, self.path)
        except Exception:
            try:
                os.unlink(tmp_name)
            except OSError:
                pass
            raise

    def get_sys_conf(self) -> dict[str, Any]:
        with self._lock:
            merged = copy.deepcopy(DEFAULT_SYS_CONF)
            merged.update(copy.deepcopy(self._data["sys_conf"]))
            return merged

    def update_sys_conf(self, patch: dict[str, Any]) -> dict[str, Any]:
        with self._lock:
            self._data["sys_conf"].update(copy.deepcopy(patch))
            self._save()
            return self.get_sys_conf()

    def get_list(self, key: str) -> list[dict[str, Any]]:
        with self._lock:
            items = self._data["lists"].get(key, [])
            return copy.deepcopy(items) if isinstance(items, list) else []

    def set_list(self, key: str, items: list[dict[str, Any]]) -> None:
        with self._lock:
            self._data["lists"][key] = copy.deepcopy(list(items))
            self._save()

    def get_meta(self, key: str, default: Any = None) -> Any:
        with self._lock:
            if key not in self._data["meta"]:
                return default
            return copy.deepcopy(self._data["meta"][key])

    def set_meta(self, key: str, value: Any) -> None:
        with self._lock:
            self._data["meta"][key] = copy.deepcopy(value)
            self._save()
