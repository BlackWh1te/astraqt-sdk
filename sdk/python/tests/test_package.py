"""astra_bot.package: building a .astrabot (what goes in), signing it and verifying it after a tamper."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any
import zipfile

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
import pytest

from astra_bot import package as pkg
from conftest import write_bot

CODE = """
from astra_bot import Bot, run


class B(Bot):
    def loop(self):
        return False


if __name__ == "__main__":
    run(B)
"""


def public_hex(key: Ed25519PrivateKey) -> str:
    return key.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw).hex()


@pytest.fixture
def bot(tmp_path: Path) -> Path:
    folder = write_bot(tmp_path / "bot", CODE, bot_id="test.packbot")
    (folder / "README.md").write_text("# bot\n", encoding="utf-8")
    (folder / "templates").mkdir()
    (folder / "templates" / "t.png").write_bytes(b"\x89PNG\r\n\x1a\n")
    (folder / "__pycache__").mkdir()
    (folder / "__pycache__" / "main.cpython-314.pyc").write_bytes(b"cached")
    (folder / ".git").mkdir()
    (folder / ".git" / "config").write_text("[core]\n", encoding="utf-8")
    (folder / "debug.log").write_text("noise\n", encoding="utf-8")
    (folder / "shots").mkdir()
    (folder / "shots" / "shot.png").write_bytes(b"shot")
    (folder / ".astraignore").write_text("# ignore\n*.log\nshots\n", encoding="utf-8")
    return folder


@pytest.fixture
def built(bot: Path, tmp_path: Path) -> Path:
    return pkg.pack(bot, tmp_path / "dist")


def listed(package: Path) -> set[str]:
    return {f["path"] for f in pkg.read_index(package)["files"]}


# ------------------------------------------------------------------ pack
def test_pack_names_the_file_after_id_and_version(built: Path) -> None:
    assert built.name == "test.packbot-1.0.0.astrabot"
    assert built.is_file()


def test_pack_excludes_junk(built: Path) -> None:
    paths = listed(built)
    assert {"astra-bot.json", "main.py", "README.md", "templates/t.png", ".astraignore"} <= paths
    assert not any(p.startswith("__pycache__") for p in paths)
    assert not any(p.startswith(".git") and p != ".gitignore" for p in paths)
    assert "debug.log" not in paths                      # .astraignore: *.log
    assert "shots/shot.png" not in paths                 # .astraignore: shots
    with zipfile.ZipFile(built) as z:
        names = set(z.namelist())
    assert names == paths | {pkg.PACKAGE_FILE}


def test_pack_excludes_logs_databases_and_screenshots(bot: Path, tmp_path: Path) -> None:
    """То же, что не пускает в закрытую сборку closed_files(): журналы, базы, node_modules, снимки."""
    for name, data in (("logs/run.log", b"noise"), ("state.sqlite", b"db"), ("cache.db", b"db"),
                       ("node_modules/left-pad/index.js", b"js"), ("screenshots/menu.png", b"shot"),
                       ("notes.log", b"noise")):
        path = bot / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    paths = listed(pkg.pack(bot, tmp_path / "dist2"))
    assert {"astra-bot.json", "main.py", "templates/t.png"} <= paths
    for dropped in ("logs/run.log", "state.sqlite", "cache.db", "node_modules/left-pad/index.js",
                    "screenshots/menu.png", "notes.log"):
        assert dropped not in paths, dropped


def test_a_file_the_manifest_points_at_is_never_dropped_silently(tmp_path: Path) -> None:
    folder = write_bot(tmp_path / "iconbot", CODE, bot_id="test.iconbot",
                       icon="screenshots/icon.png", modes=[{"id": "farm", "title": "Фарм"}])
    (folder / "screenshots").mkdir()
    (folder / "screenshots" / "icon.png").write_bytes(b"\x89PNG\r\n\x1a\n")
    with pytest.raises(ValueError, match="screenshots/icon.png"):
        pkg.pack(folder, tmp_path / "dist")
    (folder / "icon.png").write_bytes(b"\x89PNG\r\n\x1a\n")
    (folder / "astra-bot.json").write_text(
        (folder / "astra-bot.json").read_text(encoding="utf-8").replace("screenshots/icon.png", "icon.png"),
        encoding="utf-8")
    assert "icon.png" in listed(pkg.pack(folder, tmp_path / "dist"))


def test_index_lists_sha256(built: Path, bot: Path) -> None:
    index = pkg.read_index(built)
    assert index["bot"] == "test.packbot"
    assert index["bot_version"] == "1.0.0"
    assert index["entry"] == {"python": "main.py"}
    by_path = {f["path"]: f for f in index["files"]}
    entry = by_path["main.py"]
    assert entry["sha256"] == pkg.sha256_file(bot / "main.py")
    assert entry["size"] == (bot / "main.py").stat().st_size
    assert all(len(f["sha256"]) == 64 for f in index["files"])


# ----------------------------------------------- the card and the history
CARD = {"title": "Pack bot", "summary": "Пример для проверки", "game": "Любая игра",
        "description": {"ru": "Описание", "en": "Description"}, "changes": {"ru": "старый текст"}}


def write_card(folder: Path, card: Any = CARD) -> Path:
    path = folder / "card" / "card.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(card, ensure_ascii=False), encoding="utf-8")
    return path


def card_of(package: Path) -> tuple[dict, bytes]:
    with zipfile.ZipFile(package) as z:
        data = z.read("card/card.json")
    return json.loads(data), data


def test_the_card_in_the_package_gets_what_changed(bot: Path, tmp_path: Path) -> None:
    path = write_card(bot)
    before = path.read_bytes()
    built = pkg.pack(bot, tmp_path / "dist")
    card, data = card_of(built)
    assert path.read_bytes() == before, "файл автора пакет не трогает"
    assert card["title"] == CARD["title"] and card["description"] == CARD["description"]
    assert card["summary"] == CARD["summary"] and card["game"] == CARD["game"]
    assert card["changes"] == {"ru": "Первая версия", "en": "First version"}
    assert card["history"] == [{"version": "1.0.0", "date": "2026-12-26",
                                "changes": {"ru": ["Первая версия"], "en": ["First version"]}}]
    listed = {f["path"]: f for f in pkg.read_index(built)["files"]}["card/card.json"]
    assert listed["size"] == len(data), "индекс описывает записанные байты"
    assert listed["sha256"] == hashlib.sha256(data).hexdigest()
    assert listed["sha256"] != pkg.sha256_file(path)
    assert pkg.verify(built, {})[1] == ["package is not signed by Astra"], "хэши сходятся"


def test_the_history_stops_at_the_packed_version(tmp_path: Path) -> None:
    folder = write_bot(tmp_path / "hist", CODE, bot_id="test.hist", version="1.1.0", changelog=[
        {"version": "1.2.0", "ru": ["Ещё не вышло"], "en": ["Not out yet"]},
        {"version": "1.1.0", "date": "2026-12-20", "ru": ["Второе", "И ещё одно"], "en": ["Second", "And one more"]},
        {"version": "1.0.0", "date": "2026-12-01", "ru": ["Первое"], "en": ["First"]}])
    write_card(folder)
    card, _ = card_of(pkg.pack(folder, tmp_path / "dist"))
    assert [h["version"] for h in card["history"]] == ["1.1.0", "1.0.0"], "новая версия первой, будущей нет"
    assert card["history"][1]["date"] == "2026-12-01"
    assert card["changes"] == {"ru": "Второе\nИ ещё одно", "en": "Second\nAnd one more"}


def test_without_a_card_nothing_is_added(built: Path) -> None:
    assert not any(f["path"].startswith("card/") for f in pkg.read_index(built)["files"])


def test_a_card_that_is_not_a_json_object_is_refused(bot: Path, tmp_path: Path) -> None:
    write_card(bot, ["не объект"])
    with pytest.raises(ValueError, match="card/card.json"):
        pkg.pack(bot, tmp_path / "dist")


@pytest.mark.parametrize("changelog", [
    None,
    [{"version": "0.9.0", "ru": ["Старое"], "en": ["Old"]}],
    [{"version": "1.0.0", "ru": ["Только по-русски"]}],
])
def test_pack_refuses_without_the_entry_of_this_version(tmp_path: Path, changelog: Any) -> None:
    folder = write_bot(tmp_path / "nochanges", CODE, bot_id="test.nochanges", changelog=changelog)
    with pytest.raises(ValueError, match="changelog"):
        pkg.pack(folder, tmp_path / "dist")
    assert not (tmp_path / "dist").exists()


# ------------------------------------------------------- sign and verify
def test_sign_then_verify(built: Path) -> None:
    key = Ed25519PrivateKey.generate()
    pkg.sign(built, key)
    ok, problems = pkg.verify(built, {"astra-publisher-1": public_hex(key)})
    assert problems == []
    assert ok is True


def test_unsigned_package_is_not_ok(built: Path) -> None:
    key = Ed25519PrivateKey.generate()
    ok, problems = pkg.verify(built, {"astra-publisher-1": public_hex(key)})
    assert ok is False
    assert any("not signed" in p for p in problems)


def test_unknown_signing_key(built: Path) -> None:
    pkg.sign(built, Ed25519PrivateKey.generate())
    ok, problems = pkg.verify(built, {"someone-else": public_hex(Ed25519PrivateKey.generate())})
    assert ok is False
    assert any("unknown signing key" in p for p in problems)


def test_tampered_file_is_detected(built: Path, tmp_path: Path) -> None:
    key = Ed25519PrivateKey.generate()
    pkg.sign(built, key)
    tampered = tmp_path / "tampered.astrabot"
    with zipfile.ZipFile(built) as src, zipfile.ZipFile(tampered, "w") as dst:
        for name in src.namelist():
            data = src.read(name)
            if name == "main.py":
                data = data + b"\n# evil\n"
            dst.writestr(name, data)
    ok, problems = pkg.verify(tampered, {"astra-publisher-1": public_hex(key)})
    assert ok is False
    assert any("main.py" in p and "changed after signing" in p for p in problems)


def test_signing_twice_is_refused(built: Path) -> None:
    pkg.sign(built, Ed25519PrivateKey.generate())
    with pytest.raises(ValueError):
        pkg.sign(built, Ed25519PrivateKey.generate())


# ------------------------------------------------------ closed builds for the catalog
def closed_build(tmp_path, **files):
    from conftest import base_manifest
    import json
    folder = tmp_path / "closed"
    (folder / "_internal/certifi").mkdir(parents=True)
    (folder / "astra-bot.json").write_text(json.dumps(base_manifest(entry={"exe": "bot.exe"})), encoding="utf-8")
    (folder / "bot.exe").write_bytes(b"MZ")
    (folder / "_internal/certifi/cacert.pem").write_text("-----BEGIN CERTIFICATE-----")
    for name, data in files.items():
        (folder / name.replace("__", "/")).parent.mkdir(parents=True, exist_ok=True)
        (folder / name.replace("__", "/")).write_bytes(data)
    return folder


def test_closed_build_keeps_every_file(tmp_path):
    from astra_bot.package import pack, read_index
    index = read_index(pack(closed_build(tmp_path), tmp_path, closed=True))
    assert {f["path"] for f in index["files"]} == {"astra-bot.json", "bot.exe", "_internal/certifi/cacert.pem"}


@pytest.mark.parametrize("name, data", [("main.py", b""), ("logs__a.log", b""), ("x.key", b""), ("_internal__my.pem", b"-----BEGIN PRIVATE KEY-----")])
def test_closed_build_with_a_wrong_file(tmp_path, name, data):
    from astra_bot.package import pack
    with pytest.raises(ValueError, match="closed build"):
        pack(closed_build(tmp_path, **{name: data}), tmp_path, closed=True)


def test_a_closed_build_gets_the_history_too(tmp_path: Path) -> None:
    folder = closed_build(tmp_path)
    path = write_card(folder)
    before = path.read_bytes()
    card, data = card_of(pkg.pack(folder, tmp_path / "dist", closed=True))
    assert path.read_bytes() == before
    assert card["changes"] == {"ru": "Первая версия", "en": "First version"}
    assert [h["version"] for h in card["history"]] == ["1.0.0"]
