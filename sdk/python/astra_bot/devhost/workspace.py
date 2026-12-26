"""Рабочее место в dev-хосте: очередь, цели, история матчей (docs/WORKSPACE.md, разделы 3–5).

Это образец поведения для Astra Qt: те же правила проверяет docs/vectors/series.json на обеих сторонах.
Чистая логика без потоков: все ошибки — HostError, всё, что меняется, ложится на диск до ответа боту.

    history.jsonl   запись на матч, только дозапись; выигрывает последняя строка про этот id
    series.json     текущая серия: id, цель, очередь, пауза, набежавшие секунды (замена файла целиком)
"""
from __future__ import annotations

import json
import os
from pathlib import Path
import re
import secrets
import threading
import time
from functools import wraps
from typing import Any, Callable, Iterable

from ..manifest import Manifest
from .backends import HostError

HISTORY_NAME = "history.jsonl"
SERIES_NAME = "series.json"
MATCH_ID_RE = re.compile(r"^[0-9A-Za-z_.:-]{1,80}$")
ENTRY_RE = re.compile(r"^[0-9A-Za-z_.:-]{1,40}$")
OPEN = ""                       # результат матча, который идёт прямо сейчас
RESULTS = ("win", "loss", "draw", "unknown")
COUNTED = ("win", "loss", "draw")
RESOLVE_RESULTS = ("win", "loss", "draw", "unknown", "aborted")
CANCEL_REASONS = ("search_cancelled", "device_lost", "left", "stopped", "error")
GOAL_TYPES = ("matches", "wins", "trophies", "time")
HOLDS = ("", "after_match")
MAX_TROPHIES = 100000
MAX_COLLECTION_ITEMS = 500
COLLECTION_SOURCES = ("screen", "file", "manual")


def parse_goal(text: Any) -> dict[str, Any] | None:
    """`"matches:10"` или `{"type": "matches", "count": 10}` -> цель серии (или None)."""
    if not text:
        return None
    if isinstance(text, str):
        kind, _, count = text.partition(":")
        if kind not in GOAL_TYPES or not count.strip().isdigit():
            raise ValueError(f"цель — {'|'.join(GOAL_TYPES)}:<число>, а не {text!r}")
        return {"type": kind, "count": int(count)}
    if not isinstance(text, dict):
        raise ValueError("цель — объект {\"type\", \"count\"}")
    kind, count = text.get("type"), text.get("count")
    if kind not in GOAL_TYPES:
        raise ValueError(f"«type» цели — одно из {', '.join(GOAL_TYPES)}")
    if isinstance(count, bool) or not isinstance(count, int) or count <= 0:
        raise ValueError("«count» цели — целое число больше нуля")
    return {"type": str(kind), "count": int(count)}


def parse_queue(rows: Any) -> list[dict[str, Any]]:
    """Строки очереди: `"ember:duel,frost"` или список объектов `{entry, hero, mode, profile, goal}`."""
    if not rows:
        return []
    if isinstance(rows, str):
        rows = [{"hero": part.split(":")[0], "mode": (part.split(":") + [""])[1]}
                for part in rows.split(",") if part.strip()]
    queue: list[dict[str, Any]] = []
    for i, row in enumerate(rows):
        if not isinstance(row, dict):
            raise ValueError("строка очереди — объект {hero, mode, goal}")
        entry = str(row.get("entry") or f"q-{i + 1}")
        if not ENTRY_RE.match(entry):
            raise ValueError(f"«entry» строки очереди: {entry!r}")
        queue.append({"entry": entry, "hero": str(row.get("hero") or ""), "mode": str(row.get("mode") or ""),
                      "profile": str(row.get("profile") or ""), "goal": parse_goal(row.get("goal"))})
    return queue


def _locked(method: Callable[..., Any]) -> Callable[..., Any]:
    """The bot calls from the host thread while the user presses buttons on another one: one change at a time."""
    @wraps(method)
    def guarded(self: Any, *args: Any, **kwargs: Any) -> Any:
        with self._lock:
            return method(self, *args, **kwargs)
    return guarded


