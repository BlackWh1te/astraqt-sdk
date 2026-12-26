"""Coordinates in MCP tools are fractions 0..1 — including the JSON ints 0 and 1 (B6 of docs/MCP_REVIEW.md)."""
from __future__ import annotations

import json
from typing import Any

import cv2
import numpy as np

from astra_bot.mcp import McpServer
from conftest import call, error_of, workspace_dir, write_bot

BOT = """
from astra_bot import Bot, run


class B(Bot):
    def loop(self):
        return False


if __name__ == "__main__":
    run(B)
"""


def actions(server: McpServer) -> list[dict[str, Any]]:
    return server._backend.actions  # type: ignore[union-attr]


# ------------------------------------------------------------------- taps
def test_int_one_is_a_fraction_not_a_pixel(mcp_server: McpServer) -> None:
    """`tap {"x": 0.5, "y": 1}` used to hit the pixel (0, 1); now it is the bottom middle of the screen."""
    assert call(mcp_server, "phone_tap", {"x": 0.5, "y": 1})["isError"] is False
    assert actions(mcp_server)[-1] == dict(actions(mcp_server)[-1], kind="tap", x=160, y=179)


def test_int_zero_is_a_fraction(mcp_server: McpServer) -> None:
    assert call(mcp_server, "phone_tap", {"x": 0, "y": 0})["isError"] is False
    last = actions(mcp_server)[-1]
    assert (last["x"], last["y"]) == (0, 0)


def test_pixels_need_units_px(mcp_server: McpServer) -> None:
    assert call(mcp_server, "phone_tap", {"x": 100, "y": 50, "units": "px"})["isError"] is False
    last = actions(mcp_server)[-1]
    assert (last["x"], last["y"]) == (100, 50)


def test_a_number_above_one_without_units_is_refused(mcp_server: McpServer) -> None:
    payload = error_of(call(mcp_server, "phone_tap", {"x": 160, "y": 90}))
    assert payload["code"] == "bad_params"
    assert "px" in payload["message"]
    assert not actions(mcp_server)


def test_unknown_units_are_refused(mcp_server: McpServer) -> None:
    assert error_of(call(mcp_server, "phone_tap", {"x": 0.5, "y": 0.5, "units": "parrots"}))["code"] == "bad_params"


def test_the_old_tap_name_follows_the_same_rule(mcp_server: McpServer) -> None:
    assert call(mcp_server, "tap", {"x": 1, "y": 0.5})["isError"] is False
    last = actions(mcp_server)[-1]
    assert (last["x"], last["y"]) == (319, 90)


def test_swipe_takes_fractions_and_ms(mcp_server: McpServer) -> None:
    assert call(mcp_server, "phone_swipe", {"x1": 0, "y1": 1, "x2": 1, "y2": 0, "ms": 500})["isError"] is False
    last = actions(mcp_server)[-1]
    assert (last["x1"], last["y1"], last["x2"], last["y2"], last["ms"]) == (0, 179, 319, 0, 500)


def test_tap_without_coordinates_is_refused(mcp_server: McpServer) -> None:
    assert error_of(call(mcp_server, "phone_tap", {"x": 0.5}))["code"] == "bad_params"


# ----------------------------------------------------------------- regions
def test_crop_region_accepts_ints_zero_and_one(mcp_server: McpServer) -> None:
    """`{"x": 0, "y": 0.9, "w": 1, "h": 0.1}` is the bottom strip of the screen, not a 1x0 pixel box."""
    folder = write_bot(workspace_dir() / "strip-bot", BOT, bot_id="demo.strip")
    assert call(mcp_server, "phone_screenshot")["isError"] is False

    result = call(mcp_server, "cv_crop", {"id": "demo.strip", "x": 0, "y": 0.9, "w": 1, "h": 0.1, "name": "strip"})
    assert result["isError"] is False, result
    info = result["structuredContent"]
    assert info["rect_px"] == [0, 162, 320, 18]
    assert info["size"] == [320, 18]
    saved = cv2.imdecode(np.fromfile(str(folder / "templates" / "strip.png"), dtype=np.uint8), cv2.IMREAD_COLOR)
    assert saved.shape == (18, 320, 3)


def test_crop_region_in_pixels_needs_units(mcp_server: McpServer) -> None:
    write_bot(workspace_dir() / "px-bot", BOT, bot_id="demo.px")
    call(mcp_server, "phone_screenshot")
    refused = error_of(call(mcp_server, "cv_crop", {"id": "demo.px", "x": 10, "y": 20, "w": 40, "h": 30,
                                                   "name": "btn"}))
    assert refused["code"] == "bad_params"
    ok = call(mcp_server, "cv_crop", {"id": "demo.px", "x": 10, "y": 20, "w": 40, "h": 30, "name": "btn",
                                      "units": "px"})
    assert ok["structuredContent"]["rect_px"] == [10, 20, 40, 30]


def test_find_takes_a_region_as_an_array_or_an_object(mcp_server: McpServer) -> None:
    write_bot(workspace_dir() / "region-bot", BOT, bot_id="demo.region")
    call(mcp_server, "phone_screenshot")
    call(mcp_server, "cv_crop", {"id": "demo.region", "x": 0.1, "y": 0.1, "w": 0.2, "h": 0.2, "name": "mark"})

    as_array = call(mcp_server, "cv_find", {"id": "demo.region", "template": "templates/mark.png",
                                            "region": [0, 0, 0.6, 0.6], "fresh": False})
    assert as_array["isError"] is False, as_array
    assert as_array["structuredContent"]["region"] == [0.0, 0.0, 0.6, 0.6]

    as_object = call(mcp_server, "cv_find", {"id": "demo.region", "template": "templates/mark.png",
                                             "region": {"x": 0, "y": 0, "w": 1, "h": 1}, "fresh": False})
    assert as_object["structuredContent"]["region"] == [0.0, 0.0, 1.0, 1.0]


def test_a_broken_region_is_refused(mcp_server: McpServer) -> None:
    write_bot(workspace_dir() / "bad-region", BOT, bot_id="demo.badregion")
    call(mcp_server, "phone_screenshot")
    call(mcp_server, "cv_crop", {"id": "demo.badregion", "x": 0.1, "y": 0.1, "w": 0.2, "h": 0.2, "name": "mark"})
    payload = error_of(call(mcp_server, "cv_find", {"id": "demo.badregion", "template": "templates/mark.png",
                                                    "region": [0, 0, 2, 2], "fresh": False}))
    assert payload["code"] == "bad_params"


def test_colour_point_is_a_fraction(mcp_server: McpServer) -> None:
    call(mcp_server, "phone_screenshot")
    result = call(mcp_server, "cv_color", {"x": 0, "y": 0})
    assert result["isError"] is False
    info = result["structuredContent"]
    assert info["point_px"] == [0, 0]
    frame = mcp_server.last_shot
    assert info["bgr"] == list(frame.pixel(0, 0))
    assert info["hex"].startswith("#") and len(info["hex"]) == 7


def test_the_screenshot_text_tells_the_full_size(mcp_server: McpServer) -> None:
    result = call(mcp_server, "phone_screenshot")
    text = json.dumps(result["content"], ensure_ascii=False)
    assert "320x180" in text
    assert result["structuredContent"]["frame"] == [320, 180]
