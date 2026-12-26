"""The `Bot` base class and the runtime that connects it to its host (Astra Qt or `astra-bot run`).

    from astra_bot import Bot, run, vision

    class CoinBot(Bot):
        def loop(self):
            frame = self.device.frame()
            coin = vision.find(frame, "templates/coin.png")
            if coin:
                self.device.tap(coin)
                self.status("Собираю", coins=self.counter("coins"))
            self.sleep(0.5)

    if __name__ == "__main__":
        run(CoinBot)
"""
from __future__ import annotations

import base64
from collections import deque
from dataclasses import replace
import logging
import os
from pathlib import Path
import secrets
import sys
import threading
import time
import traceback
from types import MappingProxyType
from typing import Any, Callable, Mapping

from . import _build, vision
from .controls import Controls, Keys, Mouse
from .device import Device
from .errors import (EXIT_DEVICE_LOST, EXIT_ERROR, EXIT_LICENCE, EXIT_OK, EXIT_PROTOCOL, CallError, DeviceLost,
                     Stopped)
from .frame import Frame, Match
from .hours import ANSWER_SEC, RETRY_SEC, NoHours, Plan, Play, plan_of
from .licence import TicketGuard
from .manifest import Manifest, read as read_manifest
from .protocol import PROTOCOL_VERSION, Connection
from .screen import Screen, aspect_problem
from .series import Job, Series, features_have
from .tools import AppTools, Bridge
from .ui import Ui, UiEvent
from .workspace import Action, Behaviours, Clip, Regions, Roster

SDK_NAME = "astra-bot-python"
SDK_VERSION = "1.3.0"
#: what this SDK can do (`ready.features`, docs/WORKSPACE.md, раздел 1)
SDK_FEATURES = ["workspace/1"]
HELLO_TIMEOUT = 20.0
LICENCE_TIMEOUT = 30.0
if not _build.VERIFIED and os.environ.get("ASTRA_BOT_LICENCE_TIMEOUT"):  # tests only; verified builds keep 30 s
    LICENCE_TIMEOUT = max(0.5, min(LICENCE_TIMEOUT, float(os.environ["ASTRA_BOT_LICENCE_TIMEOUT"])))
STATUS_MIN_INTERVAL = 0.2
PASS_GRACE_SEC = 60.0      # a renewal may be a little late
#: пока бот держит палец, хост должен слышать его хотя бы раз в 2 с (иначе через 5 с отпустит пальцы сам)
ALIVE_EVERY = 2.0
if not _build.VERIFIED and os.environ.get("ASTRA_BOT_ALIVE_EVERY"):  # tests only
    ALIVE_EVERY = max(0.05, min(ALIVE_EVERY, float(os.environ["ASTRA_BOT_ALIVE_EVERY"])))

log = logging.getLogger("astra_bot")


