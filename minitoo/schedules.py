"""Local CRUD and SPP_JSON (0x01) auto-sync for Tomato, Alarm, TimePlan, and Memorial on MiniToo."""

from __future__ import annotations

import json
import time
from typing import Any

from .protocol import CMD_JSON


def _next_id(items: list[dict[str, Any]], field: str) -> int:
    max_id = 0
    for item in items:
        try:
            max_id = max(max_id, int(item.get(field, 0)))
        except (TypeError, ValueError):
            continue
    return max_id + 1


def _normalize_tomato(raw: dict[str, Any], tomato_id: int) -> dict[str, Any]:
    return {
        "TomatoId": int(raw.get("TomatoId") or tomato_id),
        "TomatoName": str(raw.get("TomatoName", "Focus")),
        "TomatoExplain": str(raw.get("TomatoExplain", "")),
        "WorkTime": int(raw.get("WorkTime", 25)),
        "ShortRestTime": int(raw.get("ShortRestTime", 5)),
        "LongRestTime": int(raw.get("LongRestTime", 15)),
        "TimeCyclerType": int(raw.get("TimeCyclerType", 4)),
        "ImageFileId": str(raw.get("ImageFileId", "")),
        "SoundOnOff": int(raw.get("SoundOnOff", 1)),
        "SoundType": int(raw.get("SoundType", 1)),
        "SoundSystem": int(raw.get("SoundSystem", 1)),
        "SoundVoiceFileId": str(raw.get("SoundVoiceFileId", "")),
        "FinishFlag": int(raw.get("FinishFlag", 0)),
        "TargetDate": int(raw.get("TargetDate", 0)),
        "EstimateTime": int(raw.get("EstimateTime", 0)),
        "SoundVolume": max(0, min(100, int(raw.get("SoundVolume", 80)))),
    }


def _normalize_alarm(raw: dict[str, Any], alarm_id: int) -> dict[str, Any]:
    repeat = raw.get("RepeatArray")
    if not isinstance(repeat, list) or len(repeat) != 7:
        repeat = [0, 0, 0, 0, 0, 0, 0]
    else:
        repeat = [1 if int(v) else 0 for v in repeat]
    lcd_imgs = raw.get("LcdImageArray")
    if not isinstance(lcd_imgs, list):
        lcd_imgs = []
    return {
        "AlarmId": int(raw.get("AlarmId") or alarm_id),
        "AlarmName": str(raw.get("AlarmName", "Alarm")),
        "AlarmTime": int(raw.get("AlarmTime", int(time.time()) + 3600)),
        "Color": str(raw.get("Color", "")),
        "EarlyFlag": int(raw.get("EarlyFlag", 0)),
        "EnableFlag": 1 if int(raw.get("EnableFlag", 1)) else 0,
        "ImageFileId": str(raw.get("ImageFileId", "")),
        "LcdImageArray": [str(x) for x in lcd_imgs],
        "MusicInfo": str(raw.get("MusicInfo", "")),
        "RecordFileId": str(raw.get("RecordFileId", "")),
        "RepeatArray": repeat,
        "SoundFm": float(raw.get("SoundFm", 0.0)),
        "SoundSystem": int(raw.get("SoundSystem", 1)),
        "SoundType": int(raw.get("SoundType", 1)),
        "UpdateTime": int(raw.get("UpdateTime", int(time.time()))),
        "Volume": max(0, min(100, int(raw.get("Volume", 80)))),
    }


def _normalize_plan_item(raw: dict[str, Any], list_id: int) -> dict[str, Any]:
    cycle = raw.get("PlanItemCycle")
    if not isinstance(cycle, list) or len(cycle) != 7:
        cycle = [{"Week": 1} for _ in range(7)]
    else:
        norm_cycle = []
        for entry in cycle:
            if isinstance(entry, dict):
                norm_cycle.append({"Week": 1 if int(entry.get("Week", 0)) else 0})
            else:
                norm_cycle.append({"Week": 1 if int(entry) else 0})
        cycle = norm_cycle
    return {
        "ListId": int(raw.get("ListId", list_id)),
        "PlanItemClockId": int(raw.get("PlanItemClockId", 0)),
        "PlanItemCycle": cycle,
        "PlanItemStart": int(raw.get("PlanItemStart", 0)),
        "PlanItemEnd": int(raw.get("PlanItemEnd", 3600)),
        "PlanItemFileId": str(raw.get("PlanItemFileId", "")),
        "PlanItemType": int(raw.get("PlanItemType", 0)),
        "PlanItemVoiceStatus": int(raw.get("PlanItemVoiceStatus", 0)),
    }


