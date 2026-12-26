"""The link to a running Astra Qt (P0-3) against a fake local MCP server: routing, pass-through errors and B7.

The fake server speaks the same JSON-RPC over HTTP as Astra Qt (`POST /mcp`, bearer token) and answers from memory;
no real Astra Qt, no phone and no adb are touched by these tests.
"""
from __future__ import annotations

import base64
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import threading
import time
from typing import Any

import cv2
import pytest

from astra_bot.mcp import McpServer
from astra_bot.qtlink import QtLink, read_discovery
from conftest import call, error_of, gradient_image, text_of, workspace_dir, write_bot

BOT = """
from astra_bot import Bot, run


class B(Bot):
    def loop(self):
        return False


if __name__ == "__main__":
    run(B)
"""


# ------------------------------------------------------------ fake Astra Qt
def _jpeg(width: int = 400, height: int = 300) -> bytes:
    ok, data = cv2.imencode(".jpg", gradient_image(width, height))
    assert ok
    return data.tobytes()


def _text_result(text: str) -> dict[str, Any]:
    return {"content": [{"type": "text", "text": text}], "isError": False}


class _Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *args: Any) -> None:  # keep pytest output clean
        pass

    def do_POST(self) -> None:  # noqa: N802 - name comes from BaseHTTPRequestHandler
        state = self.server.state  # type: ignore[attr-defined]
        if self.headers.get("Authorization") != f"Bearer {state['token']}":
            self._send(401, b"bad token", "text/plain")
            return
        if self.path != "/mcp":
            self._send(404, b"no such path", "text/plain")
            return
        raw = self.rfile.read(int(self.headers.get("Content-Length") or 0))
        message = json.loads(raw or b"{}")
        state["messages"].append(message)
        if message.get("id") is None:
            self._send(202, b"", "application/json")
            return
        result = _dispatch(state, message)
        body = json.dumps({"jsonrpc": "2.0", "id": message["id"], "result": result}).encode("utf-8")
        self._send(200, body, "application/json")

    def _send(self, code: int, body: bytes, mime: str) -> None:
        self.send_response(code)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        if body:
            self.wfile.write(body)


def _dispatch(state: dict[str, Any], message: dict[str, Any]) -> dict[str, Any]:
    method = message.get("method")
    if method == "initialize":
        return {"protocolVersion": "2025-06-18", "capabilities": {"tools": {}},
                "serverInfo": {"name": "astra-qt", "version": "1.3.0"},
                "instructions": "Инструменты Astra Qt"}
    if method != "tools/call":
        return {}
    params = message.get("params") or {}
    name = str(params.get("name"))
    args = dict(params.get("arguments") or {})
    state["calls"].append((name, args))
    if name in state["errors"]:
        payload = state["errors"][name]
        text = payload if isinstance(payload, str) else json.dumps(payload, ensure_ascii=False)
        return {"content": [{"type": "text", "text": text}], "isError": True}
    if name == "get_state":
        return _text_result(json.dumps(dict(state["state"]), ensure_ascii=False))
    if name == "astra_status":
        return _text_result(json.dumps({"version": "1.3.0", "plan": "pro", "bots": 1}, ensure_ascii=False))
    if name == "screenshot":
        return {"content": [{"type": "image", "mimeType": "image/jpeg",
                             "data": base64.b64encode(state["image"]).decode()},
                            {"type": "text", "text": "full size 400x300"}], "isError": False}
    if name == "bots_list":
        return _text_result(json.dumps(state["bots"], ensure_ascii=False))
    if name in ("tap", "swipe", "hold", "system_button", "bot_add", "bot_stop", "bot_reload"):
        return _text_result(json.dumps({"ok": True, **args}, ensure_ascii=False))
    if name == "bot_start":
        return _text_result(json.dumps({"started": args.get("id"), "device": args.get("device", "session")},
                                       ensure_ascii=False))
    if name == "bot_status":
        return _text_result(json.dumps({"running": True, "id": args.get("id")}, ensure_ascii=False))
    if name == "bot_logs":
        return _text_result(json.dumps({"cursor": 7, "lines": ["12:00:00 INFO из Astra Qt"],
                                        "since": args.get("since")}, ensure_ascii=False))
    if name == "bot_settings":
        return _text_result(json.dumps({"values": {"rounds": 5}, "schema": []}, ensure_ascii=False))
    if name == "bot_frame":
        return {"content": [{"type": "image", "mimeType": "image/jpeg",
                             "data": base64.b64encode(state["image"]).decode()}], "isError": False}
    return {"content": [{"type": "text", "text": f"нет инструмента {name}"}], "isError": True}


