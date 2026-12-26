"""`self.series`: задания, матчи и счёт рабочего места (docs/WORKSPACE.md, разделы 3–5).

    class ArenaBot(Bot):
        def loop(self):
            job = self.series.next()          # ждёт паузу «после матча», сам спрашивает хост снова
            if job is None:
                return False                  # цель достигнута или очередь закончилась
            self.pick_hero(job.hero)
            with self.series.match(job) as game:
                result = self.play_one_match()
                game.result(result, trophies=self.read_trophies())

Счёт принадлежит хосту: прогресс и «засчитано» приходят в ответах, повторный `result` с тем же `id` ничего не
меняет. Старый хост (Astra Qt до 1.5.0) рабочего места не знает: `available` False, `next()` возвращает
бесконечное задание с пустым героем, а `match()` работает прямо в боте, без вызовов.
"""
from __future__ import annotations

from dataclasses import dataclass, field, replace
import time
from types import MappingProxyType
from typing import Any, Callable, Mapping

from .errors import CallError, DeviceLost, Stopped

#: как часто спрашивать `match.next`, пока хост отвечает `wait: true`
POLL_SEC = 0.5
RESULTS = ("win", "loss", "draw", "unknown")
COUNTED = ("win", "loss", "draw")
CANCEL_REASONS = ("search_cancelled", "device_lost", "left", "stopped", "error")
EMPTY: Mapping[str, Any] = MappingProxyType({})


@dataclass(frozen=True)
class Progress:
    """Счёт серии. `trophies` — сумма изменений, `seconds` — время работы без пауз."""
    matches: int = 0
    wins: int = 0
    losses: int = 0
    draws: int = 0
    unknown: int = 0
    trophies: int = 0
    seconds: float = 0.0

    @classmethod
    def of(cls, data: Any) -> "Progress":
        if isinstance(data, Progress):
            return data
        values = data if isinstance(data, Mapping) else {}
        return cls(matches=int(values.get("matches") or 0), wins=int(values.get("wins") or 0),
                   losses=int(values.get("losses") or 0), draws=int(values.get("draws") or 0),
                   unknown=int(values.get("unknown") or 0), trophies=int(values.get("trophies") or 0),
                   seconds=float(values.get("seconds") or 0.0))


@dataclass(frozen=True)
class Job:
    """Задание от хоста: кем, в каком режиме и с какими настройками играть следующий матч."""
    entry: str = ""
    hero: str = ""
    mode: str = ""
    profile: str = ""
    settings: Mapping[str, Any] = field(default_factory=lambda: EMPTY)
    number: int = 0

    @classmethod
    def of(cls, data: Any, number: int = 0) -> "Job":
        values = data if isinstance(data, Mapping) else {}
        settings = values.get("settings")
        return cls(entry=str(values.get("entry") or ""), hero=str(values.get("hero") or ""),
                   mode=str(values.get("mode") or ""), profile=str(values.get("profile") or ""),
                   settings=MappingProxyType(dict(settings)) if isinstance(settings, Mapping) else EMPTY,
                   number=int(values.get("number") or number))


@dataclass(frozen=True)
class Report:
    """Ответ хоста на `match.result`: что записано в историю и каким стал счёт."""
    counted: bool = False
    duplicate: bool = False
    conflict: bool = False
    goal_reached: bool = False
    hold: bool = False
    progress: Progress = Progress()

    @classmethod
    def of(cls, data: Any) -> "Report":
        values = data if isinstance(data, Mapping) else {}
        return cls(counted=bool(values.get("counted")), duplicate=bool(values.get("duplicate")),
                   conflict=bool(values.get("conflict")), goal_reached=bool(values.get("goal_reached")),
                   hold=bool(values.get("hold")), progress=Progress.of(values.get("progress")))


