"""ABP v1 transport (docs/PROTOCOL.md): one JSON object per line over a pair of byte streams.

Used on both sides: the bot talks to its host over stdin/stdout, the dev host talks to the bot process over pipes.
"""
from __future__ import annotations

import itertools
import json
import threading
from typing import IO, Any, Callable

from .errors import CallError, DeviceLost

PROTOCOL_VERSION = 1
MAX_LINE = 1 << 20          # 1 MiB
MAX_PENDING_CALLS = 16
DEFAULT_CALL_TIMEOUT = 15.0


def encode(message: dict[str, Any]) -> bytes:
    data = json.dumps(message, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    if len(data) >= MAX_LINE:
        raise ValueError(f"message is larger than {MAX_LINE} bytes ({message.get('type')})")
    return data + b"\n"


class Connection:
    """Line-JSON connection. `on_message` gets every message except call results (runs on the reader thread)."""

    def __init__(self, reader: IO[bytes], writer: IO[bytes], *, name: str = "abp") -> None:
        self._reader = reader
        self._writer = writer
        self._name = name
        self._write_lock = threading.Lock()
        self._pending: dict[int, list[Any]] = {}
        self._pending_lock = threading.Lock()
        self._slots = threading.BoundedSemaphore(MAX_PENDING_CALLS)
        self._ids = itertools.count(1)
        self._thread: threading.Thread | None = None
        self.closed = threading.Event()
        self.on_message: Callable[[dict[str, Any]], None] = lambda m: None
        self.on_close: Callable[[], None] = lambda: None
        self.on_bad_line: Callable[[bytes], None] = lambda line: None

    def start(self) -> None:
        self._thread = threading.Thread(target=self._read_loop, name=f"{self._name}-reader", daemon=True)
        self._thread.start()

    def send(self, message: dict[str, Any]) -> bool:
        data = encode(message)
        with self._write_lock:
            if self.closed.is_set():
                return False
            try:
                self._writer.write(data)
                self._writer.flush()
                return True
            except (OSError, ValueError):
                self._close()
                return False

    def call(self, method: str, params: dict[str, Any] | None = None, timeout: float = DEFAULT_CALL_TIMEOUT) -> Any:
        """Send a `call` and wait for its `result`. Raises CallError (or DeviceLost) on failure."""
        if not self._slots.acquire(timeout=timeout):
            raise CallError("timeout", "too many calls in flight", method)
        call_id = next(self._ids)
        try:
            waiter: list[Any] = [threading.Event(), None]
            with self._pending_lock:
                self._pending[call_id] = waiter
            if not self.send({"type": "call", "id": call_id, "method": method, "params": params or {}}):
                raise CallError("internal", "host connection is closed", method)
            if not waiter[0].wait(timeout):
                raise CallError("timeout", f"no answer in {timeout:.0f} s", method)
            reply = waiter[1]
            if reply is None:
                raise CallError("internal", "host connection is closed", method)
            if reply.get("ok"):
                return reply.get("result") if reply.get("result") is not None else {}
            error = reply.get("error") or {}
            code = str(error.get("code") or "internal")
            cls = DeviceLost if code == "device_lost" else CallError
            raise cls(code, str(error.get("message") or ""), method)
        finally:
            with self._pending_lock:
                self._pending.pop(call_id, None)
            self._slots.release()

    def reply(self, call_id: Any, result: Any = None, *, error: tuple[str, str] | None = None) -> None:
        """Host side: answer a call."""
        if error is not None:
            self.send({"type": "result", "id": call_id, "ok": False,
                       "error": {"code": error[0], "message": error[1]}})
        else:
            self.send({"type": "result", "id": call_id, "ok": True, "result": result if result is not None else {}})

    def close(self) -> None:
        self._close()

    def _close(self) -> None:
        if self.closed.is_set():
            return
        self.closed.set()
        with self._pending_lock:
            waiters = list(self._pending.values())
        for waiter in waiters:
            waiter[0].set()
        try:
            self.on_close()
        except Exception:  # noqa: BLE001 - a callback must not kill the reader
            pass

    def _read_loop(self) -> None:
        try:
            while True:
                line = self._reader.readline(MAX_LINE + 1)
                if not line:
                    break
                if len(line) > MAX_LINE:
                    self.on_bad_line(line[:200])
                    continue
                line = line.strip()
                if not line:
                    continue
                try:
                    message = json.loads(line)
                except ValueError:
                    self.on_bad_line(line[:200])
                    continue
                if not isinstance(message, dict):
                    self.on_bad_line(line[:200])
                    continue
                if message.get("type") == "result":
                    with self._pending_lock:
                        waiter = self._pending.get(message.get("id"))
                    if waiter is not None:
                        waiter[1] = message
                        waiter[0].set()
                    continue
                try:
                    self.on_message(message)
                except Exception:  # noqa: BLE001
                    pass
        except (OSError, ValueError):
            pass
        finally:
            self._close()