class SeriesHost:
    """Серия матчей одного бота: счёт считается из записей истории, отдельного счётчика нет."""

    def __init__(self, folder: str | Path, manifest: Manifest, clock: Callable[[], float] = time.monotonic, *,
                 goal: Any = None, queue: Any = None, profile: str = "", new_series: bool = False) -> None:
        self._lock = threading.RLock()
        self.folder = Path(folder)
        self.manifest = manifest
        self.clock = clock
        self.history: dict[str, dict[str, Any]] = {}
        self.order: list[str] = []
        self.collections: dict[str, dict[str, dict[str, Any]]] = {}
        self.rev = 0
        self.id = ""
        self.hold = ""
        self.goal: dict[str, Any] | None = None
        self.queue: list[dict[str, Any]] = []
        self.profile = profile
        self._base = clock()
        self._load()
        if goal is not None:
            self.goal = parse_goal(goal)
        if queue is not None:
            self.queue = parse_queue(queue)
        if profile:
            self.profile = profile
        space = manifest.workspace
        if not self.profile and space is not None and space.profiles:
            self.profile = space.profiles[0].id   # Astra Qt всегда называет выбранный профиль; dev-хост берёт первый
        if new_series or not self.id:
            self.new_series()
        else:
            self._save()

    # ------------------------------------------------------------- the disk
    @property
    def history_path(self) -> Path:
        return self.folder / HISTORY_NAME

    @property
    def series_path(self) -> Path:
        return self.folder / SERIES_NAME

    def _load(self) -> None:
        try:
            lines = self.history_path.read_text(encoding="utf-8").splitlines()
        except OSError:
            lines = []
        for line in lines:
            if not line.strip():
                continue
            try:
                record = json.loads(line)
            except ValueError:
                continue  # a half-written last line: the match before it is still intact
            if not isinstance(record, dict) or not isinstance(record.get("id"), str):
                continue
            if record["id"] not in self.history:
                self.order.append(record["id"])
            self.history[record["id"]] = record
        try:
            saved = json.loads(self.series_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return
        if not isinstance(saved, dict):
            return
        self.id = str(saved.get("id") or "")
        self.hold = str(saved.get("hold") or "")
        self.goal = saved.get("goal") if isinstance(saved.get("goal"), dict) else None
        self.queue = [row for row in (saved.get("queue") or []) if isinstance(row, dict)]
        self.profile = str(saved.get("profile") or self.profile)
        self.rev = int(saved.get("rev") or 0)
        self._base = self.clock() - float(saved.get("seconds") or 0.0)

    def _save(self) -> None:
        """series.json меняется целиком: пишем рядом и переставляем имя, чтобы не остаться без файла."""
        self.folder.mkdir(parents=True, exist_ok=True)
        data = {"version": 1, "id": self.id, "hold": self.hold, "goal": self.goal, "queue": self.queue,
                "profile": self.profile, "rev": self.rev, "seconds": round(self.seconds, 3)}
        tmp = self.series_path.with_name(SERIES_NAME + ".tmp")
        with tmp.open("w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, self.series_path)

    def _write(self, record: dict[str, Any]) -> None:
        """Запись матча — в конец history.jsonl, с flush и fsync: ответ боту идёт только после диска."""
        self.folder.mkdir(parents=True, exist_ok=True)
        if record["id"] not in self.history:
            self.order.append(record["id"])
        self.history[record["id"]] = record
        with self.history_path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")
            f.flush()
            os.fsync(f.fileno())

    # ------------------------------------------------------------ the state
    @property
    def seconds(self) -> float:
        """Секунды работы серии без пауз: их считает часы хоста."""
        return max(0.0, self.clock() - self._base)

    def records(self, series_id: str | None = None) -> list[dict[str, Any]]:
        sid = self.id if series_id is None else series_id
        return [self.history[i] for i in self.order if self.history[i].get("series") == sid]

    def progress(self, entry: str | None = None) -> dict[str, Any]:
        rows = [r for r in self.records() if entry is None or r.get("entry") == entry]
        counted = [r for r in rows if r.get("result") in COUNTED]
        return {"matches": len(counted),
                "wins": sum(1 for r in counted if r["result"] == "win"),
                "losses": sum(1 for r in counted if r["result"] == "loss"),
                "draws": sum(1 for r in counted if r["result"] == "draw"),
                "unknown": sum(1 for r in rows if r.get("result") == "unknown"),
                "trophies": sum(int(r.get("trophies") or 0) for r in counted),
                "seconds": int(self.seconds)}

    def unknown_ids(self) -> list[str]:
        return [r["id"] for r in self.records() if r.get("result") == "unknown"]

    def hold_now(self) -> str:
        """Пауза серии: сверка важнее «паузы после матча», иначе то, что выбрал пользователь."""
        return "review" if self.unknown_ids() else self.hold

    def open_record(self) -> dict[str, Any] | None:
        return next((r for r in self.records() if r.get("result") == OPEN), None)

    def goal_reached(self, goal: dict[str, Any] | None, progress: dict[str, Any]) -> bool:
        if not goal:
            return False
        kind, count = goal.get("type"), int(goal.get("count") or 0)
        if kind == "matches":
            return progress["matches"] >= count
        if kind == "wins":
            return progress["wins"] >= count
        if kind == "trophies":
            return progress["trophies"] >= count
        if kind == "time":
            return progress["seconds"] >= count * 60
        return False

    def row_done(self, row: dict[str, Any]) -> bool:
        goal = row.get("goal") or self.goal
        if not goal:
            return False
        return self.goal_reached(goal, self.progress(row["entry"]) if row.get("goal") else self.progress())

    def current_row(self) -> dict[str, Any] | None:
        return next((row for row in self.queue if not self.row_done(row)), None)

    @property
    def queue_finished(self) -> bool:
        return bool(self.queue) and all(self.row_done(row) for row in self.queue)

    @property
    def state(self) -> str:
        return "done" if self.goal_reached(self.goal, self.progress()) or self.queue_finished else "active"

    def series_state(self) -> dict[str, Any]:
        """Раздел 4 документа: то, что уходит боту в `hello.workspace` и в уведомлении `series`."""
        open_match = self.open_record()
        return {"id": self.id, "state": self.state, "hold": self.hold_now(), "goal": self.goal,
                "progress": self.progress(),
                "queue": [dict(row, progress=self.progress(row["entry"]), done=self.row_done(row))
                          for row in self.queue],
                "open_match": {"id": open_match["id"], "hero": open_match.get("hero", ""),
                               "mode": open_match.get("mode", ""),
                               "started_at": open_match.get("started_at", 0.0)} if open_match else None}

    @_locked
    def message(self) -> dict[str, Any]:
        return {"type": "series", "version": 1, "rev": self.rev, "profile": self.profile,
                "series": self.series_state()}

    def _changed(self) -> None:
        self.rev += 1
        self._save()

    # ------------------------------------------------------------ the calls
    _granted = False    # `next` has allowed one match that has not begun yet

    @_locked
    def next(self) -> dict[str, Any]:
        """`match.next`: задание или отказ с причиной (`goal`, `empty`, `after_match`, `review`)."""
        self._granted = False
        stale = self.open_record()
        if stale is not None:  # a match left open by a crashed run never counts (docs/WORKSPACE.md, раздел 4)
            self._write(dict(stale, result="aborted", reason="stale", ended_at=time.time()))
            self._changed()
        progress = self.progress()
        if self.goal_reached(self.goal, progress):
            return {"go": False, "reason": "goal", "wait": False, "message": "Цель серии достигнута",
                    "progress": progress}
        hold = self.hold_now()
        if hold == "review":
            return {"go": False, "reason": "review", "wait": True, "progress": progress,
                    "message": "Нужна сверка: укажите исход матча в «Истории»"}
        if self.queue_finished:
            return {"go": False, "reason": "empty", "wait": False, "progress": progress,
                    "message": "Очередь закончилась"}
        if hold:
            return {"go": False, "reason": "after_match", "wait": True, "progress": progress,
                    "message": "Пауза после матча"}
        self._granted = True             # this match may begin even if the user presses the pause while it is searched
        row = self.current_row() or {}
        return {"go": True, "progress": progress,
                "job": {"entry": row.get("entry", ""), "hero": row.get("hero", ""), "mode": row.get("mode", ""),
                        "profile": row.get("profile") or self.profile, "settings": {},
                        "number": progress["matches"] + 1}}

    @_locked
    def begin(self, params: dict[str, Any]) -> dict[str, Any]:
        """`match.begin`: записывает «идёт» на диск и отвечает номером матча в серии."""
        match_id = self._match_id(params)
        record = self.history.get(match_id)
        if record is not None and record.get("result") == OPEN:
            return {"number": int(record.get("number") or 0)}          # the answer was lost: say it again
        granted, self._granted = self._granted, False   # разрешение одно: отказ его тоже тратит, дальше снова match.next
        if record is not None:
            raise HostError("duplicate", f"матч «{match_id}» уже есть в истории")
        hold = self.hold_now()
        if hold == "review":
            raise HostError("review", "матч без исхода ждёт сверки в «Истории»")
        if hold and not granted:
            raise HostError("hold", "пауза после матча: новый матч не начинается")
        stale = self.open_record()
        if stale is not None:
            self._write(dict(stale, result="unknown", reason="replaced", ended_at=time.time()))
            self._changed()
            raise HostError("review", f"прошлый матч «{stale['id']}» остался без исхода: нужна сверка")
        entry = str(params.get("entry") or "")
        if entry and not any(row["entry"] == entry for row in self.queue):
            raise HostError("bad_params", f"в очереди нет строки «{entry}»")
        progress = self.progress()
        if not granted and (self.goal_reached(self.goal, progress) or self.queue_finished):
            raise HostError("limit_reached", "цель серии достигнута, новый матч не начинается")
        row = next((r for r in self.queue if r["entry"] == entry), None) or {}
        number = progress["matches"] + 1
        self._write({"id": match_id, "series": self.id, "number": number, "entry": entry,
                     "hero": str(params.get("hero") or row.get("hero") or ""),
                     "mode": str(params.get("mode") or row.get("mode") or ""),
                     "profile": str(params.get("profile") or row.get("profile") or self.profile),
                     "result": OPEN, "started_at": time.time()})
        self._changed()
        return {"number": number}

    @_locked
    def result(self, params: dict[str, Any]) -> dict[str, Any]:
        """`match.result`: исход матча. Повтор ничего не меняет, другой исход — `conflict`."""
        match_id = self._match_id(params)
        result = params.get("result")
        if result not in RESULTS:
            raise HostError("bad_params", f"«result» — одно из {', '.join(RESULTS)}")
        trophies = self._number(params, "trophies", -MAX_TROPHIES, MAX_TROPHIES)
        place = self._number(params, "place", 1, 1000)
        record = self.history.get(match_id)
        if record is None:
            raise HostError("unknown_match", f"матча «{match_id}» в истории нет")
        counted = duplicate = conflict = False
        if record.get("result") == result and record.get("result") != OPEN:
            duplicate = True                                    # the same screen was read twice
        elif record.get("result") in COUNTED:
            duplicate = conflict = True
            self._write(dict(record, conflict=True))
        else:
            counted = result in COUNTED
            update = dict(record, result=result, ended_at=time.time())
            if trophies is not None:
                update["trophies"] = trophies
            if place is not None:
                update["place"] = place
            if params.get("duration_sec") is not None:
                update["duration_sec"] = float(params["duration_sec"])
            if params.get("text"):
                update["text"] = str(params["text"])[:500]
            if isinstance(params.get("data"), dict):
                update["data"] = params["data"]
            update.pop("conflict", None)
            self._write(update)
            self._changed()
        progress = self.progress()
        return {"counted": counted, "duplicate": duplicate, "conflict": conflict,
                "goal_reached": self.state == "done", "hold": self.hold_now() != "", "progress": progress}

    @_locked
    def cancel(self, params: dict[str, Any]) -> dict[str, Any]:
        """`match.cancel`: матч не состоялся (`aborted`). Засчитанный матч отмена уже не трогает."""
        match_id = self._match_id(params)
        reason = str(params.get("reason") or "left")
        if reason not in CANCEL_REASONS:
            raise HostError("bad_params", f"«reason» — одно из {', '.join(CANCEL_REASONS)}")
        record = self.history.get(match_id)
        if record is None:
            raise HostError("unknown_match", f"матча «{match_id}» в истории нет")
        if record.get("result") == OPEN:
            update = dict(record, result="aborted", reason=reason, ended_at=time.time())
            if params.get("text"):
                update["text"] = str(params["text"])[:500]
            self._write(update)
            self._changed()
        return {"progress": self.progress(), "hold": self.hold_now() != ""}

    @_locked
    def collection_update(self, params: dict[str, Any]) -> dict[str, Any]:
        """`collection.update`: новые значения элементов. Astra Qt кладёт их в свою базу, dev-хост — в память."""
        name = str(params.get("collection") or "")
        space = self.manifest.workspace
        if space is None or space.collection(name) is None:
            raise HostError("unsupported", f"бот не объявил коллекцию «{name}» в манифесте")
        source = str(params.get("source") or "screen")
        if source not in COLLECTION_SOURCES:
            raise HostError("bad_params", f"«source» — одно из {', '.join(COLLECTION_SOURCES)}")
        items = params.get("items")
        if not isinstance(items, list):
            raise HostError("bad_params", "«items» — список элементов")
        if len(items) > MAX_COLLECTION_ITEMS:
            raise HostError("bad_params", f"не больше {MAX_COLLECTION_ITEMS} элементов за вызов")
        store = self.collections.setdefault(name, {})
        updated = 0
        for item in items:
            if not isinstance(item, dict) or not isinstance(item.get("id"), str) or not item["id"]:
                raise HostError("bad_params", "элемент коллекции — {\"id\", \"values\"}")
            row = store.setdefault(item["id"], {"id": item["id"], "name": "", "values": {}, "source": source})
            row["source"] = source
            if item.get("name"):
                row["name"] = str(item["name"])[:60]
            for key, value in (item.get("values") or {}).items():
                if value is None:
                    row["values"].pop(key, None)
                else:
                    row["values"][key] = value
            updated += 1
        return {"updated": updated}

    # ------------------------------------------------------- the user's side
    @_locked
    def set_hold(self, value: str) -> None:
        """«Пауза после матча» (`after_match`) или снятие паузы («»)."""
        if value not in HOLDS:
            raise ValueError(f"пауза — одно из {HOLDS}")
        self.hold = value
        self._changed()

    @_locked
    def resolve(self, match_id: str, result: str) -> None:
        """Пользователь указал исход матча в «Истории» (в том числе `aborted` — «не считать»)."""
        if result not in RESOLVE_RESULTS:
            raise ValueError(f"исход — одно из {', '.join(RESOLVE_RESULTS)}")
        record = self.history.get(str(match_id))
        if record is None:
            raise ValueError(f"матча «{match_id}» в истории нет")
        self._write(dict(record, result=result, source="user", ended_at=time.time()))
        self._changed()

    @_locked
    def new_series(self, goal: Any = None, queue: Any = None) -> str:
        """Новая серия: история остаётся на месте, счёт с нуля, id матчей по-прежнему уникальны.

        Цель и очередь сохраняются, пока им не передали замену: «начать заново» — это тот же план сначала.
        """
        self.id = "s-" + secrets.token_hex(3)
        self.hold = ""
        self._base = self.clock()
        if goal is not None:
            self.goal = parse_goal(goal)
        if queue is not None:
            self.queue = parse_queue(queue)
        self._changed()
        return self.id

    @_locked
    def set_queue(self, queue: Iterable[Any]) -> None:
        self.queue = parse_queue(list(queue))
        self._changed()

    @_locked
    def set_goal(self, goal: Any) -> None:
        self.goal = parse_goal(goal)
        self._changed()

    @_locked
    def set_profile(self, profile: str) -> None:
        self.profile = str(profile or "")
        self._changed()

    # -------------------------------------------------------------- helpers
    def _match_id(self, params: dict[str, Any]) -> str:
        match_id = params.get("id")
        if not isinstance(match_id, str) or not MATCH_ID_RE.match(match_id):
            raise HostError("bad_params", "«id» матча: до 80 символов из 0-9 A-Z a-z _ . : -")
        return match_id

    def _number(self, params: dict[str, Any], key: str, low: int, high: int) -> int | None:
        value = params.get(key)
        if value is None:
            return None
        if isinstance(value, bool) or not isinstance(value, int):
            raise HostError("bad_params", f"«{key}» — целое число")
        if not low <= value <= high:
            raise HostError("bad_params", f"«{key}» — от {low} до {high}")
        return int(value)

    def __repr__(self) -> str:
        return f"<SeriesHost {self.id} {self.state} records={len(self.history)} folder={self.folder}>"
