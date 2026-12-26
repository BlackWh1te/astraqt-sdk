"""Серия матчей вживую: настоящий процесс бота, dev-хост и демо-экран (docs/WORKSPACE.md, разделы 3–5)."""
from __future__ import annotations

from pathlib import Path
import time
from typing import Any

import pytest

from astra_bot.devhost.backends import FakeBackend
from astra_bot.devhost.demo import DemoBackend
from conftest import finish, gradient_image, log_text, wait_for, wait_for_log

REPO = Path(__file__).resolve().parents[3]
EXAMPLE = REPO / "examples" / "workspace-demo"
WORKSPACE = {"version": 1, "series": {"goals": ["matches", "wins", "trophies", "time"]}}
ARENA_SETTINGS = [
    {"key": "play", "type": "float", "label": "Длина матча", "default": 0.05, "min": 0, "max": 60},
    {"key": "boom", "type": "bool", "label": "Падать", "default": False},
    {"key": "silent", "type": "bool", "label": "Без результата", "default": False},
    {"key": "repeats", "type": "int", "label": "Повторов", "default": 1, "min": 0, "max": 5},
]

#: бот без экрана: ему нужны только вызовы match.* — так видно саму серию, а не распознавание
ARENA_BOT = """
from astra_bot import Bot, run


class B(Bot):
    def on_start(self):
        self.log.info("доступно=%s профиль=%r", self.series.available, self.profile)

    def loop(self):
        job = self.series.next()
        if job is None:
            self.log.info("серия закончена: матчей %d", self.series.progress.matches)
            return False
        with self.series.match(job) as game:
            self.log.info("матч %s номер %d", game.id, game.number)
            self.sleep(self.settings["play"])
            if self.settings["boom"]:
                raise RuntimeError("упал посреди матча")
            if self.settings["silent"]:
                self.log.info("ухожу без результата")
                return
            report = game.result("win", trophies=5)
            self.log.info("засчитано=%s дубль=%s трофеи=%d", report.counted, report.duplicate,
                          report.progress.trophies)
        for _ in range(self.settings["repeats"]):
            again = self.series.report(game.id, "win", trophies=5)
            self.log.info("повтор засчитано=%s дубль=%s", again.counted, again.duplicate)

    def on_series(self, state):
        self.log.info("серия: %s пауза «%s»", state.state, state.hold)


if __name__ == "__main__":
    run(B)
"""


def arena(bot_folder: Any, **extra: Any) -> Path:
    return bot_folder(ARENA_BOT, workspace=WORKSPACE, settings=ARENA_SETTINGS, **extra)


def records(host: Any) -> list[dict[str, Any]]:
    return [host.series.history[i] for i in host.series.order]


# ------------------------------------------------------------- the example
def test_the_example_bot_plays_ten_matches(make_host) -> None:
    """examples/workspace-demo целиком: исходы заданы сценарием, повторные отчёты счёт не меняют."""
    if not EXAMPLE.is_dir():
        pytest.skip("пример рабочего места отсутствует")
    backend = DemoBackend(EXAMPLE / "demo" / "scene.json", size=(1600, 900), seed=11)
    host = make_host(EXAMPLE, backend, goal="matches:10", new_series=True)
    host.start()

    assert finish(host, 180) == 0, log_text(host)
    assert host.stopped_reason == "finished"
    progress = host.series.progress()
    assert progress["matches"] == 10
    assert (progress["wins"], progress["losses"], progress["draws"]) == (6, 3, 1)
    assert progress["unknown"] == 0
    assert progress["trophies"] == 6 * 8 - 3 * 4
    assert len(host.series.history) == 10, "один матч — одна запись, повторные отчёты новых не делают"
    assert host.series.state == "done"
    assert {r["result"] for r in records(host)} == {"win", "loss", "draw"}
    assert [r["number"] for r in records(host)] == list(range(1, 11)), "номера матчей идут подряд"
    assert len({r["id"] for r in records(host)}) == 10, "id матчей не повторяются"


def test_the_example_bot_answers_an_action(make_host) -> None:
    if not EXAMPLE.is_dir():
        pytest.skip("пример рабочего места отсутствует")
    backend = DemoBackend(EXAMPLE / "demo" / "scene.json", size=(1600, 900), seed=4)
    host = make_host(EXAMPLE, backend, goal="matches:1")
    host.start()
    assert host.ready.wait(25)

    host.action("scan_heroes")
    assert wait_for(lambda: host.action_results, 20), log_text(host)
    answer = host.action_results[-1]
    assert answer["ok"] is True
    assert "Прочитано героев" in answer["text"]
    assert host.series.collections["heroes"]["ember"]["values"]["level"] == 5
    assert wait_for(lambda: host.regions, 20), "бот не прислал областей"

    host.stop()
    assert finish(host) == 0


STOPPING_ACTION_BOT = """
from astra_bot import Bot, run


class B(Bot):
    def loop(self):
        self.sleep(0.1)

    def on_action(self, action):
        self.log.info("кнопка %s: заканчиваю запуск", action.id)
        self.stop("user")              # Stopped из кнопки: ответ всё равно должен дойти


if __name__ == "__main__":
    run(B)
"""


