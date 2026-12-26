"""docs/vectors/series.json: образец поведения серии прогоняется через SeriesHost.

Те же случаи Astra Qt гоняет у себя (ASTRA_WS_VECTORS), поэтому вектор правится только вместе с документом.
Часы здесь поддельные: шаг `clock` добавляет секунды работы, `restart` — это новый объект на той же папке.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from astra_bot.devhost.backends import HostError
from astra_bot.devhost.workspace import SeriesHost
from astra_bot.manifest import Manifest, validate
from conftest import base_manifest

VECTORS = Path(__file__).resolve().parents[3] / "docs" / "vectors" / "series.json"
CASES: list[dict[str, Any]] = json.loads(VECTORS.read_text(encoding="utf-8"))["cases"]
CALLS = {"match.next": "next", "match.begin": "begin", "match.result": "result", "match.cancel": "cancel"}


@pytest.fixture
def manifest(tmp_path: Path) -> Manifest:
    folder = tmp_path / "bot"
    folder.mkdir()
    (folder / "main.py").write_text("# bot\n", encoding="utf-8")
    data = base_manifest(workspace={"version": 1, "series": {"goals": ["matches", "wins", "trophies", "time"]}})
    parsed, problems, _ = validate(data, folder)
    assert parsed is not None, problems
    return parsed


def subset(expected: Any, actual: Any, where: str) -> None:
    """`expect` — часть ответа: сверяем только те поля, что в векторе."""
    if isinstance(expected, dict):
        assert isinstance(actual, dict), f"{where}: ждали объект, получили {actual!r}"
        for key, value in expected.items():
            assert key in actual, f"{where}: в ответе нет поля «{key}» ({actual!r})"
            subset(value, actual[key], f"{where}.{key}")
    else:
        assert actual == expected, f"{where}: ждали {expected!r}, получили {actual!r}"


@pytest.mark.parametrize("case", CASES, ids=[c["name"] for c in CASES])
def test_series_vector(case: dict[str, Any], manifest: Manifest, tmp_path: Path) -> None:
    clock = [0.0]
    folder = tmp_path / "workspace"
    host = SeriesHost(folder, manifest, clock=lambda: clock[0], goal=case.get("goal"), queue=case.get("queue"))
    for i, step in enumerate(case["steps"]):
        where = f"{case['name']} / шаг {i} {step}"
        if step.get("restart") or step.get("run"):   # новый запуск бота: у dev-хоста это новый объект
            host = SeriesHost(folder, manifest, clock=lambda: clock[0])
            continue
        if "clock" in step:
            clock[0] += float(step["clock"])
            continue
        if "user" in step:
            if step["user"] == "hold":
                host.set_hold(str(step.get("value") or ""))
            elif step["user"] == "resolve":
                host.resolve(str(step["id"]), str(step["result"]))
            elif step["user"] == "new_series":
                host.new_series()
            else:
                raise AssertionError(f"{where}: неизвестное действие пользователя")
            continue
        if "check" in step:
            check = step["check"]
            if "records" in check:
                assert len(host.history) == check["records"], where
            if "state" in check:
                assert host.state == check["state"], where
            if "hold" in check:
                assert host.hold_now() == check["hold"], where
            if "open_match" in check:
                open_match = host.open_record()
                assert (open_match["id"] if open_match else None) == check["open_match"], where
            if "progress" in check:
                subset(check["progress"], host.progress(), f"{where} progress")
            continue
        method = CALLS.get(step["call"])
        assert method is not None, f"{where}: неизвестный вызов"
        call = getattr(host, method)
        params = step.get("params") or {}
        if step.get("error"):
            with pytest.raises(HostError) as info:
                call() if method == "next" else call(params)
            assert info.value.code == step["error"], f"{where}: код ошибки {info.value.code}"
            continue
        answer = call() if method == "next" else call(params)
        if step.get("expect"):
            subset(step["expect"], answer, where)


def test_the_vector_file_is_the_contract() -> None:
    data = json.loads(VECTORS.read_text(encoding="utf-8"))
    assert data["version"] == 1
    assert len(data["cases"]) >= 13


def test_a_broken_last_line_of_the_history_is_skipped(manifest: Manifest, tmp_path: Path) -> None:
    folder = tmp_path / "workspace"
    host = SeriesHost(folder, manifest, goal={"type": "matches", "count": 3})
    host.begin({"id": "x1"})
    host.result({"id": "x1", "result": "win"})
    with host.history_path.open("a", encoding="utf-8") as f:
        f.write('{"id": "x2", "result": "wi')          # the power went out mid-write
    again = SeriesHost(folder, manifest)
    assert len(again.history) == 1
    assert again.progress()["wins"] == 1


def test_the_series_file_survives_a_restart(manifest: Manifest, tmp_path: Path) -> None:
    folder = tmp_path / "workspace"
    host = SeriesHost(folder, manifest, goal="wins:2", queue="ember:duel,frost")
    series_id = host.id
    host.set_hold("after_match")
    again = SeriesHost(folder, manifest)
    assert again.id == series_id
    assert again.goal == {"type": "wins", "count": 2}
    assert [row["hero"] for row in again.queue] == ["ember", "frost"]
    assert again.hold_now() == "after_match"
    assert again.new_series() != series_id
    assert again.goal == {"type": "wins", "count": 2}, "«начать заново» — это тот же план сначала"