def _normalize_time_plan(raw: dict[str, Any], plan_id: int) -> dict[str, Any]:
    raw_items = raw.get("PlanItem") or []
    items = [_normalize_plan_item(it, idx) for idx, it in enumerate(raw_items)]
    return {
        "PlanID": int(raw.get("PlanID") or plan_id),
        "PlanName": str(raw.get("PlanName", "Daily Plan")),
        "IsEnable": 1 if int(raw.get("IsEnable", 1)) else 0,
        "TimePlanUpdateTime": int(raw.get("TimePlanUpdateTime", int(time.time()))),
        "PlanItem": items,
    }


def _normalize_memorial(raw: dict[str, Any], memorial_id: int) -> dict[str, Any]:
    lcd_imgs = raw.get("LcdImageArray")
    if not isinstance(lcd_imgs, list):
        lcd_imgs = []
    return {
        "MemorialId": int(raw.get("MemorialId") or memorial_id),
        "MemorialName": str(raw.get("MemorialName", "Memorial")),
        "MemorialMoon": int(raw.get("MemorialMoon", 1)),
        "MemorialDay": int(raw.get("MemorialDay", 1)),
        "MemorialTime": int(raw.get("MemorialTime", int(time.time()))),
        "ImageFileId": str(raw.get("ImageFileId", "")),
        "RecordFileId": str(raw.get("RecordFileId", "")),
        "LcdImageArray": [str(x) for x in lcd_imgs],
    }


def _extract_json_payload(rx: dict[str, Any]) -> dict[str, Any] | None:
    payload = rx.get("json")
    if isinstance(payload, dict):
        return payload
    if rx.get("cmd") == CMD_JSON or rx.get("orig_cmd") == CMD_JSON:
        data = rx.get("data") or b""
        if data:
            try:
                parsed = json.loads(data.decode("utf-8"))
                if isinstance(parsed, dict):
                    return parsed
            except (UnicodeDecodeError, json.JSONDecodeError):
                return None
    return None