@pytest.fixture
def fake_qt(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Any:
    """A fake Astra Qt MCP server plus its discovery file (only this test starts and stops it)."""
    state: dict[str, Any] = {"token": "t0ken-" + "x" * 8, "calls": [], "messages": [], "errors": {},
                             "image": _jpeg(), "bots": [{"id": "qt.bot", "folder": str(tmp_path / "qt-bot")}],
                             "state": {"mode": "assistant", "serial": "FAKEPHONE1", "package": "com.a.b"}}
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
    httpd.state = state  # type: ignore[attr-defined]
    state["port"] = httpd.server_address[1]
    thread = threading.Thread(target=lambda: httpd.serve_forever(poll_interval=0.02), name="fake-astra-qt",
                              daemon=True)
    thread.start()
    discovery = tmp_path / "mcp.json"
    discovery.write_text(json.dumps({"port": state["port"], "token": state["token"], "pid": 4242,
                                     "version": "1.3.0", "app": "D:/Programs/Astra Qt/AstraQt.exe",
                                     "updated_at": int(time.time())}), encoding="utf-8")
    monkeypatch.setenv("ASTRA_QT_MCP_FILE", str(discovery))
    state["file"] = discovery
    # adb must never be used while the link is alive: make sure a mistake would fail loudly instead of touching it.
    monkeypatch.setattr("astra_bot.devhost.adb.find_adb", lambda *a, **k: None)
    yield state
    httpd.shutdown()
    httpd.server_close()
    thread.join(5)


@pytest.fixture
def linked() -> Any:
    server = McpServer()
    yield server
    server.close()


# ------------------------------------------------------------- discovery
def test_discovery_file_is_read(fake_qt: dict[str, Any]) -> None:
    data = read_discovery()
    assert data and data["port"] == fake_qt["port"] and data["token"] == fake_qt["token"]


def test_discover_shakes_hands(fake_qt: dict[str, Any]) -> None:
    link = QtLink.discover()
    assert link is not None
    assert link.describe()["version"] == "1.3.0"
    assert link.server_info["name"] == "astra-qt"
    assert any(m.get("method") == "initialize" for m in fake_qt["messages"])


def test_a_wrong_token_means_no_link(fake_qt: dict[str, Any]) -> None:
    Path(fake_qt["file"]).write_text(json.dumps({"port": fake_qt["port"], "token": "wrong"}), encoding="utf-8")
    assert QtLink.discover() is None


def test_no_file_means_no_link(fake_qt: dict[str, Any]) -> None:
    Path(fake_qt["file"]).unlink()
    assert QtLink.discover() is None
    assert McpServer().link() is None


def test_an_unknown_tool_is_not_sent(fake_qt: dict[str, Any]) -> None:
    from astra_bot.mcp_errors import ToolError
    link = QtLink.discover()
    assert link is not None
    with pytest.raises(ToolError) as exc:
        link.call("format_the_disk", {})
    assert exc.value.code == "unsupported"
    assert not [c for c in fake_qt["calls"] if c[0] == "format_the_disk"]


# ------------------------------------------------------- routing to Qt
def test_screenshot_comes_from_astra_qt(fake_qt: dict[str, Any], linked: McpServer) -> None:
    result = call(linked, "phone_screenshot")
    assert result["isError"] is False, text_of(result)
    info = result["structuredContent"]
    assert info["source"] == "astra_qt"
    assert info["frame"] == [400, 300]
    assert linked.last_shot is not None and linked.last_shot.size == (400, 300)
    assert linked._backend is None, "adb must stay untouched while Astra Qt is linked"
    assert ("screenshot", {"max_size": 1280}) in fake_qt["calls"]


def test_the_qt_frame_feeds_the_vision_tools(fake_qt: dict[str, Any], linked: McpServer) -> None:
    call(linked, "phone_screenshot")
    colour = call(linked, "cv_color", {"x": 0.5, "y": 0.5})
    assert colour["isError"] is False
    assert colour["structuredContent"]["frame"] == [400, 300]


def test_tap_and_swipe_go_through_qt_in_fractions(fake_qt: dict[str, Any], linked: McpServer) -> None:
    assert call(linked, "phone_tap", {"x": 0.5, "y": 0.25})["isError"] is False
    assert ("tap", {"x": 0.5, "y": 0.25}) in fake_qt["calls"]
    assert call(linked, "phone_swipe", {"x1": 0, "y1": 1, "x2": 1, "y2": 0, "ms": 400})["isError"] is False
    assert ("swipe", {"x1": 0.0, "y1": 1.0, "x2": 1.0, "y2": 0.0, "duration_ms": 400}) in fake_qt["calls"]


def test_back_goes_through_the_system_button(fake_qt: dict[str, Any], linked: McpServer) -> None:
    assert call(linked, "phone_key", {"key": "back"})["isError"] is False
    assert ("system_button", {"button": "back"}) in fake_qt["calls"]


# --------------------------------------------------------------- B7
def test_text_input_is_refused_while_astra_qt_holds_the_phone(fake_qt: dict[str, Any], linked: McpServer) -> None:
    """B7: a second `adb input` on the phone Astra Qt has open breaks touches, so the SDK refuses instead."""
    payload = error_of(call(linked, "phone_text", {"text": "hello"}))
    assert payload["code"] == "phone_busy"
    assert "Astra Qt" in payload["message"] and "FAKEPHONE1" in payload["message"]
    assert linked._backend is None


def test_other_keys_are_refused_too(fake_qt: dict[str, Any], linked: McpServer) -> None:
    assert error_of(call(linked, "phone_key", {"key": "enter"}))["code"] == "phone_busy"


def test_refusal_also_when_astra_qt_does_not_say_which_phone(fake_qt: dict[str, Any], linked: McpServer) -> None:
    fake_qt["state"] = {"mode": "assistant"}
    fake_qt["errors"]["astra_status"] = {"code": "unsupported", "message": "нет", "hint": "нет", "next": ""}
    payload = error_of(call(linked, "phone_text", {"text": "hi"}))
    assert payload["code"] == "phone_busy"
    assert "какой именно" in payload["message"]


def test_adb_input_is_allowed_on_another_phone(fake_qt: dict[str, Any]) -> None:
    server = McpServer(device="OTHERPHONE")
    try:
        assert server.link() is not None
        server._guard_adb_input("нажатие")  # another serial: Astra Qt is not in the way
    finally:
        server.close()


# ------------------------------------------------------------ bot tools
def test_bot_start_asks_astra_qt_to_add_the_bot_first(fake_qt: dict[str, Any], linked: McpServer) -> None:
    write_bot(workspace_dir() / "linked-bot", BOT, bot_id="demo.linked")
    result = call(linked, "bot_start", {"id": "demo.linked"})
    assert result["isError"] is False, text_of(result)
    names = [name for name, _ in fake_qt["calls"]]
    assert names.index("bot_add") < names.index("bot_start")
    assert ("bot_start", {"id": "demo.linked"}) in fake_qt["calls"]
    assert result["structuredContent"]["source"] == "astra_qt"


def test_needs_consent_from_astra_qt_is_passed_through(fake_qt: dict[str, Any], linked: McpServer) -> None:
    write_bot(workspace_dir() / "consent-bot", BOT, bot_id="demo.consent")
    fake_qt["errors"]["bot_add"] = {"code": "needs_consent", "message": "Подтвердите добавление бота в Astra Qt",
                                    "hint": "Нажмите «Разрешить» в окне Astra Qt", "next": "bot_start"}
    payload = error_of(call(linked, "bot_start", {"id": "demo.consent"}))
    assert payload["code"] == "needs_consent"
    assert payload["message"] == "Подтвердите добавление бота в Astra Qt"
    assert payload["next"] == "bot_start"
    assert "bot_start" not in [name for name, _ in fake_qt["calls"]]


def test_a_bot_astra_qt_already_knows_is_not_added_again(fake_qt: dict[str, Any], linked: McpServer,
                                                         tmp_path: Path) -> None:
    folder = write_bot(tmp_path / "qt-bot", BOT, bot_id="qt.bot")
    fake_qt["bots"] = [{"id": "qt.bot", "folder": str(folder)}]
    assert call(linked, "bot_start", {"id": "qt.bot"})["isError"] is False
    assert "bot_add" not in [name for name, _ in fake_qt["calls"]]


def test_logs_and_status_come_from_astra_qt(fake_qt: dict[str, Any], linked: McpServer) -> None:
    write_bot(workspace_dir() / "log-bot", BOT, bot_id="demo.logs")
    logs = call(linked, "bot_logs", {"id": "demo.logs", "since": 3})
    assert logs["structuredContent"]["cursor"] == 7
    assert ("bot_logs", {"id": "demo.logs", "lines": 60, "level": "info", "since": 3}) in fake_qt["calls"]
    status = call(linked, "bot_status", {"id": "demo.logs"})
    assert status["structuredContent"]["running"] is True


def test_astra_status_shows_the_link(fake_qt: dict[str, Any], linked: McpServer) -> None:
    info = call(linked, "astra_status")["structuredContent"]
    assert info["astra_qt"]["connected"] is True
    assert info["astra_qt"]["version"] == "1.3.0"
    assert info["astra_qt"]["astra_status"]["plan"] == "pro"
    assert info["devices"] == [], "while Astra Qt is linked the SDK does not poll adb"