class PlayedMatch:
    """Один матч: `with self.series.match(job) as game:` — begin на входе, результат внутри, отчёт на выходе.

    Без результата блок заканчивается исходом `unknown` (хост попросит сверку). `Stopped` превращается в
    `cancel("stopped")`, `DeviceLost` — в `cancel("device_lost")`, любая другая ошибка — в `cancel("error")`,
    и сама ошибка летит дальше.
    """

    def __init__(self, series: "Series", job: Job | None = None, match_id: str | None = None) -> None:
        self.series = series
        self.job = job
        self.id = str(match_id) if match_id else series.new_id()
        self.number = job.number if job is not None else 0
        self.report: Report | None = None
        self.began = 0.0
        self._done = False

    # ------------------------------------------------------------- the block
    def __enter__(self) -> "PlayedMatch":
        self.began = time.monotonic()
        self.number = self.series._begin(self)
        return self

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> bool:
        try:
            if self._done:
                return False
            if exc_type is None:
                self.result("unknown")
            elif issubclass(exc_type, Stopped):
                self._quiet_cancel("stopped")
            elif issubclass(exc_type, DeviceLost):
                self._quiet_cancel("device_lost")
            else:
                self._quiet_cancel("error", str(exc)[:200])
        finally:
            self.series._end(self)
        return False

    # ------------------------------------------------------------- the match
    @property
    def seconds(self) -> float:
        return max(0.0, time.monotonic() - self.began) if self.began else 0.0

    def result(self, result: str, trophies: int | None = None, place: int | None = None, text: str = "",
               **data: Any) -> Report:
        """Исход матча: `win`, `loss`, `draw` или `unknown`. Повтор с тем же `id` счёт не меняет."""
        self._done = True
        self.report = self.series.report(self.id, result, trophies=trophies, place=place,
                                         duration=self.seconds, text=text, **data)
        return self.report

    def cancel(self, reason: str = "left", text: str = "") -> None:
        """Матч не состоялся: поиск отменён, связь оборвалась, бот вышел. В счёт не идёт."""
        self._done = True
        self.series.cancel(self.id, reason, text)

    def _quiet_cancel(self, reason: str, text: str = "") -> None:
        self._done = True
        try:
            self.series.cancel(self.id, reason, text)
        except Exception:  # noqa: BLE001 - a failed cancel must not hide the exception that caused it
            self.series._log_failed_cancel(self.id, reason)

    def __repr__(self) -> str:
        return f"<PlayedMatch {self.id} #{self.number}>"