class Bot:
    """Subclass it and implement `loop()`. Everything else is optional.

    Available in every hook: self.device, self.app, self.ui, self.bridge, self.settings, self.mode, self.log,
    self.keys and self.mouse (play with keys and the mouse by a button layout, docs/dev/03-api.md),
    self.screen (coordinates of one phone on every screen, docs/dev/13-any-screen.md),
    self.data_dir, self.manifest, self.run_kind ("test" or "verified"), self.plan (the player's subscription).
    With a `workspace` in the manifest there is also self.series (the queue of matches), self.collections
    (heroes and the like), self.profile and self.behaviour() (docs/WORKSPACE.md).
    """

    #: profile id -> class or factory of the behaviour for it (`self.behaviour()` makes one instance per profile)
    profiles: dict[str, Any] = {}

    # Set by the runtime before on_start().
    device: Device
    app: AppTools
    keys: Keys
    mouse: Mouse
    screen: Screen
    ui: Ui
    bridge: Bridge
    manifest: Manifest
    settings: Mapping[str, Any]
    mode: str
    data_dir: Path
    run_kind: str
    run_id: str
    host: dict[str, Any]
    series: Series
    collections: Mapping[str, Roster]

    def __init__(self) -> None:
        self.log = logging.getLogger("bot")
        self._rt: _Runtime | None = None
        self._counters: dict[str, float] = {}
        self.series = Series(lambda *a, **k: {}, time.sleep)
        self.collections = MappingProxyType({})
        self._controls: Controls | None = None      # клавиши и мышь: появляются вместе с устройством

    # ----------------------------------------------------------------- hooks
    def on_start(self) -> None:
        """Called once before the first loop()."""

    def loop(self) -> bool | None:
        """Called again and again until the bot is stopped. Return False to finish the run."""
        raise NotImplementedError("implement loop() in your Bot subclass")

    def on_stop(self, reason: str) -> None:
        """Called once at the end (stop button, licence, error, loop() returned False).

        A bot with a `workspace` has no input here any more (the host closed it with the `stop` message): taps are
        skipped. Older bots may still tap. `self.sleep()` waits at most 2 s at a time; the host gives 15 s in all.
        Every `reason` is listed in docs/dev/03-api.md.
        """

    def on_settings(self, changed: dict[str, Any]) -> None:
        """The user changed settings while the bot runs. `self.settings` already has the new values."""

    def on_ui(self, event: UiEvent) -> None:
        """The user touched a widget of one of your panels (self.ui): a `change` of a value or a button `click`.

        `self.ui` already holds the new value (`self.ui.value(event.panel, event.id)`), so a bot that only reads
        values in loop() needs no hook at all.
        """

    def on_pause(self) -> None:
        """The user took the phone (input is blocked until on_resume)."""

    def on_resume(self) -> None:
        """The user gave the phone back."""

    def on_series(self, state: Series) -> None:
        """The queue, the goal or the pause of the series changed. `state` is `self.series` (docs/WORKSPACE.md)."""

    def on_action(self, action: Action) -> str | None:
        """The user pressed a button of the workspace (`workspace.actions`).

        `action.items` are the heroes they had selected. Return a string to show it as the answer; an exception
        becomes «не получилось» in the app and a line in the log, and the bot goes on working.
        """

    def on_clip(self, clip: Clip) -> None:
        """A video clip was started, saved or failed (`clip.event`, `clip.match`)."""

    # --------------------------------------------------------------- helpers
    @property
    def stopping(self) -> bool:
        return self._rt is not None and self._rt.stop_requested.is_set()

    @property
    def paused(self) -> bool:
        return self._rt is not None and self._rt.paused.is_set()

    def sleep(self, seconds: float) -> None:
        """Wait without blocking stop: raises Stopped as soon as the bot is asked to stop."""
        if self._rt is None:
            time.sleep(seconds)
            return
        self._rt.sleep(seconds)

    def wait_until(self, predicate: Callable[[], Any], timeout: float, interval: float = 0.25) -> bool:
        """Call `predicate` every `interval` s until it returns something true (True) or `timeout` passes (False)."""
        deadline = time.monotonic() + timeout
        while True:
            if predicate():
                return True
            if time.monotonic() >= deadline:
                return False
            self.sleep(min(interval, max(0.0, deadline - time.monotonic())))

    def wait_for(self, template: Any, timeout: float = 10.0, threshold: float = 0.85,
                 region: tuple[float, float, float, float] | None = None, interval: float = 0.3) -> Match | None:
        """Take frames until the template appears (Match) or `timeout` passes (None)."""
        deadline = time.monotonic() + timeout
        while True:
            hit = vision.find(self.device.frame(), template, threshold, region)
            if hit is not None or time.monotonic() >= deadline:
                return hit
            self.sleep(interval)

    def tap_template(self, template: Any, timeout: float = 0.0, threshold: float = 0.85,
                     region: tuple[float, float, float, float] | None = None) -> bool:
        """Find the template (waiting up to `timeout` s) and tap its centre. True if tapped."""
        hit = self.wait_for(template, timeout, threshold, region) if timeout > 0 else \
            vision.find(self.device.frame(), template, threshold, region)
        if hit is None:
            return False
        self.device.tap(hit)
        return True

    def status(self, state: str | None = None, **fields: Any) -> None:
        """Update the bot card in Astra Qt: a state line and named values (see status_fields in the manifest)."""
        if self._rt is not None:
            self._rt.status(state, fields)

    def event(self, kind: str, text: str = "", **data: Any) -> None:
        """Add a row to the bot's history (lap finished, item found, error...).

        Values are converted like in `status()`: numpy numbers, paths, sets and other objects become text.
        """
        if self._rt is not None:
            self._rt.event(str(kind)[:40], str(text)[:500], data)

    def counter(self, name: str, add: float = 0) -> float:
        """Simple named counter: self.counter("coins", 1) adds one and returns the total."""
        self._counters[name] = self._counters.get(name, 0) + add
        value = self._counters[name]
        return int(value) if float(value).is_integer() else value

    def preview(self, image: Frame | Any, max_side: int = 640) -> None:
        """Show a picture (for example the frame with your debug boxes) in the bot card. Cheap when nobody looks."""
        if self._rt is not None:
            self._rt.preview(image, max_side)

    def thread(self, fn: Callable[..., Any], *args: Any, name: str | None = None,
               daemon: bool = True) -> threading.Thread:
        """Запустить работу в отдельном потоке: «Стоп» он переживает тихо, ошибку пишет в журнал и запуск не роняет.

            self.thread(self.watch_chat)        # вернёт Thread; хуки бота всё равно идут в потоке loop()
        """
        title = name or getattr(fn, "__name__", "thread")

        def body() -> None:
            try:
                fn(*args)
            except Stopped:
                pass                 # запуск закончился — это не ошибка потока
            except Exception as exc:  # noqa: BLE001 - упавший поток не должен заканчивать запуск
                self.log.error("поток «%s» упал: %s", title, exc, exc_info=True)

        worker = threading.Thread(target=body, name=title, daemon=daemon)
        worker.start()
        return worker

    # ------------------------------------------------------- the workspace
    @property
    def profile(self) -> str:
        """Профиль поведения, выбранный пользователем (во время матча с заданием — профиль задания)."""
        return "" if self._rt is None else self._rt.profile_id()

    def behaviour(self) -> Any:
        """Экземпляр поведения для текущего профиля из `profiles` класса бота (создаётся один раз)."""
        if self._rt is None:
            return Behaviours(type(self).profiles, self).get("")
        return self._rt.behaviours.get(self.profile)

    def regions(self, items: Any, ttl_ms: int = 1500) -> bool:
        """Рамки поверх превью в «Обзоре»: Match, (подпись, прямоугольник) или {"label", "x", "y", "w", "h"}."""
        return False if self._rt is None else self._rt.regions.show(items, ttl_ms)

    # ------------------------------------------------ the player's plan
    @property
    def plan(self) -> Plan:
        """The player's subscription: self.plan.id, .choose({...}), .left and .extra_left in seconds (None: unlimited)."""
        return Plan() if self._rt is None else self._rt.plan()

    def play(self, level: str | None = None) -> Play:
        """Ask for the pass for one match; hours are counted until its end:

            with self.play("max") as game:
                self.play_one_match(game.level)

        Waits for the answer of the server. Raises NoHours when the hours are used up or the server does not answer.
        `level` is the one the player has chosen; `game.level` may be lower, that is what the plan gives.
        """
        return Play(None, "", level) if self._rt is None else self._rt.play_begin(level)

    def stop(self, reason: str = "finished", code: int = EXIT_OK) -> None:
        """End the run from bot code."""
        if self._rt is not None:
            self._rt.request_stop(reason, code)
        raise Stopped(reason, code)


