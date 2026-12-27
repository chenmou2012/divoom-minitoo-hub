"""Thread-safe RFCOMM transport wrapping macOS `bridge/divoom-bridge`."""

from __future__ import annotations

import collections
import os
import queue
import re
import subprocess
import threading
import time
from pathlib import Path
from typing import Any, Callable

from .protocol import (
    CMD_CHECK,
    CMD_EXT,
    CMD_SERVER_FILE,
    decode_frame,
    make_ext_frame,
    make_frame,
    make_json_frame,
    parse_frames,
    u16le,
    u32le,
)

Listener = Callable[[dict[str, Any]], None]
MatchFn = Callable[[dict[str, Any]], bool]

DEFAULT_ADDRESS = os.environ.get("MINITOO_ADDRESS", "auto")
_MAC_RE = re.compile(r"\b([0-9A-Fa-f]{2}(?:[:-][0-9A-Fa-f]{2}){5})\b")
DEFAULT_BRIDGE_PATH = Path(__file__).resolve().parent.parent / "bridge" / "divoom-bridge"
CHUNK_SIZE = 256
MAX_RETRANSMITS = 60


class MiniTooTransport:
    """Classic Bluetooth RFCOMM transport for Divoom MiniToo."""

    def __init__(
        self,
        address: str = DEFAULT_ADDRESS,
        channel: int = 1,
        bridge_path: Path | None = None,
        dry_run: bool = False,
    ) -> None:
        self.address = address
        self.channel = channel
        self.bridge_path = Path(bridge_path) if bridge_path is not None else DEFAULT_BRIDGE_PATH
        self.dry_run = dry_run

        self._lock = threading.RLock()
        self._tx_lock = threading.Lock()
        self._proc: subprocess.Popen[str] | None = None
        self._reader_thread: threading.Thread | None = None
        self._stderr_thread: threading.Thread | None = None
        self._dispatch_thread: threading.Thread | None = None

        self._connected = False
        self._ready_event = threading.Event()
        self._tx_ack_queue: queue.Queue[str] = queue.Queue()
        self._rx_buf = bytearray()

        self._listeners: list[Listener] = []
        self._waiter_cbs: list[Listener] = []
        self._dispatch_queue: queue.Queue[dict[str, Any] | None] = queue.Queue()
        self._logs: collections.deque[dict[str, Any]] = collections.deque(maxlen=500)
        self._last_error: str | None = None

    # --- Logging helpers ---

    def _record_log(self, direction: str, info: dict[str, Any]) -> None:
        entry = {"ts": time.time(), "dir": direction, **info}
        with self._lock:
            self._logs.append(entry)

    def get_logs(self, limit: int = 100) -> list[dict[str, Any]]:
        with self._lock:
            if limit <= 0:
                return []
            return list(self._logs)[-limit:]

    # --- Lifecycle ---

    def connect(self) -> bool:
        with self._lock:
            if self._connected:
                return True
            if self.dry_run:
                self._connected = True
                self._start_dispatcher()
                self._record_log("SYS", {"event": "DRY_RUN_CONNECTED", "address": self.address})
                return True

            if not self.bridge_path.exists():
                self._last_error = f"Bridge binary not found: {self.bridge_path}"
                self._record_log("ERR", {"event": "BRIDGE_MISSING", "error": self._last_error})
                return False

            self._ready_event.clear()
            self._rx_buf.clear()
            self._drain_queue(self._tx_ack_queue)
            self._last_error = None

            try:
                proc = subprocess.Popen(
                    [str(self.bridge_path), self.address, str(self.channel)],
                    stdin=subprocess.PIPE,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    text=True,
                    bufsize=1,
                )
            except OSError as exc:
                self._last_error = str(exc)
                self._record_log("ERR", {"event": "SPAWN_FAILED", "error": self._last_error})
                return False

            self._proc = proc
            self._start_dispatcher()
            self._reader_thread = threading.Thread(
                target=self._reader_loop, args=(proc,), name="minitoo-rx", daemon=True
            )
            self._stderr_thread = threading.Thread(
                target=self._stderr_loop, args=(proc,), name="minitoo-stderr", daemon=True
            )
            self._reader_thread.start()
            self._stderr_thread.start()

        ready = self._ready_event.wait(timeout=10.0)
        with self._lock:
            if ready and self._proc is proc and proc.poll() is None:
                self._connected = True
                return True
            self._connected = False
            self._cleanup_proc(proc)
            return False

    def disconnect(self) -> None:
        with self._lock:
            proc = self._proc
            self._proc = None
            was_connected = self._connected
            self._connected = False
            self._ready_event.clear()

        if proc is not None:
            try:
                if proc.stdin and proc.poll() is None:
                    proc.stdin.write("QUIT\n")
                    proc.stdin.flush()
            except OSError:
                pass
            self._cleanup_proc(proc)

        if was_connected:
            self._record_log("SYS", {"event": "DISCONNECTED"})

        self._dispatch_queue.put(None)

    def _cleanup_proc(self, proc: subprocess.Popen[str]) -> None:
        try:
            proc.wait(timeout=1.0)
        except subprocess.TimeoutExpired:
            proc.terminate()
            try:
                proc.wait(timeout=1.0)
            except subprocess.TimeoutExpired:
                proc.kill()
        if self._proc is proc:
            self._proc = None

    def is_connected(self) -> bool:
        with self._lock:
            if self.dry_run:
                return self._connected
            return self._connected and self._proc is not None and self._proc.poll() is None

    # --- Background I/O & listener dispatch ---

    def _start_dispatcher(self) -> None:
        if self._dispatch_thread is not None and self._dispatch_thread.is_alive():
            return
        self._dispatch_thread = threading.Thread(
            target=self._dispatch_loop, name="minitoo-dispatch", daemon=True
        )
        self._dispatch_thread.start()

    def _dispatch_loop(self) -> None:
        while True:
            item = self._dispatch_queue.get()
            if item is None:
                if not self.is_connected():
                    break
                continue
            with self._lock:
                listeners = list(self._listeners)
            for cb in listeners:
                try:
                    cb(item)
                except Exception as exc:
                    self._record_log("ERR", {"event": "LISTENER_ERROR", "error": repr(exc)})

    def _stderr_loop(self, proc: subprocess.Popen[str]) -> None:
        if proc.stderr is None:
            return
        for raw_line in proc.stderr:
            line = raw_line.strip()
            if line:
                self._last_error = line
                self._record_log("ERR", {"event": "BRIDGE_STDERR", "message": line})

    def _reader_loop(self, proc: subprocess.Popen[str]) -> None:
        if proc.stdout is None:
            return
        for raw_line in proc.stdout:
            line = raw_line.strip()
            if not line:
                continue
            if line.startswith("READY"):
                m = _MAC_RE.search(line)
                if m:
                    with self._lock:
                        self.address = m.group(1).replace("-", ":").upper()
                self._record_log("SYS", {"event": "READY", "message": line, "address": self.address})
                self._ready_event.set()
            elif line.startswith("TXOK") or line.startswith("TXERR"):
                self._tx_ack_queue.put(line)
            elif line.startswith("RX "):
                hex_part = line[3:].strip()
                try:
                    chunk = bytes.fromhex(hex_part)
                except ValueError:
                    self._record_log("ERR", {"event": "BAD_RX_HEX", "hex": hex_part})
                    continue
                self._rx_buf.extend(chunk)
                for raw_frame in parse_frames(self._rx_buf):
                    decoded = decode_frame(raw_frame)
                    self._record_log(
                        "RX",
                        {
                            "cmd": decoded["cmd"],
                            "orig_cmd": decoded["orig_cmd"],
                            "ack_marker": decoded["ack_marker"],
                            "len": len(raw_frame),
                            "hex": decoded["hex"],
                            "json": decoded["json"],
                        },
                    )
                    with self._lock:
                        waiters = list(self._waiter_cbs)
                    for wcb in waiters:
                        try:
                            wcb(decoded)
                        except Exception:
                            pass
                    self._dispatch_queue.put(decoded)
            elif line.startswith("EVENT "):
                self._record_log("SYS", {"event": line})
                if line == "EVENT CLOSED":
                    with self._lock:
                        if self._proc is proc:
                            self._connected = False
                    self._tx_ack_queue.put("TXERR closed")
                    self._dispatch_queue.put(None)
                    break

        with self._lock:
            if self._proc is proc:
                self._connected = False
        self._ready_event.set()
        self._tx_ack_queue.put("TXERR eof")

    # --- Listener registration ---

    def add_listener(self, cb: Listener) -> None:
        with self._lock:
            if cb not in self._listeners:
                self._listeners.append(cb)

    def remove_listener(self, cb: Listener) -> None:
        with self._lock:
            try:
                self._listeners.remove(cb)
            except ValueError:
                pass

    def _add_waiter(self, cb: Listener) -> None:
        with self._lock:
            self._waiter_cbs.append(cb)

    def _remove_waiter(self, cb: Listener) -> None:
        with self._lock:
            try:
                self._waiter_cbs.remove(cb)
            except ValueError:
                pass

    # --- Low-level TX helpers ---

    @staticmethod
    def _drain_queue(q: queue.Queue[Any]) -> None:
        while True:
            try:
                q.get_nowait()
            except queue.Empty:
                break

    def send_frame(self, frame: bytes) -> None:
        decoded = None
        if len(frame) >= 7:
            try:
                decoded = decode_frame(frame)
            except ValueError:
                decoded = None
        self._record_log(
            "TX",
            {
                "cmd": decoded["cmd"] if decoded else None,
                "len": len(frame),
                "hex": frame.hex(),
                "json": decoded["json"] if decoded else None,
            },
        )

        if self.dry_run:
            return

        with self._tx_lock:
            with self._lock:
                proc = self._proc
                if not self._connected or proc is None or proc.stdin is None or proc.poll() is not None:
                    raise RuntimeError("MiniTooTransport is not connected")
            self._drain_queue(self._tx_ack_queue)
            try:
                proc.stdin.write(f"TX {frame.hex()}\n")
                proc.stdin.flush()
            except OSError as exc:
                raise RuntimeError(f"Failed writing to bridge: {exc}") from exc

            try:
                ack = self._tx_ack_queue.get(timeout=2.5)
            except queue.Empty as exc:
                raise TimeoutError("Timed out waiting for bridge TXOK") from exc

            if not ack.startswith("TXOK"):
                raise RuntimeError(f"Bridge TX failed: {ack}")

    def send_cmd(self, cmd: int, body: bytes = b"") -> None:
        self.send_frame(make_frame(cmd, body))

    def send_json(self, payload: dict[str, Any]) -> None:
        self.send_frame(make_json_frame(payload))

    def send_ext(self, ext_cmd: int, args: bytes = b"") -> None:
        self.send_frame(make_ext_frame(ext_cmd, args))

    # --- Request / Collect ---

    def request(
        self, frame: bytes, match_fn: MatchFn, timeout: float = 3.0
    ) -> dict[str, Any] | None:
        if self.dry_run:
            self.send_frame(frame)
            return None

        q: queue.Queue[dict[str, Any]] = queue.Queue()

        def waiter(msg: dict[str, Any]) -> None:
            if match_fn(msg):
                q.put_nowait(msg)

        self._add_waiter(waiter)
        try:
            self.send_frame(frame)
            try:
                return q.get(timeout=timeout)
            except queue.Empty:
                return None
        finally:
            self._remove_waiter(waiter)

    def collect(
        self,
        frame: bytes,
        match_fn: MatchFn,
        stop_fn: MatchFn,
        timeout: float = 6.0,
    ) -> list[dict[str, Any]]:
        if self.dry_run:
            self.send_frame(frame)
            return []

        q: queue.Queue[dict[str, Any]] = queue.Queue()
        results: list[dict[str, Any]] = []

        def waiter(msg: dict[str, Any]) -> None:
            if match_fn(msg) or stop_fn(msg):
                q.put_nowait(msg)

        self._add_waiter(waiter)
        try:
            self.send_frame(frame)
            deadline = time.monotonic() + timeout
            while True:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    break
                try:
                    msg = q.get(timeout=remaining)
                except queue.Empty:
                    break
                if match_fn(msg):
                    results.append(msg)
                if stop_fn(msg):
                    break
            return results
        finally:
            self._remove_waiter(waiter)

    # --- Chunked transfers (0x8B / 0x8F) & Server file pull (0xBD -> 0xBE) ---

    @staticmethod
    def _split_chunks(payload: bytes) -> list[bytes]:
        if not payload:
            return [b""]
        return [payload[i : i + CHUNK_SIZE] for i in range(0, len(payload), CHUNK_SIZE)]

    def _stream_chunks_with_queue(
        self,
        cmd: int,
        payload: bytes,
        q: queue.Queue[dict[str, Any]],
        delay: float,
        timeout: float,
    ) -> dict[str, Any]:
        total_len = len(payload)
        chunks = self._split_chunks(payload)
        chunk_frames = [
            make_frame(cmd, bytes([0x01]) + u32le(total_len) + u16le(seq) + chunk)
            for seq, chunk in enumerate(chunks)
        ]

        retransmits = 0
        final_ack: dict[str, Any] | None = None

        def service_pending() -> bool:
            """Drain non-blocking ACKs/retransmits. Returns True if device signalled done."""
            nonlocal retransmits, final_ack
            while True:
                try:
                    msg = q.get_nowait()
                except queue.Empty:
                    return False
                data = msg["data"]
                if not data:
                    continue
                code = data[0]
                if code == 0x01 and len(data) >= 3 and retransmits < MAX_RETRANSMITS:
                    seq = data[1] | (data[2] << 8)
                    if 0 <= seq < len(chunk_frames):
                        self.send_frame(chunk_frames[seq])
                        retransmits += 1
                elif code == 0x02:
                    final_ack = msg
                    return True

        for cf in chunk_frames:
            if service_pending():
                break
            self.send_frame(cf)
            if delay > 0:
                time.sleep(delay)

        # Grace window after last chunk to satisfy trailing retransmits or catch completion ACK.
        idle_limit = min(max(timeout, 0.5), 0.8)
        hard_deadline = time.monotonic() + min(timeout, 4.0)
        last_activity = time.monotonic()
        while final_ack is None:
            now = time.monotonic()
            if now >= hard_deadline or (now - last_activity) >= idle_limit:
                break
            wait = min(0.15, hard_deadline - now, idle_limit - (now - last_activity))
            try:
                msg = q.get(timeout=max(0.01, wait))
            except queue.Empty:
                continue
            data = msg["data"]
            if not data:
                continue
            last_activity = time.monotonic()
            code = data[0]
            if code == 0x01 and len(data) >= 3 and retransmits < MAX_RETRANSMITS:
                seq = data[1] | (data[2] << 8)
                if 0 <= seq < len(chunk_frames):
                    self.send_frame(chunk_frames[seq])
                    retransmits += 1
            elif code == 0x02:
                final_ack = msg
                break

        return {
            "ok": True,
            "cmd": cmd,
            "total_len": total_len,
            "chunks": len(chunks),
            "retransmits": retransmits,
            "final_ack": final_ack["hex"] if final_ack else None,
        }

    def stream_chunked(
        self,
        cmd: int,
        payload: bytes,
        delay: float = 0.012,
        timeout: float = 8.0,
    ) -> dict[str, Any]:
        """Stream a payload via CMD_NEW_GIF (0x8B) or CMD_LOCAL_PICTURE (0x8F)."""
        total_len = len(payload)
        chunks = self._split_chunks(payload)
        start_frame = make_frame(cmd, bytes([0x00]) + u32le(total_len))

        if self.dry_run:
            self.send_frame(start_frame)
            for seq, chunk in enumerate(chunks):
                self.send_frame(make_frame(cmd, bytes([0x01]) + u32le(total_len) + u16le(seq) + chunk))
            return {
                "ok": True,
                "dry_run": True,
                "cmd": cmd,
                "total_len": total_len,
                "chunks": len(chunks),
                "retransmits": 0,
                "final_ack": None,
            }

        q: queue.Queue[dict[str, Any]] = queue.Queue()

        def waiter(msg: dict[str, Any]) -> None:
            if msg["cmd"] == CMD_CHECK and msg["orig_cmd"] == cmd:
                q.put_nowait(msg)

        self._add_waiter(waiter)
        try:
            self.send_frame(start_frame)
            deadline = time.monotonic() + timeout
            started = False
            while time.monotonic() < deadline:
                remaining = deadline - time.monotonic()
                try:
                    msg = q.get(timeout=remaining)
                except queue.Empty:
                    break
                if msg["data"] and msg["data"][0] == 0x00:
                    started = True
                    break
            if not started:
                return {
                    "ok": False,
                    "error": "start_timeout",
                    "cmd": cmd,
                    "total_len": total_len,
                    "chunks": len(chunks),
                    "retransmits": 0,
                    "final_ack": None,
                }
            return self._stream_chunks_with_queue(cmd, payload, q, delay, timeout)
        finally:
            self._remove_waiter(waiter)

    def stream_server_file(
        self,
        file_id: str,
        payload: bytes,
        trigger_frame: bytes,
        expected_exts: tuple[int, ...] = (0x30, 0x28, 0x29, 0x3A),
        delay: float = 0.015,
        timeout: float = 10.0,
    ) -> dict[str, Any]:
        """Serve a local file in response to a device 0xBD pull request via 0xBE."""
        id_bytes = file_id.encode("utf-8")
        if len(id_bytes) > 255:
            raise ValueError("file_id UTF-8 length must be <= 255 bytes")
        total_len = len(payload)
        chunks = self._split_chunks(payload)
        start_body = bytes([0x00]) + u32le(total_len) + bytes([len(id_bytes)]) + id_bytes
        start_frame = make_frame(CMD_SERVER_FILE, start_body)

        if self.dry_run:
            self.send_frame(trigger_frame)
            self.send_frame(start_frame)
            for seq, chunk in enumerate(chunks):
                self.send_frame(
                    make_frame(CMD_SERVER_FILE, bytes([0x01]) + u32le(total_len) + u16le(seq) + chunk)
                )
            return {
                "ok": True,
                "dry_run": True,
                "cmd": CMD_SERVER_FILE,
                "file_id": file_id,
                "requested_ext": None,
                "total_len": total_len,
                "chunks": len(chunks),
                "retransmits": 0,
                "final_ack": None,
            }

        req_q: queue.Queue[dict[str, Any]] = queue.Queue()
        ack_q: queue.Queue[dict[str, Any]] = queue.Queue()

        def waiter(msg: dict[str, Any]) -> None:
            if msg["cmd"] != CMD_CHECK:
                return
            if msg["orig_cmd"] == CMD_EXT and msg["data"] and msg["data"][0] in expected_exts:
                req_q.put_nowait(msg)
            elif msg["orig_cmd"] == CMD_SERVER_FILE:
                ack_q.put_nowait(msg)

        self._add_waiter(waiter)
        try:
            self.send_frame(trigger_frame)
            deadline = time.monotonic() + timeout
            requested_ext: int | None = None
            while time.monotonic() < deadline:
                remaining = deadline - time.monotonic()
                try:
                    msg = req_q.get(timeout=remaining)
                except queue.Empty:
                    break
                data = msg["data"]
                ext_code = data[0]
                if len(data) >= 2:
                    req_len = data[1]
                    req_id = data[2 : 2 + req_len]
                    if req_id == id_bytes or id_bytes in data:
                        requested_ext = ext_code
                        break
                elif id_bytes in data:
                    requested_ext = ext_code
                    break

            if requested_ext is None:
                return {
                    "ok": False,
                    "error": "file_request_timeout",
                    "cmd": CMD_SERVER_FILE,
                    "file_id": file_id,
                    "requested_ext": None,
                    "total_len": total_len,
                    "chunks": len(chunks),
                    "retransmits": 0,
                    "final_ack": None,
                }

            self.send_frame(start_frame)
            started = False
            while time.monotonic() < deadline:
                remaining = deadline - time.monotonic()
                try:
                    msg = ack_q.get(timeout=remaining)
                except queue.Empty:
                    break
                if msg["data"] and msg["data"][0] == 0x00:
                    started = True
                    break

            if not started:
                return {
                    "ok": False,
                    "error": "be_start_timeout",
                    "cmd": CMD_SERVER_FILE,
                    "file_id": file_id,
                    "requested_ext": requested_ext,
                    "total_len": total_len,
                    "chunks": len(chunks),
                    "retransmits": 0,
                    "final_ack": None,
                }

            res = self._stream_chunks_with_queue(CMD_SERVER_FILE, payload, ack_q, delay, timeout)
            res["file_id"] = file_id
            res["requested_ext"] = requested_ext
            return res
        finally:
            self._remove_waiter(waiter)
