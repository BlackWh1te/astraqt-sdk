"""astra_bot.mcp.McpServer: the JSON-RPC surface an AI agent uses (initialize, tools/list, tools/call)."""
from __future__ import annotations

import base64
import json
from pathlib import Path
from typing import Any

import pytest

from astra_bot.devhost.backends import FakeBackend
from astra_bot.mcp import PROTOCOL_VERSIONS, McpServer
from conftest import bot_output_of, gradient_image, wait_for, wait_for_log

MCP_BOT = """
from astra_bot import Bot, run


class B(Bot):
    def on_start(self):
        self.log.info("mcp bot ready")

    def loop(self):
        self.status("Кручусь", laps=self.counter("laps", 1))
        self.sleep(0.2)


if __name__ == "__main__":
    run(B)
"""


@pytest.fixture
def server() -> Any:
    s = McpServer()
    s._backend = FakeBackend(gradient_image(320, 180), foreground="com.a.b")
    s._adb = None
    yield s
    s.close()


def rpc(server: McpServer, method: str, params: dict[str, Any] | None = None, mid: int = 1) -> dict[str, Any]:
    reply = server.handle({"jsonrpc": "2.0", "id": mid, "method": method, "params": params or {}})
    assert reply is not None
    assert reply["jsonrpc"] == "2.0" and reply["id"] == mid
    return reply


def tool(server: McpServer, name: str, arguments: dict[str, Any] | None = None) -> dict[str, Any]:
    return rpc(server, "tools/call", {"name": name, "arguments": arguments or {}})["result"]


def only_text(result: dict[str, Any]) -> str:
    return "\n".join(item["text"] for item in result["content"] if item["type"] == "text")


# ------------------------------------------------------------ handshake
def test_initialize_echoes_the_protocol_version(server: McpServer) -> None:
    result = rpc(server, "initialize", {"protocolVersion": "2025-06-18"})["result"]
    assert result["protocolVersion"] == "2025-06-18"
    assert result["serverInfo"]["name"] == "astra-bot"
    assert "tools" in result["capabilities"]


def test_initialize_falls_back_for_an_unknown_version(server: McpServer) -> None:
    result = rpc(server, "initialize", {"protocolVersion": "1999-01-01"})["result"]
    assert result["protocolVersion"] == PROTOCOL_VERSIONS[0]


def test_notifications_get_no_reply(server: McpServer) -> None:
    assert server.handle({"jsonrpc": "2.0", "method": "notifications/initialized"}) is None


def test_tools_list(server: McpServer) -> None:
    tools = rpc(server, "tools/list")["result"]["tools"]
    names = [t["name"] for t in tools]
    assert "bot_start" in names
    assert {"screenshot", "tap", "bot_stop", "bot_logs", "bot_status"} <= set(names)
    assert all("inputSchema" in t for t in tools)


def test_unknown_method(server: McpServer) -> None:
    assert rpc(server, "nope/at/all")["error"]["code"] == -32601


# ---------------------------------------------------------------- tools
def test_screenshot_returns_an_image(server: McpServer) -> None:
    """The old name still works and now answers with a JPEG (P1-8: 1024 px JPEG costs the child fewer tokens)."""
    result = tool(server, "screenshot")
    assert result["isError"] is False
    image = result["content"][0]
    assert image["type"] == "image"
    assert image["mimeType"] == "image/jpeg"
    assert base64.b64decode(image["data"])[:2] == b"\xff\xd8"
    assert "full size 320x180" in only_text(result)
    assert result["structuredContent"]["frame"] == [320, 180]
    assert server.last_shot is not None and server.last_shot.size == (320, 180)


def test_unknown_tool_is_an_error(server: McpServer) -> None:
    result = tool(server, "fly_to_the_moon")
    assert result["isError"] is True
    assert "unknown tool" in only_text(result)


def test_phone_text_and_key_go_to_the_device(server: McpServer) -> None:
    assert tool(server, "phone_text", {"text": "hello"})["isError"] is False
    assert tool(server, "key", {"key": "back"})["isError"] is False
    kinds = [a["kind"] for a in server._backend.actions]
    assert kinds == ["text", "key"]
    assert server._backend.actions[0]["text"] == "hello"


def test_bot_tools_without_a_bot(server: McpServer) -> None:
    assert "no bot started yet" in only_text(tool(server, "bot_status"))
    assert "no bot started yet" in only_text(tool(server, "bot_logs"))
    assert tool(server, "bot_reload")["isError"] is True


def test_bot_start_status_logs_stop(server: McpServer, bot_folder) -> None:
    folder = bot_folder(MCP_BOT)
    added = tool(server, "bot_add", {"folder": str(folder)})
    assert added["structuredContent"]["id"] == "test.bot", only_text(added)

    started = tool(server, "bot_start", {"id": "test.bot"})
    assert started["isError"] is False, only_text(started)
    assert "started test.bot 1.0.0" in only_text(started)
    assert server.host is not None
    assert wait_for_log(server.host, "mcp bot ready"), only_text(tool(server, "bot_logs"))

    status = json.loads(bot_output_of(tool(server, "bot_status")))   # the status text sits in the untrusted frame
    assert status["running"] is True
    assert status["bot"] == "test.bot"
    assert status["exit_code"] is None
    assert wait_for(lambda: json.loads(bot_output_of(tool(server, "bot_status")))["status"]
                    .get("state") == "Кручусь", 5)

    logs = only_text(tool(server, "bot_logs", {"lines": 50}))
    assert "mcp bot ready" in logs

    assert tool(server, "bot_start", {"id": "test.bot"})["isError"] is True     # already running

    stopped = only_text(tool(server, "bot_stop"))
    assert "stopped: code 0, reason user" in stopped
    assert server.host.exit_code == 0
    assert "not running" in only_text(tool(server, "bot_stop"))


def test_bot_reload_starts_the_bot_again(server: McpServer, bot_folder) -> None:
    folder = bot_folder(MCP_BOT)
    tool(server, "bot_add", {"folder": str(folder)})
    assert tool(server, "bot_start", {"id": "test.bot"})["isError"] is False
    first_run = server.host.run_id
    assert wait_for_log(server.host, "mcp bot ready")

    reloaded = tool(server, "bot_reload", {"id": "test.bot"})
    assert reloaded["isError"] is False, only_text(reloaded)
    assert server.host.run_id != first_run
    assert server.host.running is True
    assert wait_for_log(server.host, "mcp bot ready")
