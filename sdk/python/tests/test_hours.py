"""The player's plan and the hours: astra-bot.json `limits`, HoursSim and real bot processes that ask for passes."""
from __future__ import annotations

import pytest

from astra_bot import Plan
from astra_bot.devhost.backends import FakeBackend
from astra_bot.hours import HoursSim, read_limits
from conftest import finish, gradient_image, log_text

LIMITS = {
    "levels": [{"id": "fast", "title": "Fast"}, {"id": "high", "title": "High"}, {"id": "xhigh", "title": "X-High"}, {"id": "max", "title": "Max"}],
    "plans": {
        "basic": {"hours": 48, "level": "high", "extra_level": "xhigh", "extra_hours": 10},
        "plus": {"hours": 84, "level": "xhigh", "extra_level": "max", "extra_hours": 10},
        "max": {"hours": None, "level": "max"},
    },
}


class Clock:
    def __init__(self) -> None:
        self.t = 1000.0

    def __call__(self) -> float:
        return self.t


def limits(**changes):
    problems: list[str] = []
    result = read_limits({**LIMITS, **changes}, problems, [])
    assert not problems, problems
    return result


# ------------------------------------------------------------------ plan
def test_choose_a_value_for_the_plan() -> None:
    values = {"basic": 10, "plus": 25, "max": 1000}
    assert [Plan(id=p).choose(values) for p in ("basic", "plus", "pro", "max")] == [10, 25, 25, 1000]
    assert Plan(id="basic").choose({"pro": 5}) == 5
    assert Plan().choose(values) == 10                      # no plan at all: the lowest value, never the highest
    assert Plan(id="gold").choose(values) == 10             # an unknown plan too
    assert Plan().choose({"pro": 5, "max": 7}) == 5
    for wrong in ({}, {"gold": 1}, {"basic": 1, "gold": 2}):
        with pytest.raises(ValueError):
            Plan(id="basic").choose(wrong)


# --------------------------------------------------------------- manifest
@pytest.mark.parametrize("change, word", [
    ({"plans": {}}, "limits.plans"),
    ({"plans": {"gold": {"hours": 1}}}, "limits.plans"),
    ({"plans": {"basic": {"level": "high"}}}, "hours"),
    ({"plans": {"basic": {"hours": 200, "level": "high"}}}, "168"),
    ({"plans": {"basic": {"hours": 0, "level": "high"}}}, "168"),
    ({"plans": {"basic": {"hours": 5, "level": "turbo"}}}, "level"),
    ({"plans": {"basic": {"hours": 5, "level": "high", "extra_level": "max"}}}, "вместе"),
    ({"plans": {"basic": {"hours": 5, "level": "high", "extra_level": "fast", "extra_hours": 1}}}, "выше"),
    ({"plans": {"basic": {"hours": 5, "level": "high", "hour": 3}}}, "hour"),
    ({"unit": "day"}, "unit"),
    ({"levels": ["high"]}, "levels"),
    ({"levels": {"high": "High"}}, "levels"),
    ({"levels": [{"id": "high", "title": "High"}] * 2}, "levels"),
    ({"levels": [{"id": "High!", "title": "High"}]}, "levels"),
    ({"week": 7}, "week"),
])
def test_wrong_limits_are_explained(change, word) -> None:
    problems: list[str] = []
    assert read_limits({**LIMITS, **change}, problems, []) is None
    assert any(word in p for p in problems), problems


def test_limits_without_levels_and_a_warning() -> None:
    warnings: list[str] = []
    found = read_limits({"plans": {"basic": {"hours": 20}, "pro": {"hours": 10}}}, [], warnings)
    assert found is not None and found.levels == () and len(warnings) == 1
    assert read_limits(None, [], []) is None


# -------------------------------------------------- the server on this PC
def test_sim_counts_only_matches_and_the_level_above_apart() -> None:
    clock = Clock()
    sim = HoursSim(limits(), "plus", clock=clock)
    clock.t += 3600
    assert sim.ticket()["plan"]["left"] == 84 * 3600
    sim.begin("a", "high")
    clock.t += 120
    sim.end("a")
    sim.begin("b", "max")
    assert sim.ticket()["pass"] | {"until": 0} == {"match": "b", "level": "max", "extra": True, "until": 0}
    clock.t += 60
    sim.end("b")
    plan = sim.ticket()["plan"]
    assert (plan["left"], plan["extra_left"]) == (84 * 3600 - 120, 10 * 3600 - 60) and sim.ticket()["pass"] is None


def test_sim_finishes_a_match_and_refuses_the_next() -> None:
    clock = Clock()
    sim = HoursSim(limits(), "basic", left_min=1, clock=clock)
    sim.begin("a", "high")
    clock.t += 300
    assert sim.ticket()["pass"]                              # it has begun, so it is played to the end
    clock.t += 1600
    assert sim.ticket()["pass"] is None                      # but not for ever
    sim.begin("b", "high")
    assert sim.ticket()["denied"]["match"] == "b"
    sim.begin("c", "max")
    assert sim.ticket()["pass"]["level"] == "xhigh"          # hours of the level above are still there


