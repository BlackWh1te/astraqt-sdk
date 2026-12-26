"""Bot projects: the workspace, bot_create and the file tools (bot_files/read/write/edit/undo), P0-4."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from astra_bot import project
from astra_bot.manifest import MANIFEST_NAME
from astra_bot.mcp import McpServer
from astra_bot.mcp_errors import ToolError
from astra_bot.package import collect
from astra_bot.project import HISTORY_DIR, MAX_BYTES, BotProject
from conftest import call, error_of, text_of, workspace_dir, write_bot

BOT = """
from astra_bot import Bot, run


class B(Bot):
    def loop(self):
        return False


if __name__ == "__main__":
    run(B)
"""


@pytest.fixture
def bot(mcp_server: McpServer) -> Path:
    """A bot made the way a child would: bot_create in the workspace."""
    result = call(mcp_server, "bot_create", {"name": "Ежедневная награда", "game_package": "com.example.game"})
    assert result["isError"] is False, text_of(result)
    return Path(result["structuredContent"]["folder"])


# ------------------------------------------------------------------ module
def test_workspace_comes_from_the_environment() -> None:
    assert project.workspace() == workspace_dir()


def test_slugify_handles_russian_names() -> None:
    assert project.slugify("Ежедневная награда") == "ezhednevnaya-nagrada"
    assert project.slugify("Coin Farm!!") == "coin-farm"
    assert project.slugify("---") == ""


def test_author_id_is_always_usable(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("USERNAME", "Шухрат")
    assert project.author_id() == "shuhrat"
    monkeypatch.setenv("USERNAME", "???")
    assert project.author_id() == "me"


# ------------------------------------------------------------- bot_create
def test_bot_create_makes_a_bot_in_the_workspace(mcp_server: McpServer, bot: Path) -> None:
    assert bot.parent == workspace_dir()
    assert bot.name == "ezhednevnaya-nagrada"
    manifest = json.loads((bot / MANIFEST_NAME).read_text(encoding="utf-8"))
    assert manifest["id"].endswith(".ezhednevnaya-nagrada")
    assert manifest["game"]["packages"] == ["com.example.game"]
    assert "__BOT_ID__" not in (bot / "main.py").read_text(encoding="utf-8")
    assert call(mcp_server, "bot_check", {"id": manifest["id"]})["structuredContent"]["errors"] == 0


def test_bot_create_twice_takes_the_next_free_folder(mcp_server: McpServer, bot: Path) -> None:
    again = call(mcp_server, "bot_create", {"name": "Ежедневная награда"})
    assert Path(again["structuredContent"]["folder"]).name == "ezhednevnaya-nagrada-2"


def test_bot_create_without_a_game_drops_the_block(mcp_server: McpServer) -> None:
    result = call(mcp_server, "bot_create", {"name": "Tapper"})
    folder = Path(result["structuredContent"]["folder"])
    assert "game" not in json.loads((folder / MANIFEST_NAME).read_text(encoding="utf-8"))
    assert result["structuredContent"]["next"] == "phone_screenshot"


def test_bot_create_refuses_a_bad_game_package(mcp_server: McpServer) -> None:
    assert error_of(call(mcp_server, "bot_create", {"name": "x", "game_package": "not a package"}))["code"] \
        == "bad_params"


def test_bots_are_found_by_id_not_by_folder(mcp_server: McpServer, bot: Path) -> None:
    bot_id = BotProject(bot).manifest_id()
    listed = call(mcp_server, "bot_list")["structuredContent"]["bots"]
    assert [b["id"] for b in listed] == [bot_id]
    assert mcp_server.bot_folder(bot_id) == bot.resolve()


# -------------------------------------------------------------- bot_files
def test_bot_files_and_read(mcp_server: McpServer, bot: Path) -> None:
    files = call(mcp_server, "bot_files")["structuredContent"]["files"]
    assert {"main.py", MANIFEST_NAME, "README.md"} <= {f["path"] for f in files}
    assert all(f["kind"] in ("text", "image", "other") for f in files)

    read = call(mcp_server, "bot_read", {"path": "main.py"})
    assert read["isError"] is False
    assert "class MyBot" in text_of(read)
    assert read["structuredContent"]["lines_total"] > 10


def test_bot_read_can_take_a_slice(mcp_server: McpServer, bot: Path) -> None:
    result = call(mcp_server, "bot_read", {"path": "main.py", "offset": 0, "limit": 3})
    info = result["structuredContent"]
    assert info["lines"] == 3 and info["truncated"] is True
    assert len(text_of(result).splitlines()) == 4  # one head line + three lines of the file


def test_bot_read_returns_a_png_as_an_image(mcp_server: McpServer, bot: Path) -> None:
    call(mcp_server, "phone_screenshot")
    call(mcp_server, "cv_crop", {"x": 0.1, "y": 0.1, "w": 0.3, "h": 0.3, "name": "btn"})
    result = call(mcp_server, "bot_read", {"path": "templates/btn.png"})
    assert result["content"][0]["type"] == "image"
    assert result["structuredContent"]["kind"] == "image"


# ------------------------------------------------------- write/edit/undo
def test_bot_write_saves_history_and_undo_puts_it_back(mcp_server: McpServer, bot: Path) -> None:
    first = (bot / "main.py").read_text(encoding="utf-8")
    written = call(mcp_server, "bot_write", {"path": "main.py", "content": "print('v2')\n"})
    assert written["isError"] is False, text_of(written)
    assert written["structuredContent"]["created"] is False
    assert (bot / "main.py").read_text(encoding="utf-8") == "print('v2')\n"
    assert len(list((bot / HISTORY_DIR).iterdir())) == 1

    undone = call(mcp_server, "bot_undo", {})
    assert undone["structuredContent"]["path"] == "main.py"
    assert (bot / "main.py").read_text(encoding="utf-8") == first


def test_bot_undo_can_name_the_file(mcp_server: McpServer, bot: Path) -> None:
    call(mcp_server, "bot_write", {"path": "notes.txt", "content": "первая\n"})
    call(mcp_server, "bot_write", {"path": "notes.txt", "content": "вторая\n"})
    call(mcp_server, "bot_write", {"path": "main.py", "content": "print('последняя правка')\n"})

    undone = call(mcp_server, "bot_undo", {"path": "notes.txt"})
    assert undone["structuredContent"]["path"] == "notes.txt"
    assert (bot / "notes.txt").read_text(encoding="utf-8") == "первая\n"
    assert (bot / "main.py").read_text(encoding="utf-8") == "print('последняя правка')\n"


def test_history_keeps_only_the_last_fifty(bot: Path) -> None:
    project_obj = BotProject(bot)
    for i in range(55):
        project_obj.write("notes.txt", f"версия {i}\n")
    assert len(list((bot / HISTORY_DIR).iterdir())) == 50


def test_bot_edit_replaces_an_exact_piece(mcp_server: McpServer, bot: Path) -> None:
    call(mcp_server, "bot_write", {"path": "main.py", "content": "a = 1\nb = 2\n"})
    result = call(mcp_server, "bot_edit", {"path": "main.py", "old": "b = 2", "new": "b = 3"})
    assert result["isError"] is False, text_of(result)
    assert result["structuredContent"]["replaced"] == 1
    assert (bot / "main.py").read_text(encoding="utf-8") == "a = 1\nb = 3\n"


def test_bot_edit_says_when_the_piece_is_missing(mcp_server: McpServer, bot: Path) -> None:
    payload = error_of(call(mcp_server, "bot_edit", {"path": "main.py", "old": "нет такого", "new": "x"}))
    assert payload["code"] == "edit_not_found" and payload["next"] == "bot_read"


def test_bot_edit_says_when_the_piece_is_not_unique(mcp_server: McpServer, bot: Path) -> None:
    call(mcp_server, "bot_write", {"path": "main.py", "content": "x = 1\nx = 1\n"})
    payload = error_of(call(mcp_server, "bot_edit", {"path": "main.py", "old": "x = 1", "new": "x = 2"}))
    assert payload["code"] == "edit_not_unique"

    everywhere = call(mcp_server, "bot_edit", {"path": "main.py", "old": "x = 1", "new": "x = 2",
                                               "replace_all": True})
    assert everywhere["structuredContent"]["replaced"] == 2
    assert (bot / "main.py").read_text(encoding="utf-8") == "x = 2\nx = 2\n"


def test_undo_without_history_is_a_clear_error(mcp_server: McpServer, bot: Path) -> None:
    payload = error_of(call(mcp_server, "bot_undo", {}))
    assert payload["code"] == "bad_params" and "отменять" in payload["message"]


# ----------------------------------------------------------------- safety
@pytest.mark.parametrize("path", ["../secret.txt", "..\\secret.txt", "C:/Windows/system.ini", "/etc/passwd",
                                  ".astra-history/x.py", ".venv/lib/x.py", "sub/../../out.py"])
def test_paths_outside_the_bot_folder_are_refused(mcp_server: McpServer, bot: Path, path: str) -> None:
    payload = error_of(call(mcp_server, "bot_write", {"path": path, "content": "x"}))
    assert payload["code"] == "file_not_allowed", path
    assert not (bot.parent / "secret.txt").exists()


@pytest.mark.parametrize("path", ["bot.exe", "data.db", "script.sh", "noextension"])
def test_other_extensions_are_refused(mcp_server: McpServer, bot: Path, path: str) -> None:
    assert error_of(call(mcp_server, "bot_write", {"path": path, "content": "x"}))["code"] == "file_not_allowed"


def test_a_symlink_out_of_the_folder_is_refused(mcp_server: McpServer, bot: Path, tmp_path: Path) -> None:
    outside = tmp_path / "outside.py"
    outside.write_text("secret\n", encoding="utf-8")
    try:
        (bot / "link.py").symlink_to(outside)
    except (OSError, NotImplementedError):
        pytest.skip("this Windows account may not create symlinks")
    assert error_of(call(mcp_server, "bot_write", {"path": "link.py", "content": "x"}))["code"] == "file_not_allowed"
    assert outside.read_text(encoding="utf-8") == "secret\n"


def test_a_file_over_256_kb_is_refused(mcp_server: McpServer, bot: Path) -> None:
    payload = error_of(call(mcp_server, "bot_write", {"path": "big.txt", "content": "я" * MAX_BYTES}))
    assert payload["code"] == "file_not_allowed" and "256" in payload["hint"]


# --------------------------------------------------------------- warnings
def test_a_syntax_error_comes_back_as_a_warning(mcp_server: McpServer, bot: Path) -> None:
    result = call(mcp_server, "bot_write", {"path": "main.py", "content": "def loop(:\n    pass\n"})
    info = result["structuredContent"]
    assert result["isError"] is False
    assert info["syntax_error"]["line"] == 1
    assert "def loop(:" in info["syntax_error"]["text"]
    assert "синтаксическая ошибка" in info["warning"]
    assert "Внимание" in text_of(result)


def test_manifest_problems_come_back_after_writing_it(mcp_server: McpServer, bot: Path) -> None:
    broken = json.dumps({"format": "astra-bot", "format_version": 1, "id": "X"}, ensure_ascii=False)
    result = call(mcp_server, "bot_write", {"path": MANIFEST_NAME, "content": broken})
    problems = result["structuredContent"]["problems"]
    assert problems and any("id" in p for p in problems)


def test_a_good_manifest_has_no_problems(mcp_server: McpServer, bot: Path) -> None:
    text = (bot / MANIFEST_NAME).read_text(encoding="utf-8")
    result = call(mcp_server, "bot_write", {"path": MANIFEST_NAME, "content": text})
    assert not result["structuredContent"].get("problems")


# -------------------------------------------------------------- packaging
def test_history_does_not_go_into_the_package(bot: Path) -> None:
    BotProject(bot).write("main.py", "print('v2')\n")
    assert (bot / HISTORY_DIR).is_dir()
    assert not [rel for rel, _ in collect(bot) if rel.startswith(HISTORY_DIR)]


# ---------------------------------------------------------------- lookup
def test_find_tells_which_bots_exist(tmp_path: Path) -> None:
    write_bot(tmp_path / "one", BOT, bot_id="demo.one")
    with pytest.raises(ToolError) as exc:
        project.find("demo.two", [tmp_path])
    assert exc.value.code == "bot_not_found" and "demo.one" in exc.value.message
    assert project.find("demo.one", [tmp_path]).name == "one"
