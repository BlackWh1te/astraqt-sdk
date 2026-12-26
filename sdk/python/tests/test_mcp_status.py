"""`astra_status` and `astra-bot info`: what the child has (Python, libraries, adb, Astra Qt, bots), P0-6.

adb is never really called here: `find_adb`/`list_devices` are replaced, so no test can poke a real phone.
"""
from __future__ import annotations

from typing import Any

import pytest

from astra_bot.cli import main
from astra_bot.mcp import McpServer
from astra_bot.qtlink import discovery_path
from conftest import call, text_of, workspace_dir, write_bot

BOT = """
from astra_bot import Bot, run


class B(Bot):
    def loop(self):
        return False


if __name__ == "__main__":
    run(B)
"""


@pytest.fixture
def no_adb(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("astra_bot.devhost.adb.find_adb", lambda *a, **k: None)
    monkeypatch.setattr("astra_bot.devhost.adb.list_devices", lambda adb: [])


@pytest.fixture
def one_device(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("astra_bot.devhost.adb.find_adb", lambda *a, **k: "D:/fake/adb.exe")
    monkeypatch.setattr("astra_bot.devhost.adb.list_devices",
                        lambda adb: [{"serial": "FAKE1", "state": "device", "model": "Fake_Phone"}])


def status(server: McpServer) -> dict[str, Any]:
    result = call(server, "astra_status")
    assert result["isError"] is False, text_of(result)
    return result["structuredContent"]


# ------------------------------------------------------------ environment
def test_status_describes_python_and_libraries(mcp_server: McpServer, one_device: None) -> None:
    info = status(mcp_server)
    assert info["sdk"]
    assert info["python"]["version"].startswith("3.")
    assert info["packages"]["numpy"] != "нет"
    assert info["packages"]["cv2"] != "нет"
    assert info["packages"]["cryptography"] != "нет"
    assert info["adb"] == "D:/fake/adb.exe"
    assert info["devices"][0]["serial"] == "FAKE1"
    assert "SDK astra-bot" in text_of(call(mcp_server, "astra_status"))


def test_status_says_when_astra_qt_is_not_running(mcp_server: McpServer, one_device: None) -> None:
    info = status(mcp_server)
    assert info["astra_qt"]["connected"] is False
    assert info["astra_qt"]["file"] == str(discovery_path())
    assert "Astra Qt: не запущена" in text_of(call(mcp_server, "astra_status"))


def test_status_without_a_phone_asks_for_one(mcp_server: McpServer, no_adb: None) -> None:
    info = status(mcp_server)
    assert info["devices"] == []
    assert info["next"] == "astra_status"
    assert "Телефона не видно" in info["advice"]


def test_status_sends_a_beginner_to_bot_create(mcp_server: McpServer, one_device: None) -> None:
    info = status(mcp_server)
    assert info["workspace"] == str(workspace_dir())
    assert info["bots"] == []
    assert info["next"] == "bot_create"


def test_status_lists_the_bots_of_the_workspace(mcp_server: McpServer, one_device: None) -> None:
    write_bot(workspace_dir() / "known", BOT, bot_id="demo.known")
    info = status(mcp_server)
    assert [b["id"] for b in info["bots"]] == ["demo.known"]
    assert info["next"] == "phone_screenshot"
    assert "ботов 1" in text_of(call(mcp_server, "astra_status"))


def test_status_shows_a_broken_manifest(mcp_server: McpServer, one_device: None) -> None:
    folder = workspace_dir() / "broken"
    folder.mkdir(parents=True)
    (folder / "astra-bot.json").write_text('{"format": "astra-bot"}', encoding="utf-8")
    info = status(mcp_server)
    assert info["bots"][0]["problems"]


def test_the_old_devices_name_now_answers_with_the_status(mcp_server: McpServer, one_device: None) -> None:
    assert call(mcp_server, "devices")["structuredContent"]["sdk"]


# -------------------------------------------------------------- astra-bot info
def test_info_command_prints_the_environment(capsys: pytest.CaptureFixture[str], one_device: None) -> None:
    assert main(["info"]) == 0
    out = capsys.readouterr().out
    assert "astra-bot SDK" in out
    assert "библиотеки:" in out
    assert "папка ботов:" in out
    assert "Astra Qt: не запущена" in out