class Series:
    """Очередь матчей рабочего места (`self.series`). Состояние — то, что хост прислал последним."""

    def __init__(self, call: Callable[..., Any], sleep: Callable[[float], None], *, available: bool = False,
                 run_id: str = "", on_job: Callable[[Job | None], None] | None = None,
                 log: Callable[[str], None] | None = None) -> None:
        self._call = call
        self._sleep = sleep
        self._on_job = on_job or (lambda job: None)
        self._log = log or (lambda text: None)
        self.available = bool(available)
        self.run_id = run_id or "run"
        self.rev = 0
        self.id = ""
        self.state = "active"
        self.hold = ""
        self.goal: Mapping[str, Any] | None = None
        self.progress = Progress()
        self.queue: tuple[Mapping[str, Any], ...] = ()
        self.open_match: Mapping[str, Any] | None = None
        self.profile = ""
        self._started = 0

    # -------------------------------------------------------------- the state
    def apply(self, message: Mapping[str, Any]) -> None:
        """Сообщение `series` хоста (или `hello.workspace`) -> состояние серии."""
        state = message.get("series") if isinstance(message.get("series"), Mapping) else message
        self.rev = int(message.get("rev") or self.rev)
        if message.get("profile") is not None:
            self.profile = str(message.get("profile") or "")
        self.id = str(state.get("id") or self.id)
        self.state = str(state.get("state") or "active")
        self.hold = str(state.get("hold") or "")
        goal = state.get("goal")
        self.goal = MappingProxyType(dict(goal)) if isinstance(goal, Mapping) else None
        self.progress = Progress.of(state.get("progress"))
        queue = state.get("queue")
        self.queue = tuple(MappingProxyType(dict(row)) for row in queue
                           if isinstance(row, Mapping)) if isinstance(queue, list) else ()
        open_match = state.get("open_match")
        self.open_match = MappingProxyType(dict(open_match)) if isinstance(open_match, Mapping) else None

    @property
    def done(self) -> bool:
        return self.state == "done"

    @property
    def held(self) -> bool:
        return self.hold != ""

    def new_id(self) -> str:
        """Свежий id матча: `<запуск>-<номер>` (годится, когда игра своего номера не показывает)."""
        self._started += 1
        return f"{self.run_id}-{self._started}"

    # --------------------------------------------------------------- the calls
    def next(self) -> Job | None:
        """Следующее задание. Пауза — ждёт (стоп прилетит через bot.sleep), цель или конец очереди — None."""
        if not self.available:
            return Job(number=self.progress.matches + 1)
        while True:
            answer = self._call("match.next", {}) or {}
            if answer.get("progress") is not None:
                self.progress = Progress.of(answer.get("progress"))
            if answer.get("go"):
                return Job.of(answer.get("job"), number=self.progress.matches + 1)
            reason, message = str(answer.get("reason") or ""), str(answer.get("message") or "")
            if not answer.get("wait"):
                self._log(f"очередь: {message or reason or 'матчей больше нет'}")
                return None
            self._sleep(POLL_SEC)

    def match(self, job: Job | None = None, id: str | None = None) -> PlayedMatch:
        """Матч как блок `with`. `id` — то, что показывает игра; без него SDK берёт `<запуск>-<номер>`."""
        return PlayedMatch(self, job, id)

    def report(self, id: str, result: str, trophies: int | None = None, place: int | None = None,
               duration: float | None = None, text: str = "", **data: Any) -> Report:
        """`match.result`: исход матча. Ответ говорит, засчитан ли он и каким стал счёт."""
        if result not in RESULTS:
            raise ValueError(f"исход матча — одно из {', '.join(RESULTS)}, а не {result!r}")
        params: dict[str, Any] = {"id": str(id), "result": result}
        if trophies is not None:
            params["trophies"] = int(trophies)
        if place is not None:
            params["place"] = int(place)
        if duration is not None:
            params["duration_sec"] = round(float(duration), 3)
        if text:
            params["text"] = str(text)[:500]
        if data:
            params["data"] = data
        if not self.available:
            return self._local_report(result, trophies)
        report = Report.of(self._call("match.result", params) or {})
        self.progress = report.progress
        return report

    def cancel(self, id: str, reason: str = "left", text: str = "") -> None:
        """`match.cancel`: матч не состоялся. Работает и после «Стоп»: это не ввод."""
        if reason not in CANCEL_REASONS:
            raise ValueError(f"причина отмены — одно из {', '.join(CANCEL_REASONS)}, а не {reason!r}")
        if not self.available:
            return
        params: dict[str, Any] = {"id": str(id), "reason": reason}
        if text:
            params["text"] = str(text)[:500]
        answer = self._call("match.cancel", params) or {}
        if answer.get("progress") is not None:
            self.progress = Progress.of(answer.get("progress"))

    # -------------------------------------------------------------- internals
    def _begin(self, game: PlayedMatch) -> int:
        job = game.job
        if not self.available:
            self._on_job(job)
            return job.number if job is not None else self.progress.matches + 1
        params: dict[str, Any] = {"id": game.id}
        if job is not None:
            params.update({"entry": job.entry, "hero": job.hero, "mode": job.mode, "profile": job.profile})
        answer = self._call("match.begin", params) or {}
        self._on_job(job)
        return int(answer.get("number") or (job.number if job is not None else 0))

    def _end(self, game: PlayedMatch) -> None:
        self._on_job(None)

    def _local_report(self, result: str, trophies: int | None) -> Report:
        """Хост без рабочего места: счёт ведёт сам бот, чтобы `self.series.progress` всё равно что-то значил."""
        counted = result in COUNTED
        self.progress = replace(
            self.progress,
            matches=self.progress.matches + (1 if counted else 0),
            wins=self.progress.wins + (1 if result == "win" else 0),
            losses=self.progress.losses + (1 if result == "loss" else 0),
            draws=self.progress.draws + (1 if result == "draw" else 0),
            unknown=self.progress.unknown + (0 if counted else 1),
            trophies=self.progress.trophies + (int(trophies) if counted and trophies else 0))
        return Report(counted=counted, progress=self.progress)

    def _log_failed_cancel(self, match_id: str, reason: str) -> None:
        self._log(f"матч {match_id}: отмена «{reason}» не дошла до приложения")

    def __repr__(self) -> str:
        return (f"<Series {self.id or '—'} {self.state} hold={self.hold or '—'} "
                f"matches={self.progress.matches} available={self.available}>")


def features_have(features: Any, name: str) -> bool:
    """Есть ли возможность в списке `hello.features`."""
    return isinstance(features, list) and name in [str(f) for f in features]


__all__ = ["Job", "PlayedMatch", "Progress", "Report", "Series", "CallError", "features_have", "POLL_SEC"]