def test_an_action_that_stops_the_bot_still_answers(bot_folder, make_host) -> None:
    """Иначе кнопка в приложении ждёт ответа вечно (docs/WORKSPACE.md, раздел 7)."""
    host = make_host(bot_folder(STOPPING_ACTION_BOT, workspace=WORKSPACE), FakeBackend(gradient_image(320, 180)))
    host.start()
    assert host.ready.wait(25)

    token = host.action("quit")
    assert wait_for(lambda: host.action_results, 20), log_text(host)
    answer = host.action_results[-1]
    assert answer["token"] == token and answer["ok"] is False and answer["text"]

    assert finish(host) == 0
    assert host.stopped_reason == "user"


# ----------------------------------------------------------------- series
def test_a_goal_ends_the_series(bot_folder, make_host) -> None:
    host = make_host(arena(bot_folder), FakeBackend(gradient_image(320, 180)), goal="matches:3")
    host.start()

    assert finish(host) == 0
    assert host.stopped_reason == "finished"
    assert host.series.progress()["matches"] == 3
    assert "серия закончена: матчей 3" in log_text(host)
    assert "повтор засчитано=False дубль=True" in log_text(host), "повторный отчёт не засчитывается"
    assert len(host.series.history) == 3


def test_a_stop_in_the_middle_of_a_match_cancels_it(bot_folder, make_host) -> None:
    host = make_host(arena(bot_folder), FakeBackend(gradient_image(320, 180)), goal="matches:5",
                     settings={"play": 5.0})
    host.start()

    assert wait_for_log(host, "матч "), log_text(host)
    host.stop()

    assert finish(host) == 0
    assert len(host.series.history) == 1
    record = records(host)[0]
    assert record["result"] == "aborted", "матч, прерванный «Стопом», в счёт не идёт"
    assert record["reason"] == "stopped"
    assert host.series.progress()["matches"] == 0


def test_an_exception_inside_the_block_cancels_the_match_and_flies_on(bot_folder, make_host) -> None:
    host = make_host(arena(bot_folder), FakeBackend(gradient_image(320, 180)), goal="matches:5",
                     settings={"boom": True})
    host.start()

    assert finish(host) == 1
    assert host.stopped_reason == "error:RuntimeError"
    assert "упал посреди матча" in log_text(host)
    record = records(host)[0]
    assert record["result"] == "aborted" and record["reason"] == "error"
    assert host.series.progress()["matches"] == 0


def test_leaving_the_block_without_a_result_asks_for_a_review(bot_folder, make_host) -> None:
    host = make_host(arena(bot_folder), FakeBackend(gradient_image(320, 180)), goal="matches:2",
                     settings={"silent": True})
    host.start()

    assert wait_for_log(host, "ухожу без результата"), log_text(host)
    assert wait_for(lambda: host.series.unknown_ids(), 10), "матч без результата не поставил серию на сверку"
    assert host.series.hold_now() == "review"
    match_id = host.series.unknown_ids()[0]
    assert records(host)[0]["result"] == "unknown"
    assert wait_for_log(host, "пауза «review»", 10), "бот не получил уведомления о сверке"

    host.resolve_match(match_id, "draw")     # пользователь указал исход в «Истории»
    assert wait_for(lambda: host.series.progress()["matches"] == 1, 10)
    assert host.series.hold_now() == ""

    host.stop()
    assert finish(host) == 0


def test_a_pause_after_the_match_makes_next_wait(bot_folder, make_host) -> None:
    host = make_host(arena(bot_folder), FakeBackend(gradient_image(320, 180)), goal="matches:50",
                     settings={"play": 0.3})
    host.start()

    assert wait_for(lambda: host.series.progress()["matches"] >= 1, 25), log_text(host)
    host.set_hold("after_match")
    assert wait_for_log(host, "пауза «after_match»", 10), log_text(host)
    time.sleep(1.0)                                 # матч, который шёл, доигрывается
    matches = host.series.progress()["matches"]
    time.sleep(1.5)
    assert host.series.progress()["matches"] == matches, "на паузе новые матчи не начинаются"
    assert not host.exited.is_set(), "бот ждёт снятия паузы, а не выходит"

    host.set_hold("")
    assert wait_for(lambda: host.series.progress()["matches"] > matches, 25)
    host.stop()
    assert finish(host) == 0


def test_a_pause_of_the_phone_does_not_break_the_match(bot_folder, make_host) -> None:
    host = make_host(arena(bot_folder), FakeBackend(gradient_image(320, 180)), goal="matches:1",
                     settings={"play": 1.0})
    host.start()

    assert wait_for_log(host, "матч "), log_text(host)
    host.pause()
    host.resume()

    assert finish(host) == 0
    assert host.series.progress()["matches"] == 1


# ------------------------------------------------------- a host without it
PLAIN_BOT = """
from astra_bot import Bot, run


class B(Bot):
    def loop(self):
        self.log.info("доступно=%s", self.series.available)
        job = self.series.next()
        self.log.info("задание hero=%r number=%d", job.hero, job.number)
        with self.series.match(job) as game:
            report = game.result("win", trophies=3)
        self.log.info("засчитано=%s матчей=%d", report.counted, self.series.progress.matches)
        return False


if __name__ == "__main__":
    run(B)
"""


def test_a_bot_without_a_workspace_still_runs(bot_folder, make_host) -> None:
    """Старый хост (и бот без «workspace»): серия работает прямо в боте, без вызовов."""
    host = make_host(bot_folder(PLAIN_BOT), FakeBackend(gradient_image(320, 180)))
    host.start()

    assert finish(host) == 0
    assert host.series is None, "без «workspace» в манифесте рабочего места у хоста нет"
    text = log_text(host)
    assert "доступно=False" in text
    assert "задание hero='' number=1" in text
    assert "засчитано=True матчей=1" in text
