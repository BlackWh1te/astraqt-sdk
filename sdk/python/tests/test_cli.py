"""astra_bot.cli.main(): the `new`, `check`, `crop` and `pack` commands (the ones that need no phone)."""
from __future__ import annotations

import json
from pathlib import Path

import cv2
import numpy as np
import pytest

from astra_bot.cli import main
from astra_bot.manifest import MANIFEST_NAME
from conftest import gradient_image, write_bot

BOT_CODE = """
from astra_bot import Bot, run


class B(Bot):
    def loop(self):
        return False


if __name__ == "__main__":
    run(B)
"""


# ----------------------------------------------------------------- new
@pytest.fixture
def new_bot(tmp_path: Path) -> Path:
    target = tmp_path / "demo"
    assert main(["new", "demo.cli-bot", "--dir", str(target), "--game", "com.x.y"]) == 0
    return target


def test_new_creates_a_bot(new_bot: Path) -> None:
    manifest = json.loads((new_bot / MANIFEST_NAME).read_text(encoding="utf-8"))
    assert manifest["id"] == "demo.cli-bot"
    assert manifest["game"]["packages"] == ["com.x.y"]
    assert manifest["author"]["name"] == "demo"
    assert "__BOT_ID__" not in (new_bot / "main.py").read_text(encoding="utf-8")
    assert (new_bot / "main.py").is_file()


def test_check_passes_on_a_new_bot(new_bot: Path) -> None:
    assert main(["check", str(new_bot)]) == 0
    assert main(["check", str(new_bot), "--strict"]) == 0


def test_new_without_game_drops_the_game_block(tmp_path: Path) -> None:
    target = tmp_path / "nogame"
    assert main(["new", "demo.nogame", "--dir", str(target)]) == 0
    manifest = json.loads((target / MANIFEST_NAME).read_text(encoding="utf-8"))
    assert "game" not in manifest
    assert main(["check", str(target)]) == 0


def test_new_refuses_a_bad_id(tmp_path: Path) -> None:
    with pytest.raises(SystemExit):
        main(["new", "NO", "--dir", str(tmp_path / "bad")])


# --------------------------------------------------------------- check
def test_check_fails_on_a_bad_manifest(tmp_path: Path) -> None:
    bad = tmp_path / "bad"
    bad.mkdir()
    (bad / MANIFEST_NAME).write_text(json.dumps({"format": "astra-bot", "format_version": 1, "id": "X"}),
                                     encoding="utf-8")
    assert main(["check", str(bad)]) == 1


def test_check_fails_without_a_manifest(tmp_path: Path) -> None:
    empty = tmp_path / "empty"
    empty.mkdir()
    assert main(["check", str(empty)]) == 1


# ---------------------------------------------------------------- crop
def test_crop_writes_a_png_of_the_right_size(tmp_path: Path) -> None:
    image = gradient_image(320, 180)
    shot = tmp_path / "shot.png"
    ok, data = cv2.imencode(".png", image)
    assert ok
    shot.write_bytes(data.tobytes())
    out = tmp_path / "templates" / "btn.png"

    assert main(["crop", str(shot), "40", "30", "60", "50", "-o", str(out)]) == 0

    piece = cv2.imdecode(np.fromfile(str(out), dtype=np.uint8), cv2.IMREAD_COLOR)
    assert piece.shape == (50, 60, 3)
    assert np.array_equal(piece, image[30:80, 40:100])


# ---------------------------------------------------------------- pack
def test_pack_writes_the_astrabot_file(tmp_path: Path) -> None:
    folder = write_bot(tmp_path / "bot", BOT_CODE, bot_id="demo.packed", version="2.3.4")
    out = tmp_path / "dist"
    assert main(["pack", str(folder), "-o", str(out)]) == 0
    assert (out / "demo.packed-2.3.4.astrabot").is_file()


def test_pack_refuses_without_the_changelog_entry(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    folder = write_bot(tmp_path / "nochanges", BOT_CODE, bot_id="demo.nochanges", changelog=None)
    assert main(["pack", str(folder), "-o", str(tmp_path / "dist")]) == 1
    assert "нет записи для версии 1.0.0" in capsys.readouterr().out
    assert not (tmp_path / "dist").exists()


def test_check_asks_for_the_changelog_entry(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    folder = write_bot(tmp_path / "nochanges", BOT_CODE, bot_id="demo.nochanges", changelog=None)
    assert main(["check", str(folder)]) == 0, "без записи бота всё ещё можно запускать у себя"
    out = capsys.readouterr().out
    assert "нет записи для версии 1.0.0" in out and "ошибок 0, предупреждений 1" in out
    assert main(["check", str(folder), "--strict"]) == 1, "для каталога это ошибка"


def test_pack_refuses_a_broken_bot(tmp_path: Path) -> None:
    folder = tmp_path / "broken"
    folder.mkdir()
    (folder / MANIFEST_NAME).write_text(json.dumps({"format": "astra-bot", "format_version": 1}), encoding="utf-8")
    assert main(["pack", str(folder), "-o", str(tmp_path / "dist")]) == 1
