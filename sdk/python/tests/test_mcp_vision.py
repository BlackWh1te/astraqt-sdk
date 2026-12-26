"""Vision tools: cv_crop (uniqueness + base size), cv_find (best score + picture), cv_color (P0-5)."""
from __future__ import annotations

import base64
import json
from pathlib import Path

import numpy as np
import pytest

from astra_bot.devhost.backends import FakeBackend
from astra_bot.manifest import MANIFEST_NAME
from astra_bot.mcp import McpServer
from conftest import call, error_of, gradient_image, paste_pattern, text_of, workspace_dir, write_bot

BOT = """
from astra_bot import Bot, run


class B(Bot):
    def loop(self):
        return False


if __name__ == "__main__":
    run(B)
"""


@pytest.fixture
def screen() -> np.ndarray:
    """A fake 320x180 screen with one noisy «button» at (200, 40) 32x24."""
    image = gradient_image(320, 180)
    paste_pattern(image, 200, 40, 32, 24, seed=11)
    return image


@pytest.fixture
def server(screen: np.ndarray) -> McpServer:
    s = McpServer(use_qt=False)
    s._backend = FakeBackend(screen, foreground="com.a.b")
    yield s
    s.close()


@pytest.fixture
def bot(server: McpServer) -> Path:
    folder = write_bot(workspace_dir() / "vision-bot", BOT, bot_id="demo.vision")
    assert call(server, "phone_screenshot")["isError"] is False
    return folder


def crop_button(server: McpServer, name: str = "button") -> dict:
    return call(server, "cv_crop", {"id": "demo.vision", "x": 200 / 320, "y": 40 / 180, "w": 32 / 320,
                                    "h": 24 / 180, "name": name})


# ---------------------------------------------------------------- cv_crop
def test_cv_crop_saves_the_template_at_full_size(server: McpServer, bot: Path) -> None:
    result = crop_button(server)
    assert result["isError"] is False, text_of(result)
    info = result["structuredContent"]
    assert info["path"] == "templates/button.png"
    assert info["size"] == [32, 24]
    assert info["frame"] == [320, 180]
    assert (bot / "templates" / "button.png").is_file()
    assert result["content"][0]["type"] == "image"


def test_cv_crop_writes_the_base_size_into_the_manifest(server: McpServer, bot: Path) -> None:
    crop_button(server)
    raw = (bot / MANIFEST_NAME).read_text(encoding="utf-8")
    manifest = json.loads(raw)
    assert manifest["screen"]["base_width"] == 320 and manifest["screen"]["base_height"] == 180
    assert '\n  "format"' in raw, "the manifest keeps indent 2"
    assert any("базовый размер" in w for w in crop_button(server, "again")["structuredContent"]["warnings"]) is False


def test_cv_crop_warns_when_the_frame_has_another_size(server: McpServer, bot: Path) -> None:
    crop_button(server)
    server._backend = FakeBackend(gradient_image(640, 360))
    call(server, "phone_screenshot")
    warnings = call(server, "cv_crop", {"id": "demo.vision", "x": 0.1, "y": 0.1, "w": 0.2, "h": 0.2,
                                        "name": "other"})["structuredContent"]["warnings"]
    assert any("320x180" in w and "640x360" in w for w in warnings), warnings


def test_cv_crop_warns_when_the_template_looks_like_several_places(server: McpServer, bot: Path) -> None:
    image = gradient_image(320, 180)
    paste_pattern(image, 40, 40, 32, 24, seed=5)
    paste_pattern(image, 200, 120, 32, 24, seed=5)
    server._backend = FakeBackend(image)
    call(server, "phone_screenshot")

    info = call(server, "cv_crop", {"id": "demo.vision", "x": 40 / 320, "y": 40 / 180, "w": 32 / 320,
                                    "h": 24 / 180, "name": "twin"})["structuredContent"]
    assert info["looks_like_elsewhere"] == 1
    assert any("охоже ещё на 1 мест" in w for w in info["warnings"]), info["warnings"]


def test_cv_crop_needs_a_screenshot_first(mcp_server: McpServer) -> None:
    write_bot(workspace_dir() / "no-shot", BOT, bot_id="demo.noshot")
    payload = error_of(call(mcp_server, "cv_crop", {"id": "demo.noshot", "x": 0, "y": 0, "w": 0.2, "h": 0.2,
                                                   "name": "x"}))
    assert payload["code"] == "no_screenshot" and payload["next"] == "phone_screenshot"


