"""The player's plan: which one it is, how many hours of play are left, and passes for matches (docs/PROTOCOL.md, `match`).

The licence server counts the hours with its own clock. A bot only says «I want to begin a match» and «it is over»:

    with self.play("max") as game:      # waits for the pass; NoHours when the hours are used up
        ...                             # game.level is the level the plan really gives

Limits are written in astra-bot.json, `limits`. The dev host plays the server (:class:`HoursSim`), so everything can be
tried on the developer's PC: `astra-bot run --plan basic --left 5`.
"""
from __future__ import annotations

from dataclasses import dataclass
import re
import threading
import time
from typing import TYPE_CHECKING, Any, Mapping, TypeVar

from .errors import AstraBotError

if TYPE_CHECKING:
    from .bot import _Runtime

PLANS = ("basic", "plus", "pro", "max")  # weakest first
UNITS = ("match", "time")
WEEK_SEC = 7 * 86400
PASS_SEC = 5 * 60
MATCH_SEC = 30 * 60       # a longer «match» gets no more time once the hours are used up
ANSWER_SEC = 60.0         # how long play() waits for an answer of the server
RETRY_SEC = 15.0

T = TypeVar("T")


class NoHours(AstraBotError):
    """No new match may start. `code`: "no_hours" (used up), "refused" (the server took the licence away: the subscription
    is over, the access is closed) or "offline" (the server did not answer).
    `message` is a text for the player. A bot that does not catch it finishes, and the player sees the text."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


@dataclass(frozen=True)
class Plan:
    """What the player has right now. Times are seconds, None means unlimited."""
    id: str = ""                     # "basic", "plus", "pro", "max"; "" in a test run of an older Astra Qt
    until: float = 0                 # end of the subscription (unix time)
    unit: str = "match"
    level: str | None = None         # the best level for ordinary hours
    left: float | None = None
    extra_level: str | None = None   # a level above, with hours of its own
    extra_left: float = 0
    week_ends: float = 0             # new hours come then

    def choose(self, values: Mapping[str, T]) -> T:
        """The value for this plan: self.plan.choose({"basic": 10, "plus": 25, "max": 1000}).
        A plan that is missing gets the value of the nearest lower one, below the lowest: the lowest.
        An unknown or empty plan (an older Astra Qt, a test run without one) gets the lowest value too."""
        listed = [p for p in PLANS if p in values]
        if not listed or len(listed) != len(values):
            raise ValueError(f"plans are {', '.join(PLANS)}; got {', '.join(map(str, values)) or 'nothing'}")
        if self.id not in PLANS:
            return values[listed[0]]
        lower = [p for p in listed if PLANS.index(p) <= PLANS.index(self.id)]
        return values[lower[-1] if lower else listed[0]]


def plan_of(ticket: Mapping[str, Any]) -> Plan:
    data = ticket.get("plan")
    if not isinstance(data, Mapping):
        return Plan()
    known = {k: data[k] for k in Plan.__dataclass_fields__ if data.get(k) is not None}
    return Plan(**known)


class Play:
    """One match with a pass. Use it with `with`, or call end() yourself."""

    def __init__(self, runtime: "_Runtime | None", play_id: str, level: str | None, extra: bool = False) -> None:
        self._rt = runtime
        self.id = play_id
        self.level = level
        self.extra = extra
        self.began = time.monotonic()

    def end(self) -> None:
        """The match is over: the server stops counting. Calling it twice does no harm."""
        rt, self._rt = self._rt, None
        if rt is not None:
            rt.play_end(self)

    def __enter__(self) -> "Play":
        return self

    def __exit__(self, *exc: object) -> None:
        self.end()


# ---------------------------------------------------------------- astra-bot.json, `limits`
@dataclass(frozen=True)
class Limits:
    unit: str
    levels: tuple[str, ...]
    titles: Mapping[str, str]
    plans: Mapping[str, Mapping[str, Any]]


def read_limits(data: Any, problems: list[str], warnings: list[str]) -> Limits | None:
    """Check `limits` of the manifest. Problems are written for the developer."""
    if data is None:
        return None
    if not isinstance(data, dict):
        problems.append("«limits» должно быть объектом")
        return None
    before = len(problems)
    unknown = sorted(set(data) - {"unit", "levels", "plans"})
    if unknown:
        problems.append(f"«limits»: неизвестные поля {', '.join(unknown)}")
    unit = data.get("unit", "match")
    if unit not in UNITS:
        problems.append("«limits.unit»: «match» (часы идут только во время партии) или «time» (всё время работы)")
    # A list, not an object: the order matters, and many tools do not keep the order of keys.
    listed = data.get("levels") or []
    titles: dict[str, str] = {}
    if isinstance(listed, list) and all(isinstance(one, dict) and set(one) == {"id", "title"} for one in listed):
        titles = {one["id"]: one["title"] for one in listed if isinstance(one["id"], str)}
    if len(titles) != len(listed) or not all(re.fullmatch(r"[a-z][a-z0-9_]{0,19}", k) and isinstance(v, str) and 0 < len(v) <= 20
                                             for k, v in titles.items()):
        problems.append('«limits.levels»: уровни от слабого к сильному, например [{"id": "high", "title": "High"}, {"id": "max", "title": "Max"}]')
        titles = {}
    levels = tuple(titles)
    plans = data.get("plans")
    if not isinstance(plans, dict) or not plans or set(plans) - set(PLANS):
        problems.append(f"«limits.plans»: хотя бы один тариф из {', '.join(PLANS)}")
        plans = {}
    for name, plan in plans.items():
        _check_plan(f"«limits.plans.{name}»", plan, levels, problems)
    if len(problems) > before:
        return None
    order = [plans[p] for p in PLANS if p in plans]
    for low, high in zip(order, order[1:]):
        if high["hours"] is not None and (low["hours"] is None or high["hours"] < low["hours"]):
            warnings.append("«limits.plans»: тариф выше даёт меньше часов, чем тариф ниже")
            break
    return Limits(unit, levels, dict(titles), {p: dict(plans[p]) for p in PLANS if p in plans})


def _hours(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and 0 < value <= 168


def _check_plan(where: str, plan: Any, levels: tuple[str, ...], problems: list[str]) -> None:
    if not isinstance(plan, dict) or "hours" not in plan:
        problems.append(f"{where}: нужно поле «hours» — часов в неделю или null без лимита")
        return
    unknown = sorted(set(plan) - {"hours", "level", "extra_level", "extra_hours"})
    if unknown:
        problems.append(f"{where}: неизвестные поля {', '.join(unknown)}")
    if plan["hours"] is not None and not _hours(plan["hours"]):
        problems.append(f"{where}.hours: от 0 до 168 часов в неделю или null без лимита")
    if levels and plan.get("level") not in levels:
        problems.append(f"{where}.level: один из {', '.join(levels)}")
        return
    if not levels and (plan.get("level") or plan.get("extra_level")):
        problems.append(f"{where}: уровни сначала перечислите в «limits.levels»")
        return
    if (plan.get("extra_level") is None) != (plan.get("extra_hours") is None):
        problems.append(f"{where}: «extra_level» и «extra_hours» задают вместе")
    elif plan.get("extra_level") is not None:
        if plan["extra_level"] not in levels or levels.index(plan["extra_level"]) <= levels.index(plan["level"]):
            problems.append(f"{where}.extra_level: уровень выше обычного")
        if not _hours(plan["extra_hours"]):
            problems.append(f"{where}.extra_hours: от 0 до 168 часов в неделю")


# ---------------------------------------------------------------- the server, played on the developer's PC
class HoursSim:
    """Counts one run by the same rules as the licence server. Nothing is kept between runs."""

    def __init__(self, limits: Limits | None, plan: str | None = None, left_min: float | None = None,
                 clock: Any = time.time) -> None:
        self.limits = limits
        allowed = tuple(limits.plans) if limits else PLANS
        self.plan = plan or allowed[-1]
        if self.plan not in allowed:
            raise ValueError(f"тариф {self.plan!r} бота не получает; есть {', '.join(allowed)}")
        self.gives = limits.plans[self.plan] if limits else {"hours": None}
        self.clock = clock
        self.started = clock()
        hours, extra = self.gives["hours"], self.gives.get("extra_hours") or 0
        self.left = None if hours is None else hours * 3600.0
        self.extra_left = extra * 3600.0
        if left_min is not None:
            self.left = left_min * 60.0
            self.extra_left = min(self.extra_left, left_min * 60.0)
        self.match: dict[str, Any] | None = None
        self.denied: dict[str, Any] | None = None
        self._charged = self.started
        self._lock = threading.Lock()

    def _settle(self) -> None:
        now = self.clock()
        if self.match is not None:
            passed = max(0.0, now - self._charged)
            if self.match["extra"]:
                self.extra_left = max(0.0, self.extra_left - passed)
            elif self.left is not None:
                self.left = max(0.0, self.left - passed)
        self._charged = now

    def _grant(self, wanted: str | None) -> tuple[bool, str | None] | None:
        levels = self.limits.levels if self.limits else ()
        if not levels:
            return None if self.left == 0 else (False, wanted)
        rank, normal, extra = levels.index, self.gives["level"], self.gives.get("extra_level")
        level = wanted if wanted in levels else normal
        if rank(level) > rank(normal):
            if extra and self.extra_left > 0:
                return True, levels[min(rank(level), rank(extra))]
            level = normal
        return None if self.left == 0 else (False, level)

    def begin(self, match_id: str, level: str | None) -> None:
        with self._lock:
            self._settle()
            if self.match and self.match["match"] == match_id:
                return
            found = self._grant(level)
            self.match = self.denied = None
            if found is None:
                self.denied = {"match": match_id, "code": "BOT_NO_HOURS", "message": "Часы бота по тарифу закончились (проверка на вашем ПК)"}
            else:
                self.match = {"match": match_id, "level": found[1], "extra": found[0], "at": self._charged}

    def end(self, match_id: str) -> None:
        with self._lock:
            self._settle()
            if self.match and self.match["match"] == match_id:
                self.match = None

    def ticket(self) -> dict[str, Any]:
        """`plan`, `pass` and `denied` for the next ticket."""
        with self._lock:
            self._settle()
            now, unit = self._charged, self.limits.unit if self.limits else "match"
            allowed = None
            if self.match:
                left = self.extra_left if self.match["extra"] else self.left
                if left is None or left > 0 or unit == "match" and now - self.match["at"] <= MATCH_SEC:
                    until = now + (min(PASS_SEC, left) if unit == "time" and left is not None else PASS_SEC)
                    allowed = {k: self.match[k] for k in ("match", "level", "extra")} | {"until": until}
            return {"plan": {"id": self.plan, "until": int(self.started) + 30 * 86400, "unit": unit, "level": self.gives.get("level"),
                             "left": None if self.left is None else int(self.left), "extra_level": self.gives.get("extra_level"),
                             "extra_left": int(self.extra_left), "week_ends": int(self.started) + WEEK_SEC},
                    "pass": allowed, "denied": self.denied}
