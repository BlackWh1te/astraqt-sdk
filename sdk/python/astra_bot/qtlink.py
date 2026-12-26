"""Link from `astra-bot mcp` to a running Astra Qt (P0-3 of docs/MCP_REVIEW.md).

Astra Qt writes a small discovery file when its MCP server starts:

    %LOCALAPPDATA%\\AstraQt\\mcp.json   (Linux/macOS: ~/.local/share/AstraQt/mcp.json, override: $ASTRA_QT_MCP_FILE)
    {"port": 8742, "token": "...", "pid": 1234, "version": "1.3.0", "app": "C:/.../AstraQt.exe",
     "updated_at": 1766000000}

With that the stdio server talks to Astra Qt by JSON-RPC over `POST http://127.0.0.1:<port>/mcp` with an
`Authorization: Bearer <token>` header (urllib only, always with a timeout). Then the phone and the bot runs go
through Astra Qt: fast frames, the phone it already has open, its licence and its confirmation windows. Without the
file (Astra Qt not running) `astra-bot mcp` keeps working through ADB as before.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
import sys
import threading
from typing import Any
import urllib.error
import urllib.request

from .mcp_errors import ToolError, from_qt

DEFAULT_PORT = 8742
PROTOCOL_VERSION = "2025-06-18"
CALL_TIMEOUT = 20.0

#: Tools of the Astra Qt MCP server this link is allowed to call.
QT_TOOLS = ("get_state", "screenshot", "tap", "swipe", "hold", "system_button", "bots_list", "bot_add", "bot_start",
            "bot_stop", "bot_reload", "bot_status", "bot_logs", "bot_frame", "bot_settings", "astra_status")


def discovery_path() -> Path:
    """Where Astra Qt writes port and token."""
    env = os.environ.get("ASTRA_QT_MCP_FILE")
    if env:
        return Path(env).expanduser()
    if sys.platform == "win32":
        base = Path(os.environ.get("LOCALAPPDATA") or (Path.home() / "AppData" / "Local"))
        return base / "AstraQt" / "mcp.json"
    return Path.home() / ".local" / "share" / "AstraQt" / "mcp.json"


def read_discovery() -> dict[str, Any] | None:
    """The discovery file as a dict, or None if Astra Qt did not leave one."""
    path = discovery_path()
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return None
    if not isinstance(data, dict) or not str(data.get("token") or ""):
        return None
    data.setdefault("port", DEFAULT_PORT)
    data["file"] = str(path)
    return data


class QtLink:
    """JSON-RPC client of the Astra Qt MCP server (one process, 127.0.0.1, bearer token)."""

    def __init__(self, port: int, token: str, info: dict[str, Any] | None = None,
                 timeout: float = CALL_TIMEOUT) -> None:
        self.port = int(port or DEFAULT_PORT)
        self.token = str(token)
        self.info = dict(info or {})
        self.timeout = float(timeout)
        self.url = f"http://127.0.0.1:{self.port}/mcp"
        self.server_info: dict[str, Any] = {}
        self.instructions = ""
        self._id = 0
        self._lock = threading.Lock()
        self._serial: str | None = None
        self._serial_known = False

    # --------------------------------------------------------------- setup
    @classmethod
    def discover(cls, *, timeout: float = CALL_TIMEOUT) -> "QtLink | None":
        """Read the discovery file and shake hands. Returns None when Astra Qt is not running or does not answer."""
        data = read_discovery()
        if data is None:
            return None
        link = cls(int(data.get("port") or DEFAULT_PORT), str(data["token"]), data, timeout)
        try:
            link.initialize()
        except ToolError:
            return None
        return link

    def initialize(self) -> dict[str, Any]:
        result = self.rpc("initialize", {"protocolVersion": PROTOCOL_VERSION, "capabilities": {},
                                         "clientInfo": {"name": "astra-bot-sdk", "version": self.sdk_version()}})
        self.server_info = dict(result.get("serverInfo") or {})
        self.instructions = str(result.get("instructions") or "")
        try:
            self.rpc("notifications/initialized", None, notification=True)
        except ToolError:
            pass
        return result

    @staticmethod
    def sdk_version() -> str:
        from .bot import SDK_VERSION
        return SDK_VERSION

    # ---------------------------------------------------------------- wire
    def rpc(self, method: str, params: dict[str, Any] | None = None, *, notification: bool = False,
            timeout: float | None = None) -> dict[str, Any]:
        """One JSON-RPC call. Raises ToolError when Astra Qt is unreachable or answers with an error."""
        body: dict[str, Any] = {"jsonrpc": "2.0", "method": method}
        if params is not None:
            body["params"] = params
        if not notification:
            with self._lock:
                self._id += 1
                body["id"] = self._id
        request = urllib.request.Request(
            self.url, data=json.dumps(body, ensure_ascii=False).encode("utf-8"), method="POST",
            headers={"Content-Type": "application/json", "Accept": "application/json, text/event-stream",
                     "Authorization": f"Bearer {self.token}", "Origin": "http://127.0.0.1",
                     "User-Agent": "astra-bot-sdk"})
        try:
            with urllib.request.urlopen(request, timeout=timeout or self.timeout) as response:
                raw = response.read()
        except urllib.error.HTTPError as exc:
            text = exc.read().decode("utf-8", "replace")[:500]
            code = "needs_plan" if exc.code in (402, 403) else "internal"
            raise ToolError(code, f"Astra Qt ответила {exc.code}: {text or exc.reason}") from exc
        except (urllib.error.URLError, OSError, TimeoutError) as exc:
            raise ToolError("timeout", f"Astra Qt не отвечает на 127.0.0.1:{self.port} ({exc}).",
                            hint="Проверьте, запущена ли Astra Qt; без неё инструменты работают через ADB.") from exc
        if notification or not raw.strip():
            return {}
        try:
            message = json.loads(raw.decode("utf-8", "replace"))
        except ValueError as exc:
            raise ToolError("internal", f"Astra Qt прислала не JSON: {raw[:200]!r}") from exc
        if isinstance(message, dict) and message.get("error"):
            error = message["error"] or {}
            raise ToolError("internal", f"Astra Qt: {error.get('message') or error}")
        result = (message or {}).get("result") if isinstance(message, dict) else None
        return dict(result or {})

    def call(self, tool: str, arguments: dict[str, Any] | None = None, *,
             timeout: float | None = None) -> dict[str, Any]:
        """`tools/call` on Astra Qt. Its error text (our JSON) comes back as a ToolError unchanged."""
        if tool not in QT_TOOLS:
            raise ToolError("unsupported", f"Astra Qt не умеет инструмент «{tool}».")
        result = self.rpc("tools/call", {"name": tool, "arguments": dict(arguments or {})}, timeout=timeout)
        if result.get("isError"):
            raise from_qt(text_of(result), "internal")
        return result

    def call_json(self, tool: str, arguments: dict[str, Any] | None = None, **kwargs: Any) -> Any:
        """Same, but the text answer is parsed as JSON when it is JSON (Astra Qt answers with JSON strings)."""
        result = self.call(tool, arguments, **kwargs)
        structured = result.get("structuredContent")
        if isinstance(structured, (dict, list)):
            return structured
        text = text_of(result)
        try:
            return json.loads(text)
        except ValueError:
            return text

    # -------------------------------------------------------------- phone
    def state(self) -> dict[str, Any]:
        data = self.call_json("get_state")
        return data if isinstance(data, dict) else {"text": data}

    def device_serial(self) -> str | None:
        """Serial of the phone Astra Qt has open, if it tells us (B7: we must not send adb input to it)."""
        if self._serial_known:
            return self._serial
        self._serial_known = True
        for tool in ("get_state", "astra_status"):
            try:
                data = self.call_json(tool)
            except ToolError:
                continue
            for value in _serials(data):
                self._serial = value
                return value
        return None

    def screenshot(self, max_size: int = 1280) -> tuple[bytes, str, str]:
        """(image bytes, mime type, text) of the Astra Qt session screenshot."""
        import base64
        result = self.call("screenshot", {"max_size": max(320, min(1280, int(max_size or 1024)))}, timeout=30.0)
        for item in result.get("content") or []:
            if item.get("type") == "image" and item.get("data"):
                try:
                    data = base64.b64decode(item["data"])
                except (ValueError, TypeError) as exc:
                    raise ToolError("internal", "Astra Qt прислала испорченную картинку.") from exc
                return data, str(item.get("mimeType") or "image/jpeg"), text_of(result)
        raise ToolError("internal", "Astra Qt не прислала картинку.", next_tool="astra_status")

    def describe(self) -> dict[str, Any]:
        """Short state of the link for `astra_status`."""
        return {"connected": True, "port": self.port, "version": str(self.info.get("version") or ""),
                "app": str(self.info.get("app") or ""), "pid": self.info.get("pid"),
                "file": str(self.info.get("file") or ""), "server": self.server_info}


def text_of(result: dict[str, Any]) -> str:
    """All text items of an MCP result glued together."""
    return "\n".join(str(item.get("text") or "") for item in (result.get("content") or [])
                     if item.get("type") == "text").strip()


def _serials(data: Any, depth: int = 0) -> list[str]:
    """Pull anything that looks like a device serial out of Astra Qt's state."""
    found: list[str] = []
    if depth > 4:
        return found
    if isinstance(data, dict):
        for key, value in data.items():
            if key in ("serial", "device_serial", "device_id") and isinstance(value, str) and value.strip():
                found.append(value.strip())
            elif isinstance(value, (dict, list)):
                found += _serials(value, depth + 1)
    elif isinstance(data, list):
        for item in data:
            found += _serials(item, depth + 1)
    return found