def _plain(value: Any) -> Any:
    """Значение для json: числа, строки и булевы как есть, остальное (numpy, Path, set, свой класс) — текстом."""
    return value if isinstance(value, (int, float, str, bool)) or value is None else str(value)


class _HostLogHandler(logging.Handler):
    LEVELS = {logging.DEBUG: "debug", logging.INFO: "info", logging.WARNING: "warn", logging.ERROR: "error",
              logging.CRITICAL: "error"}
    MASK = "•••"

    def __init__(self, conn: Connection, secrets_of: Callable[[], tuple[str, ...]] | None = None) -> None:
        super().__init__(logging.DEBUG)
        self._conn = conn
        self._secrets = secrets_of or (lambda: ())

    def emit(self, record: logging.LogRecord) -> None:
        try:
            text = record.getMessage()
            if record.exc_info:
                text += "\n" + "".join(traceback.format_exception(*record.exc_info)).rstrip()
            for value in self._secrets():  # `secret` settings never reach the journal (docs/WORKSPACE.md, раздел 2)
                if len(value) > 2:
                    text = text.replace(value, self.MASK)
            level = self.LEVELS.get(record.levelno, "info" if record.levelno < logging.WARNING else "error")
            self._conn.send({"type": "log", "level": level, "text": text[:20000], "ts": record.created,
                             "logger": record.name})
        except Exception:  # noqa: BLE001
            pass