def test_cv_crop_refuses_a_tiny_region(server: McpServer, bot: Path) -> None:
    assert error_of(call(server, "cv_crop", {"id": "demo.vision", "x": 0.1, "y": 0.1, "w": 0.005, "h": 0.005,
                                             "name": "dot"}))["code"] == "bad_params"


def test_the_old_crop_template_name_still_works(server: McpServer, bot: Path) -> None:
    result = call(server, "crop_template", {"id": "demo.vision", "x": 0.1, "y": 0.1, "w": 0.2, "h": 0.2,
                                            "output": "templates/old.png"})
    assert result["isError"] is False, text_of(result)
    assert (bot / "templates" / "old.png").is_file()


# ---------------------------------------------------------------- cv_find
def test_cv_find_locates_the_template_and_draws_it(server: McpServer, bot: Path) -> None:
    crop_button(server)
    result = call(server, "cv_find", {"id": "demo.vision", "template": "templates/button.png"})
    assert result["isError"] is False, text_of(result)
    info = result["structuredContent"]
    assert info["found"] >= 1
    best = info["matches"][0]
    assert best["score"] > 0.99
    assert best["center_px"] == [216, 52]
    assert best["center"] == [round(216 / 320, 4), round(52 / 180, 4)]
    image = result["content"][0]
    assert image["mimeType"] == "image/jpeg"
    assert base64.b64decode(image["data"])[:2] == b"\xff\xd8"
    assert "phone_tap" in text_of(result)


def test_cv_find_tells_the_best_score_when_it_finds_nothing(server: McpServer, bot: Path) -> None:
    crop_button(server)
    server._backend = FakeBackend(gradient_image(320, 180))     # the button is gone from the screen
    result = call(server, "cv_find", {"id": "demo.vision", "template": "templates/button.png", "threshold": 0.95})
    info = result["structuredContent"]
    assert result["isError"] is False
    assert info["found"] == 0
    assert 0.0 <= info["best_score"] < 0.95
    assert str(info["best_score"]) in text_of(result)
    assert info["hint"] and info["next"] == "cv_crop"


def test_cv_find_can_use_the_last_screenshot(server: McpServer, bot: Path) -> None:
    crop_button(server)
    frames_before = server._backend._count
    call(server, "cv_find", {"id": "demo.vision", "template": "templates/button.png", "fresh": False})
    assert server._backend._count == frames_before, "fresh=false must not touch the phone"


def test_cv_find_without_a_template_file(server: McpServer, bot: Path) -> None:
    payload = error_of(call(server, "cv_find", {"id": "demo.vision", "template": "templates/nothing.png"}))
    assert payload["code"] == "bad_params" and payload["next"] == "cv_crop"


def test_cv_find_checks_the_threshold(server: McpServer, bot: Path) -> None:
    crop_button(server)
    assert error_of(call(server, "cv_find", {"id": "demo.vision", "template": "templates/button.png",
                                             "threshold": 5}))["code"] == "bad_params"


def test_the_old_find_template_name_still_works(server: McpServer, bot: Path) -> None:
    crop_button(server)
    result = call(server, "find_template", {"id": "demo.vision", "template": "templates/button.png"})
    assert result["structuredContent"]["found"] >= 1


# --------------------------------------------------------------- cv_color
def test_cv_color_reads_the_pixel(server: McpServer, bot: Path, screen: np.ndarray) -> None:
    result = call(server, "cv_color", {"x": 100 / 320, "y": 90 / 180})
    info = result["structuredContent"]
    b, g, r = (int(v) for v in screen[90, 100])
    assert info["bgr"] == [b, g, r]
    assert info["rgb"] == [r, g, b]
    assert info["hex"] == f"#{r:02x}{g:02x}{b:02x}"
    assert "color_near" in text_of(result)


def test_cv_color_can_take_a_fresh_frame(mcp_server: McpServer) -> None:
    result = call(mcp_server, "cv_color", {"x": 0.5, "y": 0.5, "fresh": True})
    assert result["isError"] is False
    assert mcp_server.last_shot is not None