class SchedulesController:
    """Manage local Tomato, Alarm, TimePlan, and Memorial data and sync via 0x01 SPP_JSON."""

    def __init__(self, transport: Any, state: Any) -> None:
        self.transport = transport
        self.state = state
        self._listener_attached = False

    # ------------------------------------------------------------------
    # #18 Tomato (Pomodoro)
    # ------------------------------------------------------------------
    def list_tomatoes(self) -> list[dict[str, Any]]:
        return self.state.get_list("tomatoes")

    def upsert_tomato(self, item: dict[str, Any], sync: bool = True) -> dict[str, Any]:
        items = self.state.get_list("tomatoes")
        tid = int(item.get("TomatoId") or _next_id(items, "TomatoId"))
        record = _normalize_tomato(item, tid)
        replaced = False
        for i, existing in enumerate(items):
            if int(existing.get("TomatoId", -1)) == tid:
                items[i] = record
                replaced = True
                break
        if not replaced:
            items.append(record)
        self.state.set_list("tomatoes", items)
        if sync:
            payload = dict(record)
            payload["Command"] = "Tomato/Set"
            payload["TomatoExplain"] = ""
            self.transport.send_json(payload)
        return record

    def delete_tomato(self, tomato_id: int) -> dict[str, Any]:
        tid = int(tomato_id)
        items = [it for it in self.state.get_list("tomatoes") if int(it.get("TomatoId", -1)) != tid]
        self.state.set_list("tomatoes", items)
        self.transport.send_json({"Command": "Tomato/Delete", "TomatoId": tid})
        return {"ok": True, "TomatoId": tid}

    def start_tomato(self, tomato_id: int) -> dict[str, Any]:
        tid = int(tomato_id)
        self.transport.send_json({"Command": "Tomato/Start", "TomatoId": tid})
        return {"ok": True, "TomatoId": tid}

    def listen_tomato(self, sound_type: int, start_flag: int, volume: int = 80) -> dict[str, Any]:
        payload = {
            "Command": "Tomato/Listen",
            "SoundType": int(sound_type),
            "StartFlag": 1 if start_flag else 0,
            "Volume": max(0, min(100, int(volume))),
        }
        self.transport.send_json(payload)
        return {"ok": True, **payload}

    def set_tomato_listen_volume(self, volume: int) -> dict[str, Any]:
        vol = max(0, min(100, int(volume)))
        self.transport.send_json({"Command": "Tomato/ListenVolume", "Volume": vol})
        return {"ok": True, "Volume": vol}

    def sync_tomatoes(self) -> dict[str, Any]:
        active = [it for it in self.state.get_list("tomatoes") if int(it.get("FinishFlag", 0)) == 0]
        self.transport.send_json({"Command": "Tomato/ListCount", "ListCount": len(active)})
        for item in active:
            payload = dict(item)
            payload["Command"] = "Tomato/SendOneByOne"
            payload["TomatoExplain"] = ""
            payload["FinishFlag"] = 0
            self.transport.send_json(payload)
        return {"ok": True, "count": len(active)}

    # ------------------------------------------------------------------
    # #19 Alarm
    # ------------------------------------------------------------------
    def list_alarms(self) -> list[dict[str, Any]]:
        return self.state.get_list("alarms")

    def upsert_alarm(self, item: dict[str, Any], sync: bool = True) -> dict[str, Any]:
        items = self.state.get_list("alarms")
        aid = int(item.get("AlarmId") or _next_id(items, "AlarmId"))
        record = _normalize_alarm(item, aid)
        replaced = False
        for i, existing in enumerate(items):
            if int(existing.get("AlarmId", -1)) == aid:
                items[i] = record
                replaced = True
                break
        if not replaced:
            items.append(record)
        self.state.set_list("alarms", items)
        if sync:
            payload = dict(record)
            payload["Command"] = "Alarm/Set"
            self.transport.send_json(payload)
        return record

    def delete_alarm(self, alarm_id: int) -> dict[str, Any]:
        aid = int(alarm_id)
        items = [it for it in self.state.get_list("alarms") if int(it.get("AlarmId", -1)) != aid]
        self.state.set_list("alarms", items)
        self.transport.send_json({"Command": "Alarm/Del", "AlarmId": aid})
        return {"ok": True, "AlarmId": aid}

    def listen_alarm(self, sound_type: int, start_flag: int, volume: int = 80) -> dict[str, Any]:
        payload = {
            "Command": "Alarm/Listen",
            "SoundType": int(sound_type),
            "StartFlag": 1 if start_flag else 0,
            "Volume": max(0, min(100, int(volume))),
        }
        self.transport.send_json(payload)
        return {"ok": True, **payload}

    def set_alarm_listen_volume(self, volume: int) -> dict[str, Any]:
        vol = max(0, min(100, int(volume)))
        self.transport.send_json({"Command": "Alarm/ListenVolume", "Volume": vol})
        return {"ok": True, "Volume": vol}

    def sync_alarms(self) -> dict[str, Any]:
        alarms = self.state.get_list("alarms")
        self.transport.send_json({"Command": "Alarm/ListCount", "ListCount": len(alarms)})
        for alarm in alarms:
            payload = dict(alarm)
            payload["Command"] = "Alarm/SendOneByOne"
            self.transport.send_json(payload)
        return {"ok": True, "count": len(alarms)}

    # ------------------------------------------------------------------
    # #20 TimePlan (Time Planner)
    # ------------------------------------------------------------------
    def list_time_plans(self) -> list[dict[str, Any]]:
        return self.state.get_list("time_plans")

    def upsert_time_plan(self, plan: dict[str, Any], sync: bool = True) -> dict[str, Any]:
        plans = self.state.get_list("time_plans")
        pid = int(plan.get("PlanID") or _next_id(plans, "PlanID"))
        record = _normalize_time_plan(plan, pid)
        if record["IsEnable"] == 1:
            for existing in plans:
                existing["IsEnable"] = 0
        replaced = False
        for i, existing in enumerate(plans):
            if int(existing.get("PlanID", -1)) == pid:
                plans[i] = record
                replaced = True
                break
        if not replaced:
            plans.append(record)
        self.state.set_list("time_plans", plans)
        if sync:
            self.sync_time_plans(pid if record["IsEnable"] == 1 else None)
        return record

    def close_time_plan(self, plan_id: int | None = None) -> dict[str, Any]:
        plans = self.state.get_list("time_plans")
        target_id = 0
        if plan_id is not None:
            target_id = int(plan_id)
        else:
            for p in plans:
                if int(p.get("IsEnable", 0)) == 1:
                    target_id = int(p.get("PlanID", 0))
                    break
        for p in plans:
            if target_id == 0 or int(p.get("PlanID", -1)) == target_id:
                p["IsEnable"] = 0
        self.state.set_list("time_plans", plans)
        self.transport.send_json({"Command": "TimePlan/Close", "PlanID": target_id})
        return {"ok": True, "PlanID": target_id}

    def delete_time_plan(self, plan_id: int, device_id: int | None = None) -> dict[str, Any]:
        pid = int(plan_id)
        plans = [p for p in self.state.get_list("time_plans") if int(p.get("PlanID", -1)) != pid]
        self.state.set_list("time_plans", plans)
        dev_list = [{"DeviceId": int(device_id)}] if device_id is not None else []
        self.transport.send_json(
            {"Command": "TimePlan/Del", "PlanID": pid, "DeviceList": dev_list}
        )
        return {"ok": True, "PlanID": pid}

    def sync_time_plans(self, plan_id: int | None = None) -> dict[str, Any]:
        plans = self.state.get_list("time_plans")
        chosen: dict[str, Any] | None = None
        if plan_id is not None:
            for p in plans:
                if int(p.get("PlanID", -1)) == int(plan_id):
                    chosen = p
                    break
        else:
            for p in plans:
                if int(p.get("IsEnable", 0)) == 1:
                    chosen = p
                    break
        if chosen is None:
            self.transport.send_json(
                {
                    "Command": "TimePlan/ListCount",
                    "PlanID": 0,
                    "ListCount": 0,
                    "TimePlanUpdateTime": 0,
                }
            )
            return {"ok": True, "PlanID": 0, "count": 0}
        plan_items = chosen.get("PlanItem") or []
        self.transport.send_json(
            {
                "Command": "TimePlan/ListCount",
                "PlanID": int(chosen.get("PlanID", 0)),
                "ListCount": len(plan_items),
                "TimePlanUpdateTime": int(chosen.get("TimePlanUpdateTime", 0)),
            }
        )
        for idx, item in enumerate(plan_items):
            norm = _normalize_plan_item(item, idx)
            norm["ListId"] = idx
            norm["Command"] = "TimePlan/SendOneByOne"
            self.transport.send_json(norm)
        return {"ok": True, "PlanID": int(chosen.get("PlanID", 0)), "count": len(plan_items)}

    # ------------------------------------------------------------------
    # #21 Memorial (Celebrations / Anniversaries)
    # ------------------------------------------------------------------
    def list_memorials(self) -> list[dict[str, Any]]:
        return self.state.get_list("memorials")

    def upsert_memorial(self, item: dict[str, Any], sync: bool = True) -> dict[str, Any]:
        items = self.state.get_list("memorials")
        mid = int(item.get("MemorialId") or _next_id(items, "MemorialId"))
        record = _normalize_memorial(item, mid)
        replaced = False
        for i, existing in enumerate(items):
            if int(existing.get("MemorialId", -1)) == mid:
                items[i] = record
                replaced = True
                break
        if not replaced:
            items.append(record)
        self.state.set_list("memorials", items)
        if sync:
            payload = dict(record)
            payload["Command"] = "Memorial/Set"
            self.transport.send_json(payload)
        return record

    def delete_memorial(self, memorial_id: int) -> dict[str, Any]:
        mid = int(memorial_id)
        items = [it for it in self.state.get_list("memorials") if int(it.get("MemorialId", -1)) != mid]
        self.state.set_list("memorials", items)
        self.transport.send_json({"Command": "Memorial/Del", "MemorialId": mid})
        return {"ok": True, "MemorialId": mid}

    def sync_memorials(self) -> dict[str, Any]:
        items = self.state.get_list("memorials")
        self.transport.send_json({"Command": "Memorial/ListCount", "ListCount": len(items)})
        for item in items:
            payload = dict(item)
            payload["Command"] = "Memorial/SendOneByOne"
            self.transport.send_json(payload)
        return {"ok": True, "count": len(items)}

    # ------------------------------------------------------------------
    # Auto-sync listener for device-initiated SPP_JSON requests
    # ------------------------------------------------------------------
    def attach_auto_sync(self) -> None:
        if self._listener_attached:
            return
        self.transport.add_listener(self._on_rx)
        self._listener_attached = True

    def detach_auto_sync(self) -> None:
        if not self._listener_attached:
            return
        self.transport.remove_listener(self._on_rx)
        self._listener_attached = False

    def _on_rx(self, rx: dict[str, Any]) -> None:
        payload = _extract_json_payload(rx)
        if not payload:
            return
        cmd = payload.get("Command")
        if cmd == "Tomato/GetList":
            self.sync_tomatoes()
        elif cmd == "Tomato/FocusAction":
            tid = int(payload.get("TomatoId", 0))
            start_time = int(payload.get("StartTime", 0))
            log = self.state.get_list("tomato_focus_log")
            log.append({"TomatoId": tid, "StartTime": start_time, "RecordedAt": int(time.time())})
            self.state.set_list("tomato_focus_log", log)
            self.transport.send_json(
                {"Command": "Tomato/FocusDone", "TomatoId": tid, "StartTime": start_time}
            )
        elif cmd == "Tomato/DevUpdate":
            self._apply_tomato_dev_update(payload)
        elif cmd == "Alarm/Get":
            self.sync_alarms()
        elif cmd == "Alarm/DevUpdate":
            self._apply_alarm_dev_update(payload)
        elif cmd == "TimePlan/GetPlan":
            self.sync_time_plans()
        elif cmd == "TimePlan/Close":
            pid = int(payload.get("PlanID", 0))
            plans = self.state.get_list("time_plans")
            for p in plans:
                if pid == 0 or int(p.get("PlanID", -1)) == pid:
                    p["IsEnable"] = 0
            self.state.set_list("time_plans", plans)
        elif cmd == "Memorial/Get":
            self.sync_memorials()

    def _apply_tomato_dev_update(self, payload: dict[str, Any]) -> None:
        tid = int(payload.get("TomatoId", -1))
        items = self.state.get_list("tomatoes")
        fields = (
            "WorkTime",
            "ShortRestTime",
            "LongRestTime",
            "TimeCyclerType",
            "SoundType",
            "SoundSystem",
        )
        for item in items:
            if int(item.get("TomatoId", -1)) == tid:
                for key in fields:
                    if key in payload:
                        item[key] = payload[key]
                self.state.set_list("tomatoes", items)
                break

    def _apply_alarm_dev_update(self, payload: dict[str, Any]) -> None:
        aid = int(payload.get("AlarmId", -1))
        items = self.state.get_list("alarms")
        fields = (
            "EnableFlag",
            "Volume",
            "AlarmTime",
            "LcdImageArray",
            "SoundSystem",
            "RepeatArray",
            "SoundType",
            "SoundFm",
        )
        for item in items:
            if int(item.get("AlarmId", -1)) == aid:
                for key in fields:
                    if key in payload:
                        item[key] = payload[key]
                self.state.set_list("alarms", items)
                break