def test_sim_knows_the_plans_of_the_bot() -> None:
    assert HoursSim(limits()).plan == "max" and HoursSim(None, "basic").ticket()["plan"]["left"] is None
    with pytest.raises(ValueError):
        HoursSim(limits(), "pro")


# ------------------------------------------------------------ real process
PLAYER = """
from astra_bot import Bot, NoHours, run


class B(Bot):
    def on_start(self):
        self.log.info("plan %s steps %s left %s", self.plan.id, self.plan.choose({"basic": 10, "max": 1000}), self.plan.left)

    def loop(self):
        with self.play("max") as game:
            self.log.info("level %s extra %s", game.level, game.extra)
            self.sleep(0.4)
            self.log.info("less %s", (self.plan.extra_left if game.extra else self.plan.left) < 3600 * 10)
        self.log.info("over")
        return False


if __name__ == "__main__":
    run(B)
"""


def test_bot_plays_a_match_on_the_plan(bot_folder, make_host) -> None:
    host = make_host(bot_folder(PLAYER, limits=LIMITS), FakeBackend(gradient_image(320, 180)), plan="basic")
    host.start()
    assert finish(host) == 0
    text = log_text(host)
    assert "plan basic steps 10 left 172800" in text and "level xhigh extra True" in text and "less True" in text
    assert host.hours.match is None and 0.3 < 36000 - host.hours.extra_left < 5


NIGHT = """
from astra_bot import Bot, NoHours, run


class B(Bot):
    games = 0

    def loop(self):
        with self.play("high"):
            self.games += 1
            self.log.info("game %d", self.games)
            self.sleep(0.7)

    def on_stop(self, reason):
        self.log.info("bye %s", reason)


if __name__ == "__main__":
    run(B)
"""


def test_bot_that_catches_nothing_ends_politely_when_the_hours_are_used_up(bot_folder, make_host, monkeypatch) -> None:
    host = make_host(bot_folder(NIGHT, limits=LIMITS), FakeBackend(gradient_image(320, 180)), plan="basic", left_min=0.02)
    answer, seen = host._on_match, []

    def watch(match_id, message) -> None:
        seen.append(message["state"])
        answer(match_id, message)

    monkeypatch.setattr(host, "_on_match", watch)
    host.start()
    assert finish(host) == 0 and host.stopped_reason == "no_hours"
    assert seen[-1] == "end", "партию, в которой отказано, бот тоже закрывает"
    text = log_text(host)
    assert "game 2" in text and "game 4" not in text and "bye no_hours" in text and "закончились" in text
    assert "закончились" in host.status["state"]


def test_the_server_refuses_during_a_run(bot_folder, make_host, monkeypatch) -> None:
    host = make_host(bot_folder(NIGHT, limits=LIMITS), FakeBackend(gradient_image(320, 180)), plan="basic")
    answer, seen = host._on_match, []

    def refuse(match_id, message) -> None:
        seen.append(message["state"])
        if seen.count("begin") < 2:
            answer(match_id, message)
        elif message["state"] == "begin":
            host._send({"type": "licence", "error": {"code": "BOT_UNPAID", "message": "Подписка закончилась"}})

    monkeypatch.setattr(host, "_on_match", refuse)
    host.start()
    assert finish(host) == 0 and host.stopped_reason == "refused"
    # После отказа бот закрывает начатую партию: `begin` без `end` оставил бы её для хоста открытой.
    assert seen == ["begin", "end", "begin", "end"] and host.status["state"] == "Подписка закончилась"


def test_a_crash_in_a_match_ends_it(bot_folder, make_host) -> None:
    code = PLAYER.replace('self.sleep(0.4)', 'raise RuntimeError("boom")')
    host = make_host(bot_folder(code, limits=LIMITS), FakeBackend(gradient_image(320, 180)), plan="plus")
    host.start()
    assert finish(host) == 1 and host.hours.match is None


def test_bot_without_limits_and_an_older_host(bot_folder, make_host, monkeypatch) -> None:
    host = make_host(bot_folder(PLAYER), FakeBackend(gradient_image(320, 180)))
    host.start()
    assert finish(host) == 1 and "level max extra False" in log_text(host)  # `None < 36000` in the bot: no limit at all
    old = make_host(bot_folder(NIGHT.replace("self.sleep(0.7)", "self.stop()"), name="old"), FakeBackend(gradient_image(320, 180)))
    monkeypatch.setattr(old.hours, "ticket", dict)           # tickets without `plan`, as Astra Qt 1.3.2 makes them
    old.start()
    assert finish(old) == 0 and "game 1" in log_text(old)


def test_work_without_matches_stops_when_the_pass_ends(bot_folder, make_host, monkeypatch) -> None:
    code = NIGHT.replace("self.sleep(0.7)", "self.sleep(30)").replace("from astra_bot import", "import astra_bot.bot\nastra_bot.bot.PASS_GRACE_SEC = 0.3\nfrom astra_bot import")
    host = make_host(bot_folder(code, limits=LIMITS | {"unit": "time"}), FakeBackend(gradient_image(320, 180)), plan="basic", left_min=0.02)
    host.start()
    assert finish(host) == 2 and host.stopped_reason == "no_hours"