class _Runtime:
    def __init__(self, bot_cls: type[Bot], folder: Path) -> None:
        self.bot_cls = bot_cls
        self.folder = folder
        self.stop_requested = threading.Event()
        self.paused = threading.Event()
        self.resumed = threading.Event()
        self.resumed.set()
        self.hello: dict[str, Any] | None = None
        self.hello_event = threading.Event()
        self.stop_reason = "stop"
        self.stop_code = EXIT_OK
        self.guard: TicketGuard | None = None
        self.nonce = secrets.token_urlsafe(24)
        self.game: Play | None = None        # the match that runs now
        self.games = 0
        self.refused = ""                    # why the server gives no tickets any more, a text for the player
        self.early_tickets: list[dict[str, Any]] = []
        self.pending: deque[tuple[str, Any]] = deque()
        self.pending_lock = threading.Lock()
        #: поток, в котором идёт run(): только он вызывает хуки бота (остальные ждут и смотрят на «Стоп»)
        self.bot_thread = threading.get_ident()
        self.alive_last = 0.0
        self.in_on_stop = False
        self.preview_on = False
        self.preview_interval = 0.5
        self.preview_last = 0.0
        self.status_state: str | None = None
        self.status_fields: dict[str, Any] = {}
        self.status_last = 0.0
        self.status_dirty = False
        self.manifest: Manifest | None = None
        self.settings: dict[str, Any] = {}
        self.bot: Bot | None = None
        self.features: list[str] = []
        self.input_closed = False            # the host said `stop` with `input: "closed"`
        self.job: Job | None = None          # the job of the match that runs now
        self.series: Series | None = None
        self.behaviours = Behaviours({}, None)
        self.regions = Regions(lambda message: None, lambda: (0, 0))
        out = sys.stdout.buffer
        sys.stdout = sys.stderr  # print() in bot code must never corrupt the protocol stream
        self.conn = Connection(sys.stdin.buffer, out, name="bot")

    # ------------------------------------------------------------- messages
    def on_message(self, message: dict[str, Any]) -> None:
        kind = message.get("type")
        if kind == "hello":
            if self.hello is None:
                self.hello = message
                self.hello_event.set()
        elif kind == "licence":
            if self.guard is None:
                self.early_tickets.append(message)
                del self.early_tickets[:-4]
            else:
                self._accept_ticket(message)
        elif kind == "stop":
            if message.get("input") == "closed":
                self.input_closed = True
            self.request_stop(str(message.get("reason") or "stop"),
                              EXIT_LICENCE if message.get("reason") == "licence" else EXIT_OK)
        elif kind == "series":
            if self.series is not None:
                self.series.apply(message)   # the state is fresh at once; the hook waits for the bot thread
            with self.pending_lock:
                self.pending.append(("series", message))
        elif kind == "action":
            with self.pending_lock:
                self.pending.append(("action", message))
        elif kind == "clip":
            with self.pending_lock:
                self.pending.append(("clip", message))
        elif kind == "settings":
            with self.pending_lock:
                self.pending.append(("settings", message.get("values") or {}))
        elif kind == "ui":
            with self.pending_lock:
                self.pending.append(("ui", message))
        elif kind == "pause":
            self.paused.set()
            self.resumed.clear()
            with self.pending_lock:
                self.pending.append(("pause", None))
        elif kind == "resume":
            self.paused.clear()
            self.resumed.set()
            with self.pending_lock:
                self.pending.append(("resume", None))
        elif kind == "preview":
            self.preview_on = bool(message.get("on"))
            fps = float(message.get("fps") or 2)
            self.preview_interval = 1.0 / min(max(fps, 0.2), 15.0)

    def on_close(self) -> None:
        if self.hello is None:
            self.request_stop("host_gone", EXIT_PROTOCOL)
        else:
            self.request_stop("host_gone", EXIT_OK)
        self.hello_event.set()

    def _accept_ticket(self, message: dict[str, Any]) -> None:
        assert self.guard is not None
        error = message.get("error")
        if isinstance(error, dict):
            # The server gives no more tickets (docs/PROTOCOL.md). There is no signature: this can only end the work sooner.
            self.refused = str(error.get("message") or "Сервер Astra не подтвердил лицензию")[:500]
            log.warning("%s", self.refused)
            return
        problem = self.guard.update(str(message.get("payload") or ""), str(message.get("signature") or ""))
        if problem:
            log.warning("licence refused: %s", problem)
        else:
            self.refused = ""

    def request_stop(self, reason: str, code: int) -> None:
        if not self.stop_requested.is_set():
            self.stop_reason, self.stop_code = reason, code
            self.stop_requested.set()
        self.resumed.set()
        if self.guard is not None:
            self.guard.interrupt()

    # ------------------------------------------------------ hours and matches
    def plan(self) -> Plan:
        """The plan of the newest ticket; while a match runs its hours go down by themselves."""
        if self.guard is None:
            return Plan()
        ticket, game = self.guard.data, self.game
        plan = plan_of(ticket)
        if game is None or (ticket.get("pass") or {}).get("match") != game.id:
            return plan
        passed = max(0.0, self.guard.now() - float(ticket.get("issued_at") or 0))
        if game.extra:
            return replace(plan, extra_left=max(0.0, plan.extra_left - passed))
        return plan if plan.left is None else replace(plan, left=max(0.0, plan.left - passed))

    def play_begin(self, level: str | None) -> Play:
        if self.game is not None:
            self.game.end()
        self.check()
        assert self.guard is not None
        self.games += 1
        play = Play(self, f"m{self.games}-{secrets.token_hex(4)}", level)
        if self.guard.kind == "test" and "plan" not in self.guard.data:
            return play  # an Astra Qt that knows no plans yet runs test bots without limits
        self.game = play
        self.refused = ""  # asked anew: the answer may be another one by now
        asked, started = float("-inf"), time.monotonic()
        while True:
            ticket = self.guard.data
            answer, refusal = ticket.get("pass") or {}, ticket.get("denied") or {}
            if answer.get("match") == play.id:
                play.level, play.extra = answer.get("level") or level, bool(answer.get("extra"))
                play.began = time.monotonic()
                return play
            if refusal.get("match") == play.id:
                play.end()   # `begin` уже ушёл: партию надо закрыть, иначе для хоста она так и идёт
                raise NoHours("no_hours", str(refusal.get("message") or "Часы бота по тарифу закончились"))
            if self.refused:
                play.end()
                raise NoHours("refused", self.refused)
            now = time.monotonic()
            if now - started >= ANSWER_SEC:
                play.end()
                raise NoHours("offline", "Сервер Astra не ответил. Новая партия не начата")
            if now - asked >= RETRY_SEC:
                asked = now
                self.conn.send({"type": "match", "state": "begin", "id": play.id, "level": level or ""})
            try:
                self.sleep(0.1)
            except BaseException:
                play.end()
                raise

    def play_end(self, play: Play) -> None:
        if self.game is play:
            self.game = None
            self.conn.send({"type": "match", "state": "end", "id": play.id})

    def hours_over(self) -> bool:
        """A bot that works without matches (`unit`: time) stops when its pass is not renewed."""
        if self.guard is None or self.game is None:
            return False
        ticket = self.guard.data
        if (ticket.get("plan") or {}).get("unit") != "time":
            return False
        answer = ticket.get("pass") or {}
        until = float(answer.get("until") or 0) if answer.get("match") == self.game.id else 0.0
        return self.guard.now() > until + PASS_GRACE_SEC and time.monotonic() - self.game.began > PASS_GRACE_SEC

    def enforce(self) -> None:
        """Ask the bot to stop when its licence or its hours have ended."""
        if self.guard is None or self.stop_requested.is_set():
            return
        if not self.guard.valid():
            self.request_stop("licence", EXIT_LICENCE)
        elif self.hours_over():
            self.request_stop("no_hours", EXIT_LICENCE)

    # ------------------------------------------------------- the workspace
    def profile_id(self) -> str:
        """Профиль задания, пока идёт матч с заданием; иначе тот, что выбран в приложении."""
        if self.job is not None and self.job.profile:
            return self.job.profile
        return self.series.profile if self.series is not None else ""

    def secret_values(self) -> tuple[str, ...]:
        """Значения настроек с «secret»: журнал показывает вместо них ••• (docs/WORKSPACE.md, раздел 2)."""
        if self.manifest is None:
            return ()
        return tuple(str(self.settings.get(s.key) or "") for s in self.manifest.settings if s.secret)

    def apply_settings(self) -> None:
        """`bot.settings`: обычные настройки, а во время матча с заданием — настройки задания."""
        if self.bot is None:
            return
        values = dict(self.settings)
        if self.job is not None and self.job.settings and self.manifest is not None:
            values = self.manifest.coerce_settings({**values, **dict(self.job.settings)})
        self.bot.settings = MappingProxyType(values)

    def job_changed(self, job: Job | None) -> None:
        self.job = job
        self.apply_settings()

    def run_action(self, bot: Bot, message: dict[str, Any]) -> None:
        """Кнопка рабочего места: ответ `action_result` SDK отправляет сам, ошибка бота его не роняет."""
        action = Action.of(message)
        ok, text = True, ""
        try:
            answer = bot.on_action(action)
            text = str(answer)[:300] if isinstance(answer, str) else ""
        except Stopped:
            # Кнопка в приложении не должна ждать ответа вечно: сначала ответ, потом остановка.
            self.conn.send({"type": "action_result", "token": action.token, "ok": False,
                            "text": "бот останавливается"})
            raise
        except Exception as exc:  # noqa: BLE001 - a broken action must not end the run
            ok, text = False, f"{type(exc).__name__}: {exc}"[:300]
            logging.getLogger("bot").error("действие «%s» не выполнено: %s", action.id, exc, exc_info=True)
        self.conn.send({"type": "action_result", "token": action.token, "ok": ok, "text": text})

    # ---------------------------------------------------------------- timing
    def service(self, bot: Bot) -> None:
        """Run queued host callbacks on the bot thread; flush status; enforce licence and stop."""
        if threading.get_ident() != self.bot_thread:
            # Хуки вызывает только поток run(): чужой поток (`self.thread(...)`) лишь смотрит на «Стоп».
            self.enforce()
            if self.stop_requested.is_set() and not self.in_on_stop:
                raise Stopped(self.stop_reason, self.stop_code)
            return
        while True:
            with self.pending_lock:
                if not self.pending:
                    break
                kind, value = self.pending.popleft()
            if kind == "settings" and self.manifest is not None:
                new = self.manifest.coerce_settings(value)
                changed = {k: v for k, v in new.items() if self.settings.get(k) != v}
                self.settings = new
                self.apply_settings()
                if changed:
                    bot.on_settings(changed)
            elif kind == "ui":
                event = bot.ui._dispatch(value)
                if event is not None:
                    bot.on_ui(event)
            elif kind == "pause":
                bot.on_pause()
            elif kind == "resume":
                if not self.stop_requested.is_set():
                    bot.device.press_open()   # пальцы открытых блоков `with finger(...)` хост отпустил на паузе
                bot.on_resume()
            elif kind == "series":
                bot.on_series(bot.series)
            elif kind == "action":
                self.run_action(bot, value)
            elif kind == "clip":
                bot.on_clip(Clip.of(value))
        if self.status_dirty and time.monotonic() - self.status_last >= STATUS_MIN_INTERVAL:
            self._send_status()
        self.enforce()
        if self.stop_requested.is_set() and not self.in_on_stop:
            raise Stopped(self.stop_reason, self.stop_code)
        if bot._controls is not None and not self.paused.is_set():
            bot._controls.pulse()

    def keep_alive(self) -> None:
        """Пока бот держит палец, хост должен слышать его хотя бы раз в 2 с, иначе отпустит пальцы сам.

        Сообщение `alive` ни один хост не разбирает: любая строка от бота — уже признак жизни (docs/PROTOCOL.md).
        """
        bot = self.bot
        if bot is None or self.in_on_stop or self.paused.is_set() or not bot.device.holding:
            return
        now = time.monotonic()
        if now - self.alive_last < ALIVE_EVERY:
            return
        self.alive_last = now
        self.conn.send({"type": "alive"})

    def sleep(self, seconds: float) -> None:
        if self.in_on_stop:
            time.sleep(max(0.0, min(seconds, 2.0)))
            return
        deadline = time.monotonic() + max(0.0, seconds)
        while True:
            self.service(self.bot)
            self.keep_alive()
            left = deadline - time.monotonic()
            if left <= 0:
                if not self.paused.is_set():
                    return
                self.resumed.wait(0.2)  # paused: the sleep ends only after the user gives the phone back
                continue
            self.stop_requested.wait(min(left, 0.2))

    def check(self) -> None:
        """Before every frame call: a stop or an ended licence raises (no waiting)."""
        if self.in_on_stop:
            return
        self.enforce()
        if self.stop_requested.is_set():
            raise Stopped(self.stop_reason, self.stop_code)

    def gate(self) -> None:
        """Before every input call: stop or an ended licence raises, pause waits."""
        if self.in_on_stop:
            return
        self.check()
        while self.paused.is_set() and not self.stop_requested.is_set():
            self.resumed.wait(0.2)
        if self.stop_requested.is_set():
            raise Stopped(self.stop_reason, self.stop_code)

    def wait_resume(self, timeout: float) -> bool:
        return self.resumed.wait(timeout) and not self.paused.is_set()

    # ---------------------------------------------------------------- output
    def status(self, state: str | None, fields: dict[str, Any]) -> None:
        if state is not None:
            self.status_state = str(state)[:120]
        for key, value in fields.items():
            self.status_fields[str(key)[:40]] = _plain(value)
        self.status_dirty = True
        if time.monotonic() - self.status_last >= STATUS_MIN_INTERVAL:
            self._send_status()

    def _send_status(self) -> None:
        self.status_last = time.monotonic()
        self.status_dirty = False
        self.conn.send({"type": "status", "state": self.status_state or "", "fields": dict(self.status_fields),
                        "ts": time.time()})

    def event(self, kind: str, text: str, data: dict[str, Any]) -> None:
        """Строка истории. Значения приводятся как в `status`: из json ничего вылететь не должно."""
        self.conn.send({"type": "event", "kind": kind, "text": text,
                        "data": {str(key)[:40]: _plain(value) for key, value in data.items()}, "ts": time.time()})

    def preview(self, image: Any, max_side: int) -> None:
        if not self.preview_on or time.monotonic() - self.preview_last < self.preview_interval:
            return
        frame = image if isinstance(image, Frame) else Frame(image)
        small = frame.scaled(max_side)
        self.preview_last = time.monotonic()
        self.conn.send({"type": "preview", "width": small.width, "height": small.height,
                        "jpeg": base64.b64encode(small.encode(".jpg", 75)).decode("ascii")})

    def call(self, method: str, params: dict[str, Any] | None = None, timeout: float = 15.0) -> Any:
        return self.conn.call(method, params, timeout)

    def setup_workspace(self, bot: Bot, hello: dict[str, Any]) -> None:
        """`self.series`, `self.collections`, области и профили: по манифесту и возможностям хоста."""
        manifest = self.manifest
        space = manifest.workspace if manifest is not None else None
        host_workspace = features_have(self.features, "workspace/1")
        self.series = Series(self.call, self.sleep, run_id=bot.run_id,
                             available=bool(host_workspace and space is not None and space.series is not None),
                             on_job=self.job_changed, log=lambda text: log.info("%s", text))
        bot.series = self.series
        rosters = {c.id: Roster(c, self.call, available=bool(host_workspace and space is not None))
                   for c in (space.collections if space is not None else [])}
        bot.collections = MappingProxyType(rosters)
        self.regions = Regions(self.conn.send, lambda: bot.device.size,
                               available=features_have(self.features, "regions/1"))
        self.behaviours = Behaviours(type(bot).profiles, bot)
        if space is not None:
            missing = self.behaviours.check(space.profiles)
            if missing:
                log.warning("профили манифеста без поведения в боте: %s (self.behaviour() на них не сработает)",
                            ", ".join(missing))
        state = hello.get("workspace")
        if isinstance(state, dict):
            self.series.apply(state)
        self.apply_settings()

    # ------------------------------------------------------------------ main
    def finish(self, code: int, reason: str) -> int:
        self.conn.send({"type": "stopped", "code": code, "reason": reason})
        self.conn.close()
        return code

    def run(self) -> int:
        self.bot_thread = threading.get_ident()
        self.conn.on_message = self.on_message
        self.conn.on_close = self.on_close
        self.conn.start()
        try:
            manifest, problems, _ = read_manifest(self.folder)
        except Exception as exc:  # noqa: BLE001 - сломанный манифест заканчивается как «bad_manifest», а не traceback
            manifest, problems = None, [f"{type(exc).__name__}: {exc}"]
        if manifest is None:
            self.conn.send({"type": "log", "level": "error", "text": "astra-bot.json: " + "; ".join(problems)})
            return self.finish(EXIT_ERROR, "bad_manifest")
        self.manifest = manifest

        if not self.hello_event.wait(HELLO_TIMEOUT) or self.hello is None:
            return self.finish(EXIT_PROTOCOL, "no_hello")
        hello = self.hello
        if int(hello.get("protocol") or 0) < 1:
            return self.finish(EXIT_PROTOCOL, "bad_protocol")
        host_bot = (hello.get("bot") or {}).get("id")
        if host_bot and host_bot != manifest.id:
            return self.finish(EXIT_PROTOCOL, "wrong_bot")
        run = hello.get("run") or {}
        run_id = str(run.get("id") or "")
        kind = str(run.get("kind") or "test")
        if _build.VERIFIED:
            # A verified build belongs to exactly one bot: an empty BOT_ID is a broken build, not a free pass (P0-4).
            if kind != "verified" or not _build.BOT_ID or _build.BOT_ID != manifest.id:
                return self.finish(EXIT_LICENCE, "verified_build_needs_verified_run")
            keys: tuple[str, ...] = _build.SERVER_TICKET_KEYS
        elif kind == "verified":
            keys = _build.SERVER_TICKET_KEYS
        else:
            keys = (str((hello.get("licence") or {}).get("key") or ""),)
        try:
            self.guard = TicketGuard(bot_id=manifest.id, run_id=run_id, kind=kind, keys=keys, nonce=self.nonce)
        except ValueError:
            return self.finish(EXIT_PROTOCOL, "bad_run_kind")
        if self.stop_requested.is_set():
            # «Стоп» пришёл раньше, чем появился guard: прервать ожидание лицензии было нечем, и бот ждал её до конца.
            return self.finish(self.stop_code, self.stop_reason)
        for ticket in self.early_tickets:
            self._accept_ticket(ticket)

        logging.getLogger().addHandler(_HostLogHandler(self.conn, self.secret_values))
        logging.getLogger().setLevel(logging.DEBUG if os.environ.get("ASTRA_BOT_DEBUG") else logging.INFO)

        self.features = [str(f) for f in (hello.get("features") or []) if isinstance(f, (str, int))]
        self.conn.send({"type": "ready", "sdk": {"name": SDK_NAME, "version": SDK_VERSION},
                        "bot": {"id": manifest.id, "version": manifest.version}, "protocol": PROTOCOL_VERSION,
                        "nonce": self.nonce, "features": list(SDK_FEATURES)})
        if not self.guard.wait(LICENCE_TIMEOUT):
            if self.stop_requested.is_set() and self.stop_code != EXIT_LICENCE:
                return self.finish(self.stop_code, self.stop_reason)
            return self.finish(EXIT_LICENCE, "no_licence")

        self.settings = manifest.coerce_settings(hello.get("settings"))
        data_dir = Path(hello.get("data_dir") or os.environ.get("ASTRA_BOT_DATA_DIR") or (self.folder / ".data"))
        try:
            data_dir.mkdir(parents=True, exist_ok=True)
        except OSError:
            pass
        vision.configure(base_size=(manifest.base_width, manifest.base_height), root=self.folder)

        bot = self.bot_cls()
        self.bot = bot
        bot._rt = self
        bot.manifest = manifest
        bot.settings = MappingProxyType(dict(self.settings))
        bot.mode = str(hello.get("mode") or manifest.default_mode())
        bot.data_dir = data_dir
        bot.run_kind = kind
        bot.run_id = run_id
        bot.host = dict(hello.get("host") or {})
        bot.device = Device(self.call, self.gate, self.wait_resume, hello.get("device") or {}, manifest.game_packages,
                            check=self.check, input_closed=lambda: self.input_closed,
                            on_stopping=lambda: self.request_stop("stop", EXIT_OK), alive=self.keep_alive)
        bot.device.wait_game = manifest.workspace is not None
        bot.app = AppTools(self.call, self.gate)
        bot._controls = Controls(self.call, bot.device, self.sleep, own_layout=self.folder / manifest.layout if manifest.layout else None)
        screen = Screen(bot.device, (manifest.base_width, manifest.base_height), manifest.screen_scale, sleep=self.sleep,
                        store=data_dir / "screen.json", package=manifest.game_packages[0] if manifest.game_packages else "")
        for name, value in (("keys", Keys(bot._controls)), ("mouse", Mouse(bot._controls)), ("screen", screen)):
            if name not in vars(bot) and not hasattr(type(bot), name):      # у старого бота могло быть своё поле с этим именем
                setattr(bot, name, value)
        bot.ui = Ui(self.call)
        bot.bridge = Bridge(self.call)
        self.setup_workspace(bot, hello)

        unfit = aspect_problem(bot.device.size, manifest.aspect)
        if unfit:                                               # бот сам объявил, какие экраны он умеет
            logging.getLogger("bot").error("%s", unfit)
            self.status(unfit, {})
            self._send_status()
            bot.device.close()
            return self.finish(EXIT_ERROR, "screen")

        code, reason = EXIT_OK, "finished"
        try:
            bot.on_start()
            while True:
                self.service(bot)
                if bot.loop() is False:
                    break
        except Stopped as exc:
            code, reason = exc.code, exc.reason
        except NoHours as exc:
            code, reason = EXIT_OK, exc.code
            log.warning("%s", exc.message)
            self.status(exc.message, {})
        except DeviceLost as exc:
            if self.stop_requested.is_set():
                code, reason = self.stop_code, self.stop_reason
            else:
                code, reason = EXIT_DEVICE_LOST, "device_lost"
                log.error("device lost: %s", exc.message or exc.code)
        except CallError as exc:
            if self.stop_requested.is_set():
                code, reason = self.stop_code, self.stop_reason
            else:
                code, reason = EXIT_ERROR, f"call_failed:{exc.code}"
                logging.getLogger("bot").error("host call failed: %s", exc, exc_info=True)
        except Exception as exc:  # noqa: BLE001 - report every bot crash to the host
            code, reason = EXIT_ERROR, f"error:{type(exc).__name__}"
            logging.getLogger("bot").error("bot crashed: %s", exc, exc_info=True)
        if self.stop_requested.is_set() and reason in ("finished",):
            code, reason = self.stop_code, self.stop_reason

        if self.game is not None:
            self.game.end()
        self.in_on_stop = True
        try:
            bot._controls.release()     # клавиши, которые бот держал без блока `with`
        except BaseException as exc:  # noqa: BLE001 - on_stop бота важнее: пальцы хост отпустит и сам
            log.debug("клавиши не отпущены: %s", exc)
        try:
            bot.on_stop(reason)
        except Stopped as exc:
            # `self.stop()` или «Стоп» внутри on_stop: Stopped — не Exception, раньше он уносил и конец запуска.
            log.info("on_stop закончился остановкой «%s»: запуск всё равно завершается как «%s»", exc.reason, reason)
        except BaseException as exc:  # noqa: BLE001 - и KeyboardInterrupt не должен съесть конец запуска
            logging.getLogger("bot").error("on_stop failed: %s", exc, exc_info=True)
        finally:
            # Дальше — всегда: иначе приложение не получит ни статус, ни `stopped`, ни код выхода.
            if self.status_dirty:
                self._send_status()
            bot.device.close()
        return self.finish(code, reason)


