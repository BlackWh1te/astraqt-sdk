"""Manifest validation and settings coercion: astra_bot.manifest.validate / read / Manifest.coerce_settings."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from astra_bot import manifest as m
from conftest import base_manifest


@pytest.fixture
def folder(tmp_path: Path) -> Path:
    """A bot folder whose entry file exists, so only the manifest under test is at fault."""
    bot = tmp_path / "bot"
    bot.mkdir()
    (bot / "main.py").write_text("# entry\n", encoding="utf-8")
    return bot


def check(folder: Path, **extra: Any) -> tuple[m.Manifest | None, list[str], list[str]]:
    return m.validate(base_manifest(**extra), folder)


def joined(problems: list[str]) -> str:
    return " | ".join(problems)


# ------------------------------------------------------------------ valid
def test_valid_minimal_manifest(folder: Path) -> None:
    manifest, problems, warnings = check(folder)
    assert problems == []
    assert warnings == []
    assert manifest is not None
    assert manifest.id == "test.bot"
    assert manifest.version == "1.0.0"
    assert manifest.entry_kind == "python"
    assert manifest.entry == "main.py"
    assert manifest.entry_path == folder / "main.py"
    assert manifest.permissions == []
    assert manifest.settings == []
    assert manifest.defaults() == {}


def test_read_reads_the_file(folder: Path) -> None:
    (folder / m.MANIFEST_NAME).write_text(json.dumps(base_manifest()), encoding="utf-8")
    manifest, problems, warnings = m.read(folder)
    assert problems == []
    assert manifest is not None and manifest.id == "test.bot"


def test_read_without_manifest(tmp_path: Path) -> None:
    manifest, problems, _ = m.read(tmp_path / "nope")
    assert manifest is None
    assert m.MANIFEST_NAME in joined(problems)


# --------------------------------------------------------------- problems
def test_bad_id(folder: Path) -> None:
    manifest, problems, _ = check(folder, id="Ab")
    assert manifest is None
    assert "«id»" in joined(problems)


def test_bad_version(folder: Path) -> None:
    manifest, problems, _ = check(folder, version="1.0")
    assert manifest is None
    assert "«version»" in joined(problems)


def test_missing_entry_file(tmp_path: Path) -> None:
    empty = tmp_path / "empty"
    empty.mkdir()
    manifest, problems, _ = m.validate(base_manifest(), empty)
    assert manifest is None
    assert "нет файла main.py" in joined(problems)


def test_entry_outside_the_folder(folder: Path) -> None:
    manifest, problems, _ = check(folder, entry={"python": "../x.py"})
    assert manifest is None
    assert "внутри папки бота" in joined(problems)


def test_unknown_permission(folder: Path) -> None:
    manifest, problems, _ = check(folder, permissions=["adb", "telepathy"])
    assert manifest is None
    assert "неизвестное разрешение" in joined(problems)


def test_setting_default_of_wrong_type(folder: Path) -> None:
    manifest, problems, _ = check(folder, settings=[
        {"key": "rounds", "type": "int", "label": "N", "default": "many"}])
    assert manifest is None
    assert "«default» не подходит к типу int" in joined(problems)


def test_choice_without_options(folder: Path) -> None:
    manifest, problems, _ = check(folder, settings=[
        {"key": "speed", "type": "choice", "label": "Speed", "default": "fast"}])
    assert manifest is None
    assert "«options»" in joined(problems)


def test_duplicate_setting_keys(folder: Path) -> None:
    manifest, problems, _ = check(folder, settings=[
        {"key": "rounds", "type": "int", "label": "A", "default": 1},
        {"key": "rounds", "type": "int", "label": "B", "default": 2}])
    assert manifest is None
    assert "повторяется" in joined(problems)


def test_require_foreground_without_packages(folder: Path) -> None:
    manifest, problems, _ = check(folder, game={"title": "Game", "require_foreground": True})
    assert manifest is None
    assert "«game.require_foreground» требует «game.packages»" in joined(problems)


def test_bad_package_name(folder: Path) -> None:
    manifest, problems, _ = check(folder, game={"packages": ["com.ok.game", "not a package"]})
    assert manifest is None
    assert "не похож на пакет Android" in joined(problems)


def test_a_choice_option_of_the_wrong_shape_is_explained(folder: Path) -> None:
    """Вариант-объект раньше ронял проверку (unhashable): значение — только строка, число или true/false."""
    for bad in ({"value": {"id": "a"}, "label": "A"}, {"value": [1, 2], "label": "A"}, {"value": None}):
        manifest, problems, _ = check(folder, settings=[
            {"key": "hero", "type": "choice", "label": "Герой", "default": "a",
             "options": [bad, {"value": "a", "label": "A"}]}])
        assert manifest is None
        assert "«value» варианта" in joined(problems), problems
    manifest, problems, _ = check(folder, settings=[
        {"key": "hero", "type": "choice", "label": "Герой", "default": True,
         "options": [{"value": True, "label": "Да"}, {"value": False, "label": "Нет"}]}])
    assert problems == [] and manifest is not None, "строки, числа и булевы остаются вариантами"


def test_a_screen_needs_both_base_sizes_or_none(folder: Path) -> None:
    for screen in ({"base_width": 1600}, {"base_height": 900}, {"base_width": 1600, "base_height": 0}):
        manifest, problems, _ = check(folder, screen=screen)
        assert manifest is None
        assert "задают вместе" in joined(problems), problems
    manifest, problems, _ = check(folder, screen={"base_width": 1600, "base_height": 900})
    assert problems == [] and manifest is not None and manifest.base_width == 1600
    manifest, problems, _ = check(folder, screen={"orientation": "landscape"})
    assert problems == [] and manifest is not None and manifest.base_width == 0


def test_a_step_of_zero_is_a_problem(folder: Path) -> None:
    for step in (0, -1, -0.5):
        manifest, problems, _ = check(folder, settings=[
            {"key": "pause", "type": "float", "label": "Пауза", "default": 1.0, "step": step}])
        assert manifest is None
        assert "«step» больше нуля" in joined(problems), problems
    manifest, problems, _ = check(folder, settings=[
        {"key": "pause", "type": "float", "label": "Пауза", "default": 1.0, "step": 0.1}])
    assert problems == [] and manifest is not None and manifest.settings[0].step == 0.1


def test_a_repeated_status_field_is_only_a_warning(folder: Path) -> None:
    """Такие боты уже ходят у пользователей: Astra Qt их принимает, второе поле просто не показывает."""
    manifest, problems, warnings = check(folder, status_fields=[
        {"key": "coins", "label": "Монеты"}, {"key": "coins", "label": "Монеты ещё раз"}])
    assert problems == []
    assert manifest is not None and [f["key"] for f in manifest.status_fields] == ["coins"]
    assert any("повторяется" in w for w in warnings), warnings


def test_unknown_top_level_field_is_only_a_warning(folder: Path) -> None:
    manifest, problems, warnings = check(folder, nonsense={"a": 1})
    assert problems == []
    assert manifest is not None
    assert any("nonsense" in w for w in warnings)


def test_packages_imply_require_foreground(folder: Path) -> None:
    manifest, problems, _ = check(folder, game={"title": "Game", "packages": ["com.ok.game"]})
    assert problems == []
    assert manifest is not None
    assert manifest.game_packages == ["com.ok.game"]
    assert manifest.require_foreground is True


# -------------------------------------------------------------- changelog
def change(version: str = "1.0.0", **extra: Any) -> dict[str, Any]:
    """Одна запись «changelog» с текстом на двух языках."""
    return {"version": version, "ru": ["Бот сам забирает награды"],
            "en": ["The bot collects rewards by itself"], **extra}


def test_a_changelog_is_read(folder: Path) -> None:
    manifest, problems, warnings = check(folder, changelog=[
        change("1.0.0", date="2026-12-26", de=["Holt die Belohnungen selbst"]), change("0.9.0")])
    assert problems == [] and warnings == []
    assert manifest is not None
    assert [c.version for c in manifest.changelog] == ["1.0.0", "0.9.0"]
    assert manifest.changelog[0].date == "2026-12-26"
    assert manifest.changelog[0].texts["ru"] == ["Бот сам забирает награды"]
    assert manifest.changelog[0].texts["de"] == ["Holt die Belohnungen selbst"]
    assert manifest.changelog[1].date == "", "дату можно не писать"


def test_a_changelog_that_is_not_a_list(folder: Path) -> None:
    manifest, problems, _ = check(folder, changelog={"1.0.0": ["Починили"]})
    assert manifest is None
    assert "«changelog» — список записей" in joined(problems)


def test_a_changelog_entry_must_be_an_object(folder: Path) -> None:
    manifest, problems, _ = check(folder, changelog=["1.0.0"])
    assert manifest is None
    assert "«changelog»[0]: должно быть объектом" in joined(problems)


@pytest.mark.parametrize("bad, words", [
    ({"version": "1.0", "ru": ["Починили"]}, "«version» — формат 1.0.0"),
    ({"version": "1.0.0", "ru": []}, "список из 1–20 строк"),
    ({"version": "1.0.0", "ru": "одной строкой"}, "список из 1–20 строк"),
    ({"version": "1.0.0", "ru": ["Починили"] * 21}, "список из 1–20 строк"),
    ({"version": "1.0.0", "ru": ["Починили", "  "]}, "строки без пустых"),
    ({"version": "1.0.0", "ru": ["П" * 301]}, "строка длиннее 300 символов"),
    ({"version": "1.0.0", "ru": ["Починили"], "date": "26.12.2026"}, "«date» — настоящая дата"),
    ({"version": "1.0.0", "ru": ["Починили"], "date": "2026-02-31"}, "«date» — настоящая дата"),
    ({"version": "1.0.0", "de": ["Repariert"]}, "нужен текст на русском («ru») или английском («en»)"),
])
def test_a_broken_changelog_entry_is_a_problem(folder: Path, bad: dict[str, Any], words: str) -> None:
    manifest, problems, _ = check(folder, changelog=[bad])
    assert manifest is None
    assert words in joined(problems), problems


def test_an_unknown_field_of_an_entry_is_only_a_warning(folder: Path) -> None:
    manifest, problems, warnings = check(folder, changelog=[change("1.0.0", fr=["Réparé"])])
    assert problems == []
    assert manifest is not None and "fr" not in manifest.changelog[0].texts
    assert any("неизвестное поле «fr»" in w for w in warnings), warnings


def test_more_than_a_hundred_entries_is_a_problem(folder: Path) -> None:
    many = [change(f"1.0.{i}") for i in range(m.MAX_CHANGELOG, -1, -1)]
    manifest, problems, _ = check(folder, version=f"1.0.{m.MAX_CHANGELOG}", changelog=many)
    assert manifest is None
    assert f"«changelog»: не больше {m.MAX_CHANGELOG} записей" in joined(problems)


def test_versions_go_from_the_new_one_to_the_old_one(folder: Path) -> None:
    manifest, problems, _ = check(folder, changelog=[change("0.9.0"), change("1.0.0")])
    assert manifest is None
    assert "записи идут от новой версии к старой, а 0.9.0 стоит выше 1.0.0" in joined(problems)


def test_the_same_version_twice_is_a_problem(folder: Path) -> None:
    manifest, problems, _ = check(folder, changelog=[change("1.0.0"), change("1.0.0")])
    assert manifest is None
    assert "версия 1.0.0 повторяется" in joined(problems)


def test_an_entry_newer_than_the_bot_is_a_warning(folder: Path) -> None:
    manifest, problems, warnings = check(folder, changelog=[change("1.1.0"), change("1.0.0")])
    assert problems == [] and manifest is not None
    assert any("версия 1.1.0 больше версии бота 1.0.0" in w for w in warnings), warnings


def test_without_an_entry_for_this_version_a_warning(folder: Path) -> None:
    manifest, problems, warnings = check(folder, changelog=[change("0.9.0")])
    assert problems == [] and manifest is not None
    assert warnings == [m.changelog_gap("1.0.0", manifest.changelog)], warnings
    assert "в «changelog» нет записи для версии 1.0.0" in warnings[0]


def test_without_a_changelog_at_all_no_warning(folder: Path) -> None:
    manifest, problems, warnings = check(folder, changelog=None)
    assert problems == [] and manifest is not None and manifest.changelog == []
    assert warnings == []


def test_an_entry_without_english_is_a_warning(folder: Path) -> None:
    manifest, problems, warnings = check(folder, changelog=[{"version": "1.0.0", "ru": ["Починили промахи"]}])
    assert problems == [] and manifest is not None
    assert any("нет текста на английском («en»)" in w for w in warnings), warnings
    assert m.changelog_gap("1.0.0", manifest.changelog) in warnings


def test_a_bot_without_a_changelog_still_loads(folder: Path) -> None:
    """Историю версий автор ведёт по желанию."""
    (folder / m.MANIFEST_NAME).write_text(json.dumps(base_manifest(changelog=None)), encoding="utf-8")
    manifest = m.load(folder)
    assert manifest.changelog == []
    assert m.changelog_gap(manifest.version, manifest.changelog) == ""


# -------------------------------------------------------- coerce_settings
SETTINGS = [
    {"key": "rounds", "type": "int", "label": "Rounds", "default": 5, "min": 1, "max": 10},
    {"key": "ratio", "type": "float", "label": "Ratio", "default": 0.5, "min": 0.0, "max": 1.0},
    {"key": "fast", "type": "bool", "label": "Fast", "default": False},
    {"key": "speed", "type": "choice", "label": "Speed", "default": "normal",
     "options": ["slow", "normal", "fast"]},
    {"key": "note", "type": "text", "label": "Note", "default": "hi", "max_length": 5},
]


@pytest.fixture
def settings_manifest(folder: Path) -> m.Manifest:
    manifest, problems, _ = check(folder, settings=SETTINGS)
    assert problems == [] and manifest is not None
    return manifest


def test_defaults_are_filled(settings_manifest: m.Manifest) -> None:
    assert settings_manifest.coerce_settings(None) == {
        "rounds": 5, "ratio": 0.5, "fast": False, "speed": "normal", "note": "hi"}
    assert settings_manifest.coerce_settings({}) == settings_manifest.defaults()


def test_int_clamps_to_min_and_max(settings_manifest: m.Manifest) -> None:
    assert settings_manifest.coerce_settings({"rounds": 99})["rounds"] == 10
    assert settings_manifest.coerce_settings({"rounds": -4})["rounds"] == 1


def test_int_rounds(settings_manifest: m.Manifest) -> None:
    assert settings_manifest.coerce_settings({"rounds": 3.6})["rounds"] == 4
    assert settings_manifest.coerce_settings({"rounds": "7"})["rounds"] == 7


def test_float_clamps(settings_manifest: m.Manifest) -> None:
    assert settings_manifest.coerce_settings({"ratio": 9.0})["ratio"] == 1.0
    assert settings_manifest.coerce_settings({"ratio": -9.0})["ratio"] == 0.0


def test_bool_from_strings(settings_manifest: m.Manifest) -> None:
    assert settings_manifest.coerce_settings({"fast": "true"})["fast"] is True
    assert settings_manifest.coerce_settings({"fast": "0"})["fast"] is False
    assert settings_manifest.coerce_settings({"fast": "yes"})["fast"] is True


def test_choice_falls_back_to_default(settings_manifest: m.Manifest) -> None:
    assert settings_manifest.coerce_settings({"speed": "turbo"})["speed"] == "normal"
    assert settings_manifest.coerce_settings({"speed": "fast"})["speed"] == "fast"


def test_text_is_cut_to_max_length(settings_manifest: m.Manifest) -> None:
    assert settings_manifest.coerce_settings({"note": "abcdefgh"})["note"] == "abcde"


def test_unknown_keys_are_dropped(settings_manifest: m.Manifest) -> None:
    result = settings_manifest.coerce_settings({"rounds": 2, "nope": 1})
    assert "nope" not in result
    assert result["rounds"] == 2
    assert set(result) == set(settings_manifest.defaults())


# ---------------------------------------------------------------- access
def test_a_bot_is_paid_by_default_and_can_be_free_for_everybody(folder: Path) -> None:
    manifest, problems, warnings = check(folder)
    assert problems == [] and manifest is not None and manifest.access == "paid"
    manifest, problems, warnings = check(folder, access="all")
    assert problems == [] and manifest is not None and manifest.access == "all"
    assert not any("access" in w for w in warnings), warnings


def test_hours_of_a_free_bot_are_only_advice(folder: Path) -> None:
    manifest, problems, warnings = check(folder, access="all", limits={"plans": {"basic": {"hours": 5}}})
    assert problems == [] and manifest is not None
    assert any("«access»" in w for w in warnings), warnings


def test_a_wrong_access_is_explained(folder: Path) -> None:
    manifest, problems, _ = check(folder, access="free")
    assert manifest is None and "«all»" in joined(problems)
