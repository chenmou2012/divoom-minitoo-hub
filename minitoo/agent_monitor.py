"""Automatic local status detector for AI coding agents on macOS.

Monitors AGY (Antigravity), Claude Code, Codex, OpenCode, and DSH purely via
local process inspection and read-only session file/SQLite metadata—no manual
hooks, no network calls, and no credentials read.
"""

from __future__ import annotations

import json
import sqlite3
import subprocess
import threading
import time
from pathlib import Path
from typing import Any

ACTIVE_STATES = frozenset({"thinking", "coding", "running", "working"})

STATE_DISPLAY: dict[str, str] = {
    "coding": "Coding",
    "running": "Running",
    "thinking": "Thinking",
    "working": "Working",
    "waiting": "Waiting",
    "failing": "Failing",
    "offline": "Offline",
}

# Tool-name heuristics for distinguishing coding vs command execution
_CODING_TOOL_HINTS = ("edit", "write", "patch", "replace", "create", "apply_edit", "notebook")
_RUNNING_TOOL_HINTS = ("bash", "shell", "command", "terminal", "exec", "test", "check", "run_")


def _classify_tool_name(name: str) -> str:
    low = (name or "").lower()
    if any(k in low for k in _CODING_TOOL_HINTS):
        return "coding"
    if any(k in low for k in _RUNNING_TOOL_HINTS):
        return "running"
    return "working"


def _tail_jsonl_last(path: Path, max_bytes: int = 16384) -> dict[str, Any] | None:
    try:
        with open(path, "rb") as f:
            f.seek(0, 2)
            size = f.tell()
            f.seek(max(0, size - max_bytes))
            raw = f.read()
        for line in reversed(raw.splitlines()):
            line = line.strip()
            if not line:
                continue
            try:
                obj = json.loads(line.decode("utf-8", errors="replace"))
                if isinstance(obj, dict):
                    return obj
            except Exception:
                continue
    except OSError:
        pass
    return None


def _newest_file(paths: list[Path]) -> tuple[Path | None, float]:
    best: Path | None = None
    best_mtime = 0.0
    for p in paths:
        try:
            mt = p.stat().st_mtime
            if mt > best_mtime:
                best_mtime = mt
                best = p
        except OSError:
            continue
    return best, best_mtime


def _scan_processes() -> list[tuple[int, float, str, str]]:
    """Return list of (pid, cpu_pct, comm, args_lower) from one fast `ps` call."""
    try:
        proc = subprocess.run(
            ["ps", "-axo", "pid=,pcpu=,args="],
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
            timeout=1.5,
            check=False,
        )
    except Exception:
        return []
    out: list[tuple[int, float, str, str]] = []
    for line in proc.stdout.splitlines():
        parts = line.strip().split(None, 2)
        if len(parts) < 3:
            continue
        try:
            pid = int(parts[0])
            cpu = float(parts[1])
        except ValueError:
            continue
        args_raw = parts[2]
        first_tok = args_raw.split()[0] if args_raw else ""
        comm = Path(first_tok).name.lower() if first_tok else ""
        out.append((pid, cpu, comm, args_raw.lower()))
    return out