def _bot_folder(bot_cls: type[Bot]) -> Path:
    if getattr(sys, "frozen", False) or _build.VERIFIED:
        return Path(sys.executable).resolve().parent
    module = sys.modules.get(bot_cls.__module__)
    file = getattr(module, "__file__", None)
    return Path(file).resolve().parent if file else Path.cwd()


def run(bot_cls: type[Bot], folder: str | Path | None = None) -> None:
    """Entry point of a bot process: `if __name__ == "__main__": run(MyBot)`. Exits with the protocol code."""
    if sys.stdin is None or sys.stdin.isatty():
        sys.stderr.write("Этот скрипт — бот Astra. Запустите его через Astra Qt или командой:\n"
                         "    astra-bot run <папка бота>\n")
        raise SystemExit(EXIT_PROTOCOL)
    runtime = _Runtime(bot_cls, Path(folder).resolve() if folder else _bot_folder(bot_cls))
    code = runtime.run()
    logging.shutdown()
    for stream in (sys.stderr, sys.__stderr__):
        try:
            stream.flush()
        except Exception:  # noqa: BLE001
            pass
    # The stdin reader thread may be blocked in readline(); a normal interpreter shutdown would then abort with
    # "could not acquire lock for <stdin>". Everything the bot needed to say is already sent and flushed.
    os._exit(code)
