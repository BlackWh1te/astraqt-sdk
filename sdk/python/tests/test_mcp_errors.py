"""One error format for every MCP tool: {code, message, hint, next} in structuredContent and in the text (P0-8)."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from astra_bot.devhost.backends import HostError
from astra_bot.errors import ManifestError
from astra_bot.mcp import McpServer
from astra_bot.mcp_errors import CODES, ToolError, as_tool_error, from_qt
from conftest import call, error_of, text_of

PROTOCOL_CODES = {"bad_params", "unknown_method", "unsupported", "not_permitted", "paused", "not_foreground",
                  "rate_limited", "device_lost", "timeout", "internal"}
TOOL_CODES = {"needs_plan", "needs_consent", "phone_busy", "no_python", "sdk_missing", "bot_not_found",
              "bad_manifest", "limit_reached", "not_running", "no_device", "no_screenshot", "file_not_allowed",
              "edit_not_found", "edit_not_unique"}


# ---------------------------------------------------------------- the table
def test_every_promised_code_is_in_the_table() -> None:
    assert PROTOCOL_CODES | TOOL_CODES <= set(CODES)


def test_every_code_explains_itself_in_russian() -> None:
    for code, (what, hint, nxt) in CODES.items():
        assert what and hint, code
        assert any("а" <= ch.lower() <= "я" for ch in what), f"{code}: message must be Russian"
        assert any("а" <= ch.lower() <= "я" for ch in hint), f"{code}: hint must be Russian"
        assert nxt == "" or nxt.replace("_", "").isalnum(), code


def test_the_doc_lists_every_code() -> None:
    doc = Path(__file__).resolve().parents[3] / "docs" / "dev" / "08-errors.md"
    if not doc.is_file():
        pytest.skip("docs/ is not next to the package (installed copy)")
    text = doc.read_text(encoding="utf-8")
    for code in CODES:
        assert f"`{code}`" in text, f"{code} is not described in docs/dev/08-errors.md"


# ---------------------------------------------------------------- ToolError
def test_tool_error_fills_message_hint_and_next_from_the_table() -> None:
    payload = ToolError("no_screenshot").payload()
    assert payload["code"] == "no_screenshot"
    assert payload["message"] == CODES["no_screenshot"][0]
    assert payload["hint"] == CODES["no_screenshot"][1]
    assert payload["next"] == "phone_screenshot"


def test_tool_error_keeps_what_the_caller_said() -> None:
    payload = ToolError("bad_params", "Нужен id бота.", "Возьмите id из bot_list.", "bot_list", problems=["x"]
                        ).payload()
    assert payload == {"code": "bad_params", "message": "Нужен id бота.", "hint": "Возьмите id из bot_list.",
                       "next": "bot_list", "problems": ["x"]}


def test_an_unknown_code_becomes_internal() -> None:
    assert ToolError("nonsense", "что-то").payload()["code"] == "internal"


def test_as_tool_error_maps_host_and_manifest_errors() -> None:
    assert as_tool_error(HostError("rate_limited", "too fast")).code == "rate_limited"
    bad = as_tool_error(ManifestError(["нет поля «name»"]))
    assert bad.code == "bad_manifest" and bad.payload()["problems"] == ["нет поля «name»"]
    assert as_tool_error(ValueError("boom")).code == "internal"


def test_from_qt_passes_an_astra_qt_error_through() -> None:
    error = from_qt(json.dumps({"code": "needs_consent", "message": "Подтвердите в Astra Qt",
                                "hint": "Нажмите «Разрешить»", "next": "bot_status"}, ensure_ascii=False))
    assert error.code == "needs_consent" and error.next_tool == "bot_status"
    assert error.message == "Подтвердите в Astra Qt"


def test_from_qt_wraps_plain_text() -> None:
    error = from_qt("Телефоном сейчас управляет Ассистент", "phone_busy")
    assert error.code == "phone_busy" and "Ассистент" in error.message and error.hint


# ------------------------------------------------------------------- tools
def test_an_unknown_tool_answers_with_a_code(mcp_server: McpServer) -> None:
    payload = error_of(call(mcp_server, "fly_to_the_moon"))
    assert payload["code"] == "unknown_method"
    assert payload["hint"]


def test_a_tool_error_repeats_itself_as_text(mcp_server: McpServer) -> None:
    result = call(mcp_server, "cv_crop", {"x": 0, "y": 0, "w": 0.5, "h": 0.5, "name": "btn"})
    payload = error_of(result)
    assert payload["code"] == "no_screenshot"
    assert payload["next"] == "phone_screenshot"
    assert json.loads(text_of(result))["hint"] == payload["hint"]


def test_a_missing_bot_points_at_bot_list(mcp_server: McpServer) -> None:
    payload = error_of(call(mcp_server, "bot_files", {"id": "nobody.nothing"}))
    assert payload["code"] == "bot_not_found"
    assert payload["next"] in ("bot_list", "bot_create")


def test_errors_never_look_like_success(mcp_server: McpServer) -> None:
    result = call(mcp_server, "phone_tap", {"x": 5, "y": 5})
    assert result["isError"] is True
    assert result["structuredContent"]["code"] == "bad_params"
    assert "units" in result["structuredContent"]["message"] or "доли" in result["structuredContent"]["message"]
