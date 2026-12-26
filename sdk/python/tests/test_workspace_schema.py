"""Манифест SDK 1.3.0: icon, cover, min_host, screen.max_fps, новые поля настроек, i18n и блок `workspace`."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import cv2
import numpy as np
import pytest

from astra_bot import manifest as m
from astra_bot import workspace_schema as ws
from conftest import base_manifest, gradient_image

REPO = Path(__file__).resolve().parents[3]
EXAMPLES = REPO / "examples"


@pytest.fixture
def folder(tmp_path: Path) -> Path:
    bot = tmp_path / "bot"
    (bot / "assets").mkdir(parents=True)
    (bot / "main.py").write_text("# entry\n", encoding="utf-8")
    png(bot / "assets" / "icon.png")
    return bot


def png(path: Path, width: int = 64, height: int = 64) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    ok, data = cv2.imencode(".png", gradient_image(width, height))
    assert ok
    path.write_bytes(data.tobytes())
    return path


def heroes(folder: Path, name: str = "data/heroes.json", items: Any = None) -> str:
    path = folder / name
    if items is None and path.exists():
        return name                       # тест уже положил свой файл: не затирать его
    path.parent.mkdir(parents=True, exist_ok=True)
    rows = items if items is not None else [
        {"id": "ember", "name": "Эмбер", "values": {"class": "mage", "level": 7}},
        {"id": "frost", "name": "Фрост", "values": {"class": "tank"}}]
    path.write_text(json.dumps({"version": 1, "items": rows}, ensure_ascii=False), encoding="utf-8")
    return name


def check(folder: Path, **extra: Any) -> tuple[m.Manifest | None, list[str], list[str]]:
    return m.validate(base_manifest(**extra), folder)


def joined(items: list[str]) -> str:
    return " | ".join(items)


def space(folder: Path, **extra: Any) -> dict[str, Any]:
    data: dict[str, Any] = {
        "version": 1,
        "collections": [{"id": "heroes", "title": "Герои", "singular": "герой", "source": heroes(folder),
                         "fields": [{"key": "level", "label": "Уровень", "type": "int", "role": "level"},
                                    {"key": "class", "label": "Класс", "type": "choice", "filter": True,
                                     "options": [{"value": "tank", "label": "Защитник"},
                                                 {"value": "mage", "label": "Маг"}]}]}],
        "profiles": [{"id": "calm", "title": "Спокойный", "sub": "Держит дистанцию"}],
        "series": {"collection": "heroes", "goals": ["matches", "wins"]},
        "actions": [{"id": "scan_heroes", "title": "Прочитать героев", "tab": "heroes", "items": True}],
    }
    data.update(extra)
    return data


# ------------------------------------------------------------------- valid
def test_a_full_workspace_parses(folder: Path) -> None:
    manifest, problems, warnings = check(folder, workspace=space(folder), icon="assets/icon.png",
                                         min_host="1.5.0", screen={"max_fps": 15})
    assert problems == [] and warnings == []
    assert manifest is not None and manifest.workspace is not None
    w = manifest.workspace
    assert w.version == 1
    assert manifest.max_fps == 15
    assert manifest.icon == "assets/icon.png"
    assert manifest.min_host == "1.5.0"
    collection = w.collection("heroes")
    assert collection is not None and collection.singular == "герой"
    assert [i.id for i in collection.items] == ["ember", "frost"]
    assert collection.item("ember").values == {"class": "mage", "level": 7}
    assert collection.column("class").filter is True
    assert [p.id for p in w.profiles] == ["calm"]
    assert w.series is not None and w.series.goals == ["matches", "wins"]
    assert w.action("scan_heroes").items is True
    assert w.action("scan_heroes").tab == "heroes"


def test_default_max_fps_is_four(folder: Path) -> None:
    manifest, problems, _ = check(folder)
    assert problems == [] and manifest is not None
    assert manifest.max_fps == m.DEFAULT_MAX_FPS == 4


def test_images_and_translations(folder: Path) -> None:
    png(folder / "assets" / "cover.png", 200, 100)
    png(folder / "assets" / "duel.png")
    manifest, problems, warnings = check(
        folder, icon="assets/icon.png", cover="assets/cover.png",
        modes=[{"id": "duel", "title": "Дуэль", "image": "assets/duel.png"}],
        workspace=space(folder, images=[{"id": "mode.duel", "kind": "badge", "title": "Дуэль",
                                         "file": "assets/duel.png"}]),
        i18n={"en": {"Дуэль": "Duel"}})
    assert problems == [] and warnings == []
    assert manifest is not None
    assert manifest.cover == "assets/cover.png"
    assert manifest.modes[0].image == "assets/duel.png"
    assert manifest.workspace.image("mode.duel") == "assets/duel.png"
    assert manifest.translate("Дуэль", "en") == "Duel"
    assert manifest.translate("Осада", "en") == "Осада"
    assert manifest.translate("Дуэль", "de") == "Duel"  # немецкого нет — показывается английский
    assert manifest.translate("Осада", "de") == "Осада"
    assert manifest.translate("Дуэль", "ru") == "Дуэль"


# ---------------------------------------------------------------- pictures
def test_a_missing_picture_is_only_a_warning(folder: Path) -> None:
    manifest, problems, warnings = check(folder, icon="assets/nope.png")
    assert problems == []
    assert manifest is not None and manifest.icon == "assets/nope.png"
    assert "нет файла assets/nope.png" in joined(warnings)


def test_a_broken_picture_is_only_a_warning(folder: Path) -> None:
    (folder / "assets" / "broken.png").write_bytes(b"not a picture at all")
    manifest, problems, warnings = check(folder, cover="assets/broken.png")
    assert problems == []
    assert manifest is not None
    assert "не похож на PNG" in joined(warnings)


def test_a_tiny_picture_is_only_a_warning(folder: Path) -> None:
    png(folder / "assets" / "small.png", 8, 8)
    manifest, problems, warnings = check(folder, icon="assets/small.png")
    assert problems == [] and manifest is not None
    assert "8×8" in joined(warnings)


@pytest.mark.parametrize("path", ["../outside.png", "/etc/icon.png", "C:/Windows/icon.png",
                                  "assets/../../outside.png"])
def test_a_path_outside_the_bot_folder_is_a_problem(folder: Path, path: str) -> None:
    manifest, problems, _ = check(folder, icon=path)
    assert manifest is None
    assert "папки бота" in joined(problems)


def test_a_symlink_out_of_the_bot_folder_is_a_problem(folder: Path, tmp_path: Path) -> None:
    outside = png(tmp_path / "outside" / "icon.png")
    link = folder / "assets" / "link.png"
    try:
        link.symlink_to(outside)
    except (OSError, NotImplementedError):
        pytest.skip("ссылки на этой системе недоступны")
    manifest, problems, _ = check(folder, icon="assets/link.png")
    assert manifest is None
    assert "за пределы папки бота" in joined(problems)


# ------------------------------------------------------------- collections
def test_a_missing_collection_file_is_a_problem(folder: Path) -> None:
    data = space(folder)
    data["collections"][0]["source"] = "data/nope.json"
    manifest, problems, _ = check(folder, workspace=data)
    assert manifest is None
    assert "нет файла data/nope.json" in joined(problems)


def test_a_broken_collection_file_is_a_problem(folder: Path) -> None:
    (folder / "data").mkdir(exist_ok=True)
    (folder / "data" / "heroes.json").write_text("{not json", encoding="utf-8")
    manifest, problems, _ = check(folder, workspace=space(folder))
    assert manifest is None
    assert "не читается" in joined(problems)


def test_a_duplicate_item_id_is_a_problem(folder: Path) -> None:
    heroes(folder, items=[{"id": "ember", "name": "A"}, {"id": "ember", "name": "B"}])
    manifest, problems, _ = check(folder, workspace=space(folder))
    assert manifest is None
    assert "«ember» повторяется" in joined(problems)


def test_a_bad_item_id_is_a_problem(folder: Path) -> None:
    heroes(folder, items=[{"id": "Ember!", "name": "A"}])
    manifest, problems, _ = check(folder, workspace=space(folder))
    assert manifest is None
    assert "«id»" in joined(problems)


def test_duplicate_ids_are_problems(folder: Path) -> None:
    data = space(folder, images=[{"id": "mode.duel", "file": "assets/icon.png"},
                                 {"id": "mode.duel", "file": "assets/icon.png"}])
    data["collections"].append(dict(data["collections"][0]))
    data["profiles"].append({"id": "calm", "title": "Ещё раз"})
    data["actions"].append({"id": "scan_heroes", "title": "Ещё раз"})
    manifest, problems, _ = check(folder, workspace=data)
    assert manifest is None
    text = joined(problems)
    assert "коллекция «heroes» повторяется" in text
    assert "картинка «mode.duel» повторяется" in text
    assert "профиль «calm» повторяется" in text
    assert "действие «scan_heroes» повторяется" in text


def test_series_needs_a_collection_that_exists(folder: Path) -> None:
    manifest, problems, _ = check(folder, workspace=space(folder, series={"collection": "cards"}))
    assert manifest is None
    assert "нет коллекции «cards»" in joined(problems)


def test_an_unknown_goal_is_a_problem(folder: Path) -> None:
    manifest, problems, _ = check(folder, workspace=space(folder, series={"goals": ["matches", "money"]}))
    assert manifest is None
    assert "не цель" in joined(problems)


# ----------------------------------------------------------------- version
def test_a_newer_workspace_version_is_a_problem(folder: Path) -> None:
    manifest, problems, _ = check(folder, workspace=space(folder, version=2))
    assert manifest is None
    assert "версии 1" in joined(problems)


def test_an_unknown_field_inside_the_workspace_is_a_warning(folder: Path) -> None:
    data = space(folder, nonsense=True)
    data["collections"][0]["extra"] = 1
    manifest, problems, warnings = check(folder, workspace=data)
    assert problems == []
    assert manifest is not None
    assert "неизвестное поле «nonsense»" in joined(warnings)
    assert "неизвестное поле «extra»" in joined(warnings)


def test_a_bad_min_host_is_a_problem(folder: Path) -> None:
    manifest, problems, _ = check(folder, min_host="1.5")
    assert manifest is None
    assert "«min_host»" in joined(problems)


@pytest.mark.parametrize("fps", [0, 31, 2.5, True])
def test_max_fps_out_of_range_is_a_problem(folder: Path, fps: Any) -> None:
    manifest, problems, _ = check(folder, screen={"max_fps": fps})
    assert manifest is None
    assert "«screen.max_fps»" in joined(problems)


# ---------------------------------------------------------------- settings
def setting(key: str, **extra: Any) -> dict[str, Any]:
    return dict({"key": key, "type": "int", "label": key, "default": 1, "min": 0, "max": 10}, **extra)


def test_the_new_setting_fields(folder: Path) -> None:
    manifest, problems, warnings = check(folder, settings=[
        setting("range", group="Бой", unit="%", step=5, scopes=["hero"], restart=True),
        {"key": "smart", "type": "bool", "label": "Умная атака", "default": True, "group": "Бой"},
        {"key": "style", "type": "choice", "label": "Стиль", "default": "hold", "depends_on": {"smart": True},
         "options": [{"value": "tap", "label": "Касания", "image": "assets/icon.png"},
                     {"value": "hold", "label": "Удержание"}]},
        {"key": "key", "type": "text", "label": "Ключ", "default": "", "secret": True},
    ])
    assert problems == [] and warnings == []
    assert manifest is not None
    s = manifest.setting("range")
    assert (s.group, s.unit, s.step, s.scopes, s.restart) == ("Бой", "%", 5, ["hero"], True)
    assert manifest.setting("style").depends_on == {"smart": True}
    assert manifest.setting("style").options[0]["image"] == "assets/icon.png"
    assert manifest.setting("key").secret is True


def test_depends_on_must_name_an_existing_setting(folder: Path) -> None:
    manifest, problems, _ = check(folder, settings=[setting("a", depends_on={"nope": 1})])
    assert manifest is None
    assert "несуществующую настройку «nope»" in joined(problems)


def test_secret_is_only_for_text(folder: Path) -> None:
    manifest, problems, _ = check(folder, settings=[setting("a", secret=True)])
    assert manifest is None
    assert "«secret» бывает только" in joined(problems)


def test_an_unknown_scope_is_a_problem(folder: Path) -> None:
    manifest, problems, _ = check(folder, settings=[setting("a", scopes=["planet"])])
    assert manifest is None
    assert "«scopes»" in joined(problems)


def test_up_to_a_hundred_and_twenty_settings(folder: Path) -> None:
    many = [setting(f"k{i}") for i in range(m.MAX_SETTINGS)]
    manifest, problems, warnings = check(folder, settings=many, min_host="1.5.0")
    assert problems == [] and warnings == []
    assert manifest is not None and len(manifest.settings) == m.MAX_SETTINGS
    manifest, problems, _ = check(folder, settings=many + [setting("one_more")], min_host="1.5.0")
    assert manifest is None
    assert f"не больше {m.MAX_SETTINGS} настроек" in joined(problems)


def test_more_than_forty_settings_without_min_host_warn(folder: Path) -> None:
    many = [setting(f"k{i}") for i in range(m.OLD_MAX_SETTINGS + 1)]
    manifest, problems, warnings = check(folder, settings=many)
    assert problems == [] and manifest is not None
    assert "min_host" in joined(warnings)
    _, _, quiet = check(folder, settings=many, min_host="1.5.0")
    assert quiet == []
    _, _, old = check(folder, settings=many, min_host="1.4.9")
    assert "min_host" in joined(old)


def test_an_unknown_language_is_a_problem(folder: Path) -> None:
    manifest, problems, _ = check(folder, i18n={"fr": {"Герои": "Héros"}})
    assert manifest is None
    assert "fr" in joined(problems)


def test_the_schema_key_is_allowed(folder: Path) -> None:
    data = base_manifest()
    data["$schema"] = "https://astraqt.tech/schemas/astra-bot.schema.json"
    manifest, problems, warnings = m.validate(data, folder)
    assert problems == [] and warnings == [] and manifest is not None


# -------------------------------------------------------------- the schema
def test_the_json_schema_ships_with_the_manifest_rules() -> None:
    path = REPO / "docs" / "astra-bot.schema.json"
    if not path.is_file():
        pytest.skip("репозиторий рядом с пакетом отсутствует")
    schema = json.loads(path.read_text(encoding="utf-8"))
    assert schema["$schema"] == "https://json-schema.org/draft/2020-12/schema"
    assert set(schema["required"]) == {"format", "format_version", "id", "name", "version", "author", "entry"}
    properties = schema["properties"]
    for key in ("icon", "cover", "min_host", "workspace", "i18n", "settings", "screen"):
        assert key in properties, key
    assert properties["settings"]["maxItems"] == m.MAX_SETTINGS
    assert properties["screen"]["properties"]["max_fps"]["maximum"] == m.MAX_FPS
    assert schema["$defs"]["workspace"]["properties"]["collections"]["maxItems"] == ws.MAX_COLLECTIONS
    assert schema["$defs"]["goalType"]["enum"] == list(ws.GOAL_TYPES)
    assert set(properties) <= m.KNOWN_TOP_LEVEL, "схема не должна знать полей, которых не знает SDK"


# ---------------------------------------------------------------- old bots
@pytest.mark.parametrize("name", ["hello-tapper", "button-clicker", "panel-demo", "plan-demo"])
def test_the_old_examples_still_pass_without_a_word(name: str) -> None:
    if not EXAMPLES.is_dir():
        pytest.skip("репозиторий рядом с пакетом отсутствует")
    manifest, problems, warnings = m.read(EXAMPLES / name)
    assert problems == [] and warnings == []
    assert manifest is not None
    assert manifest.workspace is None
    assert manifest.icon == "" and manifest.cover == "" and manifest.min_host == ""
    assert manifest.max_fps == m.DEFAULT_MAX_FPS


def test_the_workspace_example_passes() -> None:
    if not (EXAMPLES / "workspace-demo").is_dir():
        pytest.skip("пример рабочего места отсутствует")
    manifest, problems, warnings = m.read(EXAMPLES / "workspace-demo")
    assert problems == [] and warnings == []
    assert manifest is not None and manifest.workspace is not None
    assert manifest.min_host == "1.5.0" and manifest.max_fps == 15
    assert [p.id for p in manifest.workspace.profiles] == ["calm", "bold"]
    assert len(manifest.workspace.collection("heroes").items) == 12
    assert manifest.workspace.demo == "demo/scene.json"


# ------------------------------------------------------------ image headers
def test_image_size_reads_png_jpeg_and_webp() -> None:
    image = gradient_image(40, 24)
    for suffix in (".png", ".jpg", ".webp"):
        ok, data = cv2.imencode(suffix, image)
        if not ok:
            continue
        assert ws.image_size(data.tobytes()) == (40, 24), suffix
    assert ws.image_size(b"") is None
    assert ws.image_size(np.zeros(32, dtype=np.uint8).tobytes()) is None