class AgentFleetMonitor:
    """Zero-config local monitor for AGY, Claude Code, Codex, OpenCode, and DSH."""

    def __init__(self, home: Path | None = None) -> None:
        self.home = Path(home) if home is not None else Path.home()
        self._lock = threading.Lock()
        self._prev_states: dict[str, str] = {}
        self._last_snapshot: dict[str, Any] = {}

    # ------------------------------------------------------------------
    # Per-agent probes
    # ------------------------------------------------------------------
    def _probe_agy(self, procs: list[tuple[int, float, str, str]], now: float) -> dict[str, Any]:
        matched = [
            p for p in procs
            if ("antigravity" in p[3] or "agy-fast" in p[3]) and "minitoo" not in p[3]
        ]
        running = len(matched) > 0
        cpu = round(sum(p[1] for p in matched), 1)

        brain_dir = self.home / ".gemini" / "antigravity" / "brain"
        newest: Path | None = None
        newest_mtime = 0.0
        if brain_dir.is_dir():
            # Sort top-level brain dirs by mtime and inspect the 12 freshest
            try:
                subdirs = sorted(
                    (d for d in brain_dir.iterdir() if d.is_dir()),
                    key=lambda d: d.stat().st_mtime,
                    reverse=True,
                )[:12]
            except OSError:
                subdirs = []
            candidates = [d / ".system_generated" / "logs" / "transcript.jsonl" for d in subdirs]
            newest, newest_mtime = _newest_file(candidates)

        age_s = int(max(0, now - newest_mtime)) if newest_mtime > 0 else None
        state = "offline" if not running else "waiting"
        detail = ""

        if newest is not None and age_s is not None and running:
            if age_s <= 25:
                entry = _tail_jsonl_last(newest) or {}
                tools = entry.get("tool_calls") or []
                status = str(entry.get("status") or "").upper()
                etype = str(entry.get("type") or "").lower()
                if tools and isinstance(tools, list):
                    last_tool = tools[-1]
                    tname = (
                        last_tool.get("name") or last_tool.get("tool") or ""
                        if isinstance(last_tool, dict)
                        else str(last_tool)
                    )
                    state = _classify_tool_name(tname)
                    detail = tname.split("_")[-1].upper()[:12] if tname else "TOOL"
                elif "ERROR" in status or "FAIL" in status:
                    state = "failing"
                    detail = "ERROR"
                elif status == "RUNNING" or entry.get("thinking"):
                    state = "thinking"
                    detail = "THINKING"
                elif "user" in etype:
                    state = "thinking"
                    detail = "PROMPT"
                else:
                    state = "waiting"
                    detail = "INPUT"
            else:
                state = "waiting"
                detail = f"{age_s}s" if age_s < 60 else f"{age_s // 60}m"

        return {
            "id": "agy",
            "label": "Antigravity",
            "short": "Antigravity",
            "state": state,
            "state_label": STATE_DISPLAY.get(state, "Waiting"),
            "running": running,
            "cpu": cpu,
            "age_s": age_s,
            "detail": detail,
            "active": state in ACTIVE_STATES,
        }

    def _probe_claude(self, procs: list[tuple[int, float, str, str]], now: float) -> dict[str, Any]:
        matched = [
            p for p in procs
            if (
                p[2] == "claude"
                or "/.local/bin/claude" in p[3]
                or " claude " in f" {p[3]} "
                or "claude-code" in p[3]
            )
            and "minitoo" not in p[3]
        ]
        running = len(matched) > 0
        cpu = round(sum(p[1] for p in matched), 1)

        proj_dir = self.home / ".claude" / "projects"
        newest: Path | None = None
        newest_mtime = 0.0
        if proj_dir.is_dir():
            try:
                pdirs = sorted(
                    (d for d in proj_dir.iterdir() if d.is_dir()),
                    key=lambda d: d.stat().st_mtime,
                    reverse=True,
                )[:10]
                files: list[Path] = []
                for d in pdirs:
                    files.extend(d.glob("*.jsonl"))
                newest, newest_mtime = _newest_file(files)
            except OSError:
                pass

        age_s = int(max(0, now - newest_mtime)) if newest_mtime > 0 else None
        state = "offline" if not running else "waiting"
        detail = ""

        if running and newest is not None and age_s is not None:
            if age_s <= 25:
                entry = _tail_jsonl_last(newest) or {}
                etype = str(entry.get("type") or "").lower()
                msg = entry.get("message") if isinstance(entry.get("message"), dict) else {}
                content = msg.get("content") if isinstance(msg, dict) else None
                tool_name = ""
                if isinstance(content, list):
                    for block in reversed(content):
                        if isinstance(block, dict) and block.get("type") == "tool_use":
                            tool_name = str(block.get("name") or "")
                            break
                if tool_name:
                    state = _classify_tool_name(tool_name)
                    detail = tool_name.upper()[:12]
                elif etype == "user":
                    state = "thinking"
                    detail = "THINKING"
                elif etype == "assistant":
                    state = "waiting"
                    detail = "INPUT"
                elif "error" in etype:
                    state = "failing"
                    detail = "ERROR"
                else:
                    state = "working"
                    detail = "ACTIVE"
            else:
                state = "waiting"
                detail = f"{age_s}s" if age_s < 60 else ""
        elif running and cpu >= 5.0:
            state = "working"
            detail = f"CPU {int(cpu)}%"

        return {
            "id": "claude",
            "label": "Claude Code",
            "short": "Claude Code",
            "state": state,
            "state_label": STATE_DISPLAY.get(state, "Waiting"),
            "running": running,
            "cpu": cpu,
            "age_s": age_s,
            "detail": detail,
            "active": state in ACTIVE_STATES,
        }

    def _probe_codex(self, procs: list[tuple[int, float, str, str]], now: float) -> dict[str, Any]:
        matched = [
            p for p in procs
            if (
                p[2] == "codex"
                or "/bin/codex" in p[3]
                or "codex-cli" in p[3]
                or "codex framework" in p[3]
                or "codex (aperitif)" in p[3]
            )
            and "crashpad" not in p[3]
            and "minitoo" not in p[3]
        ]
        running = len(matched) > 0
        cpu = round(sum(p[1] for p in matched), 1)

        codex_dir = self.home / ".codex"
        newest: Path | None = None
        newest_mtime = 0.0
        sess_dir = codex_dir / "sessions"
        if sess_dir.is_dir():
            try:
                newest, newest_mtime = _newest_file(list(sess_dir.glob("*/*/*/*.jsonl"))[-30:])
            except OSError:
                pass
        wal_path = codex_dir / "logs_2.sqlite-wal"
        wal_mtime = 0.0
        if wal_path.exists():
            try:
                wal_mtime = wal_path.stat().st_mtime
            except OSError:
                pass

        best_mtime = max(newest_mtime, wal_mtime)
        age_s = int(max(0, now - best_mtime)) if best_mtime > 0 else None
        state = "offline" if not running else "waiting"
        detail = ""

        if running and newest is not None and newest_mtime > 0 and (now - newest_mtime) <= 25:
            entry = _tail_jsonl_last(newest) or {}
            etype = str(entry.get("type") or "").lower()
            payload = entry.get("payload") if isinstance(entry.get("payload"), dict) else {}
            ptype = str(payload.get("type") or "").lower()
            if "call" in ptype or "tool" in ptype:
                tname = str(payload.get("name") or ptype)
                state = _classify_tool_name(tname)
                detail = tname.upper()[:12]
            elif "reason" in ptype or "think" in ptype or "user" in ptype:
                state = "thinking"
                detail = "THINKING"
            elif "complete" in ptype or "agent_message" in ptype:
                state = "waiting"
                detail = "INPUT"
            elif "error" in etype or "error" in ptype:
                state = "failing"
                detail = "ERROR"
            else:
                state = "working"
                detail = "ACTIVE"
        elif running and wal_mtime > 0 and (now - wal_mtime) <= 10 and cpu >= 3.0:
            state = "working"
            detail = "ACTIVE"
        elif running:
            state = "waiting"
            detail = f"{age_s}s" if (age_s is not None and age_s < 300) else ""

        return {
            "id": "codex",
            "label": "Codex",
            "short": "Codex",
            "state": state,
            "state_label": STATE_DISPLAY.get(state, "Waiting"),
            "running": running,
            "cpu": cpu,
            "age_s": age_s,
            "detail": detail,
            "active": state in ACTIVE_STATES,
        }

    def _probe_opencode(self, procs: list[tuple[int, float, str, str]], now: float) -> dict[str, Any]:
        matched = [
            p for p in procs
            if ("opencode" in p[3] or "opencode-cli" in p[3]) and "minitoo" not in p[3]
        ]
        running = len(matched) > 0
        cpu = round(sum(p[1] for p in matched), 1)

        oc_dir = self.home / ".local" / "share" / "opencode"
        db_path = oc_dir / "opencode.db"
        wal_path = oc_dir / "opencode.db-wal"
        best_mtime = 0.0
        for p in (wal_path, db_path):
            if p.exists():
                try:
                    best_mtime = max(best_mtime, p.stat().st_mtime)
                except OSError:
                    pass

        age_s = int(max(0, now - best_mtime)) if best_mtime > 0 else None
        state = "offline" if not running else "waiting"
        detail = ""

        if running and age_s is not None and age_s <= 20:
            part_hint = self._peek_opencode_db(db_path)
            if part_hint:
                state, detail = part_hint
            else:
                state = "working" if cpu >= 1.5 or age_s <= 8 else "waiting"
                detail = "ACTIVE" if state == "working" else f"{age_s}s"
        elif running:
            state = "waiting"
            detail = f"{age_s}s" if (age_s is not None and age_s < 300) else ""

        return {
            "id": "opencode",
            "label": "OpenCode",
            "short": "OpenCode",
            "state": state,
            "state_label": STATE_DISPLAY.get(state, "Waiting"),
            "running": running,
            "cpu": cpu,
            "age_s": age_s,
            "detail": detail,
            "active": state in ACTIVE_STATES,
        }

    def _peek_opencode_db(self, db_path: Path) -> tuple[str, str] | None:
        if not db_path.exists():
            return None
        try:
            con = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True, timeout=0.3)
            try:
                cur = con.execute(
                    "SELECT name FROM sqlite_master WHERE type='table' AND name IN ('session_part','part')"
                )
                row = cur.fetchone()
                if not row:
                    return None
                tbl = row[0]
                cols = [r[1] for r in con.execute(f"PRAGMA table_info({tbl})").fetchall()]
                order_col = "updated_at" if "updated_at" in cols else ("created_at" if "created_at" in cols else "rowid")
                data_col = "data" if "data" in cols else ("type" if "type" in cols else None)
                if not data_col:
                    return None
                rec = con.execute(f"SELECT {data_col} FROM {tbl} ORDER BY {order_col} DESC LIMIT 1").fetchone()
                if not rec or not rec[0]:
                    return None
                raw = str(rec[0])
                if raw.startswith("{"):
                    obj = json.loads(raw)
                    ptype = str(obj.get("type") or "").lower()
                    tool = str(obj.get("tool") or obj.get("name") or "")
                    if "tool" in ptype or tool:
                        return _classify_tool_name(tool or ptype), (tool or "TOOL").upper()[:12]
                    if "reason" in ptype or "think" in ptype:
                        return "thinking", "THINKING"
                    if "text" in ptype:
                        return "working", "WRITING"
            finally:
                con.close()
        except Exception:
            return None
        return None

    def _probe_dsh(self, procs: list[tuple[int, float, str, str]], now: float) -> dict[str, Any]:
        matched = [
            p for p in procs
            if (p[2] == "dsh" or "/bin/dsh" in p[3] or "deepseek-harness" in p[3])
            and "minitoo" not in p[3]
        ]
        running = len(matched) > 0
        cpu = round(sum(p[1] for p in matched), 1)

        dsh_dir = self.home / ".dsh"
        newest: Path | None = None
        newest_mtime = 0.0
        sess_dir = dsh_dir / "sessions"
        if sess_dir.is_dir():
            try:
                sdirs = sorted(
                    (d for d in sess_dir.iterdir() if d.is_dir()),
                    key=lambda d: d.stat().st_mtime,
                    reverse=True,
                )[:8]
                files: list[Path] = []
                for d in sdirs:
                    files.extend(f for f in d.iterdir() if f.is_file())
                newest, newest_mtime = _newest_file(files)
            except OSError:
                pass

        age_s = int(max(0, now - newest_mtime)) if newest_mtime > 0 else None
        state = "offline" if not running else "waiting"
        detail = ""

        if running and newest is not None and age_s is not None and age_s <= 25:
            if newest.suffix in (".jsonl", ".json"):
                entry = _tail_jsonl_last(newest) or {}
                role = str(entry.get("role") or entry.get("type") or "").lower()
                if entry.get("tool_calls") or "tool" in role:
                    state = "coding"
                    detail = "TOOL"
                elif "user" in role:
                    state = "thinking"
                    detail = "THINKING"
                elif "assistant" in role:
                    state = "waiting"
                    detail = "INPUT"
                else:
                    state = "working"
                    detail = "ACTIVE"
            else:
                state = "working"
                detail = "ACTIVE"
        elif running and cpu >= 4.0:
            state = "working"
            detail = f"CPU {int(cpu)}%"
        elif running:
            state = "waiting"
            detail = f"{age_s}s" if (age_s is not None and age_s < 300) else ""

        return {
            "id": "dsh",
            "label": "DSH",
            "short": "DSH",
            "state": state,
            "state_label": STATE_DISPLAY.get(state, "Waiting"),
            "running": running,
            "cpu": cpu,
            "age_s": age_s,
            "detail": detail,
            "active": state in ACTIVE_STATES,
        }

    # ------------------------------------------------------------------
    # Public snapshot API
    # ------------------------------------------------------------------
    def collect(self) -> dict[str, Any]:
        now = time.time()
        procs = _scan_processes()
        agents = [
            self._probe_agy(procs, now),
            self._probe_claude(procs, now),
            self._probe_codex(procs, now),
            self._probe_opencode(procs, now),
            self._probe_dsh(procs, now),
        ]

        transitions: list[dict[str, str]] = []
        with self._lock:
            for a in agents:
                aid = a["id"]
                cur = a["state"]
                prev = self._prev_states.get(aid)
                if prev is not None and prev != cur:
                    if prev in ACTIVE_STATES and cur == "waiting":
                        transitions.append(
                            {
                                "agent": aid,
                                "label": a["label"],
                                "from": prev,
                                "to": cur,
                                "kind": "done",
                                "message": f"{a['label']} Waiting!",
                            }
                        )
                    elif cur == "failing":
                        transitions.append(
                            {
                                "agent": aid,
                                "label": a["label"],
                                "from": prev,
                                "to": cur,
                                "kind": "error",
                                "message": f"{a['label']} Failing!",
                            }
                        )
                self._prev_states[aid] = cur

        active_agents = [a for a in agents if a["active"]]
        running_agents = [a for a in agents if a["running"]]
        primary = None
        if active_agents:
            primary = sorted(active_agents, key=lambda x: (x["age_s"] if x["age_s"] is not None else 9999))[0]
        elif any(a["state"] == "failing" for a in agents):
            primary = next(a for a in agents if a["state"] == "failing")
        elif running_agents:
            primary = running_agents[0]

        snap = {
            "agents": agents,
            "active_count": len(active_agents),
            "running_count": len(running_agents),
            "primary": primary,
            "transitions": transitions,
            "ts": now,
        }
        with self._lock:
            self._last_snapshot = snap
        return snap

    def last_snapshot(self) -> dict[str, Any]:
        with self._lock:
            return dict(self._last_snapshot) if self._last_snapshot else self.collect()
