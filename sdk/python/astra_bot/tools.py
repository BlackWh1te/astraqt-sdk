"""Astra Qt features for bots (`self.app`) and the bridge to your own game (`self.bridge`).

The app itself is the developer toolkit: profile keys, macros, recording, panels and the HUD are the same features
a player uses by hand. Each needs its permission in astra-bot.json. The dev host (`astra-bot run`) answers
`app.*` with `unsupported`, except `notify`, `hud` and `ui` (panels, see ui.py), which it prints to the console.
"""
from __future__ import annotations

import json
import socket
import threading
from typing import Any, Callable

from .errors import CallError


class AppTools:
    def __init__(self, call: Callable[..., Any], gate: Callable[[], None]) -> None:
        self._call = call
        self._gate = gate

    def profile_keys(self) -> list[dict[str, Any]]:
        """Keys of the game's control profile in Astra Qt: [{"key": "Q", "name": "Атака", "x": .8, "y": .7}]."""
        return list((self._call("app.profile_keys", {}) or {}).get("keys") or [])

    def press_key(self, key: str, action: str = "press") -> None:
        """Press a profile key exactly as the player's keyboard would (all mapping rules apply)."""
        self._gate()
        self._call("app.press_key", {"key": key, "action": action})

    def macros(self) -> list[dict[str, Any]]:
        return list((self._call("app.macros", {}) or {}).get("macros") or [])

    def run_macro(self, macro_id: str) -> None:
        self._gate()
        self._call("app.run_macro", {"id": macro_id})

    def record(self, action: str = "save_replay", seconds: int = 30) -> str:
        """"start" / "stop" a recording or "save_replay" of the last N seconds. Returns the file path."""
        return str((self._call("app.record", {"action": action, "seconds": int(seconds)}) or {}).get("file") or "")

    def ai_ask(self, prompt: str, model: str | None = None, timeout: float = 90.0) -> str:
        """Ask the user's own AI about the current screen (paid from their provider account). Astra Qt 1.3.1 still answers `unsupported`."""
        params: dict[str, Any] = {"prompt": prompt}
        if model:
            params["model"] = model
        return str((self._call("app.ai_ask", params, timeout=timeout) or {}).get("text") or "")

    def hud(self, items: list[dict[str, Any]], ttl_ms: int = 1500) -> None:
        """Debug shapes over the phone window: [{"kind": "box", "x":.., "y":.., "w":.., "h":.., "text": ".."}].

        `kind`: `box` (x, y, w, h), `text` (x, y, text), `line` (x, y, x2, y2), `circle` (x, y, r) or `point`
        (x, y); coordinates are fractions of the picture, `color` is "#RRGGBB" or "#RRGGBBAA", `ttl_ms` is
        100..5000. Up to 64 items, every call replaces the previous shapes. Needs the `app.ui` permission (and
        the shapes are visible only while the bot controls the phone); a host without them simply draws nothing.
        """
        try:
            self._call("app.hud", {"items": items, "ttl_ms": int(ttl_ms)})
        except CallError as exc:
            if exc.code not in ("unsupported", "not_permitted", "rate_limited"):
                raise

    def notify(self, title: str, text: str = "") -> None:
        try:
            self._call("app.notify", {"title": str(title)[:80], "text": str(text)[:300]})
        except CallError as exc:
            if exc.code != "unsupported":
                raise


class BridgeClient:
    """JSON-lines client for Astra Game Bridge inside YOUR game (docs/GAME_BRIDGE.md)."""

    def __init__(self, port: int, timeout: float = 5.0) -> None:
        self._sock = socket.create_connection(("127.0.0.1", port), timeout=timeout)
        self._sock.settimeout(timeout)
        self._file = self._sock.makefile("rwb")
        self._lock = threading.Lock()
        self._next = 1
        self.events: list[dict[str, Any]] = []

    def request(self, method: str, params: dict[str, Any] | None = None) -> Any:
        with self._lock:
            call_id = self._next
            self._next += 1
            line = json.dumps({"id": call_id, "method": method, "params": params or {}}, ensure_ascii=False)
            self._file.write(line.encode("utf-8") + b"\n")
            self._file.flush()
            while True:
                raw = self._file.readline()
                if not raw:
                    raise ConnectionError("game bridge closed the connection")
                message = json.loads(raw)
                if "event" in message:
                    self.events.append(message)
                    del self.events[:-200]
                    continue
                if message.get("id") != call_id:
                    continue
                if "error" in message:
                    raise CallError(str(message["error"].get("code", "bridge_error")),
                                    str(message["error"].get("message", "")), method)
                return message.get("result")

    def close(self) -> None:
        try:
            self._file.close()
        finally:
            self._sock.close()


class Bridge:
    def __init__(self, call: Callable[..., Any]) -> None:
        self._call = call

    def forward(self, remote: str = "tcp:7400") -> int:
        """Forward a port of the game on the phone to 127.0.0.1 on the PC; returns the PC port."""
        return int((self._call("bridge.forward", {"remote": remote}) or {}).get("port") or 0)

    def connect(self, remote: str = "tcp:7400", timeout: float = 5.0) -> BridgeClient:
        return BridgeClient(self.forward(remote), timeout)
