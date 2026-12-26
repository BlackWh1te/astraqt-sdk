"""Dev host: runs a bot exactly like Astra Qt does (process + ABP v1 + test tickets), on ADB, a recording or a fake.

It is also the reference implementation of the host side of docs/PROTOCOL.md: the C++ host in Astra Qt must behave
the same way, and the SDK tests run bots through this class.
"""
from __future__ import annotations

from collections import deque
import getpass
import os
from pathlib import Path
import platform
import queue
import re
import secrets
import subprocess
import sys
import threading
import time
from typing import Any, Callable, NamedTuple

import numpy as np

from ..hours import HoursSim
from ..licence import TicketSigner, digest
from ..manifest import Manifest, load as load_manifest
from ..protocol import PROTOCOL_VERSION, Connection
from .backends import KEYCODES, Backend, HostError, ReplayEnd
from .shm import FrameSlots
from .workspace import SeriesHost

HOST_NAME = "astra-bot-devhost"
HOST_VERSION = "1.5.0"
#: что умеет этот хост (`hello.features`, docs/WORKSPACE.md, раздел 1)
HOST_FEATURES = ["touch/1", "workspace/1", "regions/1", "input-stop/1"]
READY_TIMEOUT = 20.0
STOP_TIMEOUT = 15.0
RENEW_EVERY = 300.0
FOREGROUND_CACHE_SEC = 2.0
STDERR_TAIL = 40
#: пределы ввода: движений пальца в секунду и всех остальных действий (docs/WORKSPACE.md, раздел 8)
MOVE_RATE = 120
#: бот держит палец и 5 секунд не подаёт признаков жизни — хост отпускает все пальцы
SILENCE_SEC = 5.0
WATCHDOG_SEC = 0.5
MATCH_METHODS = {"match.next", "match.begin", "match.result", "match.cancel"}
LOG_LEVELS = {"debug": 0, "info": 1, "warn": 2, "error": 3}
#: A line of stderr that looks like a crash (SyntaxError, ModuleNotFoundError, Traceback) is logged as `error`:
#: that is the mistake a beginner makes most often, and it used to hide in `debug` (B4 of docs/MCP_REVIEW.md).
CRASH_RE = re.compile(r"\b\w*(Error|Exception)\b")
_ENV_KEEP = ("SYSTEMROOT", "WINDIR", "PATH", "PATHEXT", "COMSPEC", "TEMP", "TMP", "USERPROFILE", "HOMEDRIVE",
             "HOMEPATH", "HOME", "LOCALAPPDATA", "APPDATA", "PROGRAMDATA", "NUMBER_OF_PROCESSORS",
             "PROCESSOR_ARCHITECTURE", "OS", "LANG", "VIRTUAL_ENV", "SSL_CERT_FILE")
INPUT_METHODS = {"device.tap", "device.hold", "device.swipe", "device.touch", "device.key", "device.text"}
SERIES_RATE = 60      # вызовов match.* и collection.update в секунду, как в Astra Qt
APP_PERMISSIONS = {"app.profile_keys": "app.profile", "app.press_key": "app.profile", "app.macros": "app.macros",
                   "app.run_macro": "app.macros", "app.record": "app.record", "app.ai_ask": "app.ai"}
#: developer panels (`app.ui`): the dev host keeps them in memory, Astra Qt draws them (docs/dev/09-ui.md)
MAX_UI_PANELS = 4
MAX_UI_WIDGETS = 64
MAX_UI_LOG_LINES = 20
MAX_UI_LOG_LINE = 300
MAX_UI_LOG_BATCH = 200
MAX_UI_TEXT = 200
MAX_UI_ROWS = 32


class LogEntry(NamedTuple):
    """One line of the bot log. `seq` grows by one per line, so a reader can ask for «everything after N»."""
    seq: int
    ts: float
    level: str
    text: str


def astra_home() -> Path:
    return Path(os.environ.get("ASTRA_BOT_HOME") or (Path.home() / ".astra-bot"))


def machine_id() -> str:
    if sys.platform == "win32":
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Cryptography") as key:
                return str(winreg.QueryValueEx(key, "MachineGuid")[0])
        except OSError:
            pass
    for path in ("/etc/machine-id", "/var/lib/dbus/machine-id"):
        try:
            return Path(path).read_text().strip()
        except OSError:
            continue
    return platform.node()


class DevHost:
    """One bot run. Callbacks run on host threads: keep them short."""

    def __init__(self, folder: str | Path, backend: Backend, *, settings: dict[str, Any] | None = None,
                 mode: str | None = None, grant: list[str] | None = None, signer: TicketSigner | None = None,
                 issue_tickets: bool = True, ticket_window: int = 900, renew_every: float = RENEW_EVERY,
                 python: str | None = None, input_rate: int = 30, preview_fps: float = 0.0,
                 data_dir: str | Path | None = None, adb: tuple[str, str] | None = None,
                 extra_env: dict[str, str] | None = None, plan: str | None = None, left_min: float | None = None,
                 move_rate: int = MOVE_RATE, workspace_dir: str | Path | None = None, goal: Any = None,
                 series_queue: Any = None, profile: str = "", new_series: bool = False,
                 on_log: Callable[[str, str], None] | None = None,
                 on_status: Callable[[dict[str, Any]], None] | None = None,
                 on_event: Callable[[dict[str, Any]], None] | None = None,
                 on_exit: Callable[[int, str], None] | None = None) -> None:
        self.folder = Path(folder).resolve()
        self.manifest: Manifest = load_manifest(self.folder)
        self.backend = backend
        self.settings = self.manifest.coerce_settings(settings)
        self.mode = mode or self.manifest.default_mode()
        if self.manifest.modes and self.mode not in {m.id for m in self.manifest.modes}:
            raise ValueError(f"unknown mode {self.mode!r}; modes: {', '.join(m.id for m in self.manifest.modes)}")
        declared = self.manifest.permissions
        self.permissions = [p for p in declared if grant is None or p in grant]
        self.signer = signer or TicketSigner.load_or_create(astra_home() / "dev-key.pem")
        self.issue_tickets = issue_tickets
        self.hours = HoursSim(self.manifest.limits, plan, left_min)
        self.nonce = ""
        self.ticket_window = ticket_window
        self.renew_every = renew_every
        self.python = python or sys.executable
        self.input_rate = input_rate
        self.move_rate = move_rate
        self.preview_fps = preview_fps
        self.adb = adb
        self.extra_env = dict(extra_env or {})
        self.data_dir = Path(data_dir) if data_dir else astra_home() / "data" / self.manifest.id
        self.on_log = on_log or (lambda level, text: None)
        self.on_status = on_status or (lambda status: None)
        self.on_event = on_event or (lambda event: None)
        self.on_exit = on_exit or (lambda code, reason: None)

        self.run_id = "r-" + secrets.token_hex(6)
        self.account = digest("devhost-account", getpass.getuser(), platform.node())
        self.hwid = digest("devhost-pc", machine_id())
        self.logs: deque[LogEntry] = deque(maxlen=3000)
        self.stderr_tail: deque[str] = deque(maxlen=STDERR_TAIL)
        self.events: deque[dict[str, Any]] = deque(maxlen=500)
        self.status: dict[str, Any] = {}
        self.actions: list[dict[str, Any]] = []
        self._work_acc = 0.0                       # секунды работы без пауз: по ним идёт цель «время»
        self._work_from: float | None = time.monotonic()
        #: рабочее место бота: очередь, цели и история (None — бот его не объявил)
        self.workspace_dir = Path(workspace_dir) if workspace_dir else astra_home() / "workspace" / self.manifest.id
        self.series: SeriesHost | None = None
        if self.manifest.workspace is not None:
            self.series = SeriesHost(self.workspace_dir, self.manifest, self.work_seconds, goal=goal,
                                     queue=series_queue, profile=profile, new_series=new_series)
        #: уведомления `regions` и ответы `action_result` от бота
        self.regions: deque[dict[str, Any]] = deque(maxlen=50)
        self.action_results: list[dict[str, Any]] = []
        #: panel id -> the panel object the bot sent, with the current values applied (`app.ui`)
        self.ui_panels: dict[str, dict[str, Any]] = {}
        #: "<panel>.<widget>" -> the last lines appended to a `log` widget
        self.ui_logs: dict[str, list[str]] = {}
        self.last_frame: np.ndarray | None = None
        self.last_preview: bytes | None = None
        self.ready = threading.Event()
        self.exited = threading.Event()
        self.exit_code: int | None = None
        self.stopped_reason = ""
        self.paused = False
        self.sdk: dict[str, Any] = {}

        self._log_seq = 0
        self._proc: subprocess.Popen | None = None
        self._conn: Connection | None = None
        self._calls: queue.Queue = queue.Queue()
        self._frame_calls: queue.Queue = queue.Queue()
        self._slots = FrameSlots(self.run_id)
        self._seq = 0
        self._input_times: deque[float] = deque()
        self._move_times: deque[float] = deque()
        self._series_times: deque[float] = deque()
        self._foreground = ("", 0.0)
        self._frame_size = (0, 0)
        self._threads: list[threading.Thread] = []
        self._stop_sent = False
        #: пальцы бота, которые сейчас внизу: номер -> (x, y) в пикселях кадра
        self._fingers: dict[int, tuple[int, int]] = {}
        self._touch_lock = threading.Lock()
        #: SeriesHost — чистая логика без потоков: хост сам следит, чтобы в неё входили по одному
        self._series_lock = threading.RLock()
        self._heard = time.monotonic()

    # -------------------------------------------------------------- process
    def command(self) -> list[str]:
        entry = self.manifest.entry_path
        if self.manifest.entry_kind == "python":
            return [self.python, "-u", str(entry)]
        return [str(entry)]

    def _env(self) -> dict[str, str]:
        env = {k: v for k, v in os.environ.items() if k.upper() in _ENV_KEEP}
        sdk_root = str(Path(__file__).resolve().parents[2])
        env["PYTHONPATH"] = sdk_root
        env["PYTHONIOENCODING"] = "utf-8"
        env["PYTHONUTF8"] = "1"
        env["ASTRA_BOT_PROTOCOL"] = str(PROTOCOL_VERSION)
        env["ASTRA_BOT_RUN_ID"] = self.run_id
        env["ASTRA_BOT_DATA_DIR"] = str(self.data_dir)
        if os.environ.get("ASTRA_BOT_DEBUG"):
            env["ASTRA_BOT_DEBUG"] = "1"
        env.update(self.extra_env)
        return env

    def start(self) -> "DevHost":
        self.data_dir.mkdir(parents=True, exist_ok=True)
        flags = 0
        if sys.platform == "win32":
            flags = subprocess.CREATE_NEW_PROCESS_GROUP | 0x08000000  # no Ctrl+C from our console, no window
        self._proc = subprocess.Popen(self.command(), cwd=str(self.folder), env=self._env(), stdin=subprocess.PIPE,
                                      stdout=subprocess.PIPE, stderr=subprocess.PIPE, creationflags=flags,
                                      start_new_session=(sys.platform != "win32"))
        assert self._proc.stdout is not None and self._proc.stdin is not None
        self._conn = Connection(self._proc.stdout, self._proc.stdin, name="host")
        self._conn.on_message = self._on_message
        self._conn.on_bad_line = lambda line: self._log("warn", f"bad protocol line: {line!r}")
        self._conn.start()
        for target, name in ((self._stderr_loop, "stderr"), (self._call_loop, "calls"),
                             (self._frame_loop, "frames"), (self._ticket_loop, "tickets"),
                             (self._watchdog_loop, "fingers"), (self._wait_loop, "wait")):
            t = threading.Thread(target=target, name=f"devhost-{name}", daemon=True)
            t.start()
            self._threads.append(t)
        self._send({"type": "hello", "protocol": PROTOCOL_VERSION,
                    "host": {"name": HOST_NAME, "version": HOST_VERSION},
                    "run": {"id": self.run_id, "kind": "test", "started_at": time.time()},
                    "bot": {"id": self.manifest.id, "version": self.manifest.version},
                    "device": dict(self._device_info(), backend=self.backend.name),
                    "mode": self.mode, "settings": self.settings, "permissions": self.permissions,
                    "features": list(HOST_FEATURES),
                    "licence": {"kind": "test", "key": self.signer.public_hex},
                    "data_dir": str(self.data_dir),
                    **({"workspace": self.series.message()} if self.series is not None else {}),
                    **({"adb": {"path": self.adb[0], "serial": self.adb[1]}}
                       if self.adb and "adb" in self.permissions else {})})
        if self.preview_fps > 0:
            self._send({"type": "preview", "on": True, "fps": self.preview_fps})
        return self

    def _device_info(self) -> dict[str, Any]:
        try:
            info = self.backend.info()
        except HostError as exc:
            self._log("error", f"device: {exc.message or exc.code}")
            info = {"id": "unknown", "kind": "phone", "width": 0, "height": 0}
        self._frame_size = (int(info.get("width") or 0), int(info.get("height") or 0))
        info.setdefault("fingers", getattr(self.backend, "max_fingers", 10))
        return info

    def _wait_loop(self) -> None:
        assert self._proc is not None
        deadline = time.monotonic() + READY_TIMEOUT
        while not self.ready.wait(0.1):
            if self._proc.poll() is not None:
                break  # the bot died on its own (import error, syntax error): its stderr is already in the log
            if time.monotonic() >= deadline:
                self._log("error", f"the bot did not answer `ready` in {READY_TIMEOUT:.0f} s; stopping it")
                self._kill()
                break
        code = self._proc.wait()
        for t in self._threads:
            if t.name in ("devhost-stderr",):
                t.join(2)
        if self._conn is not None:
            self._conn.closed.wait(2)
        self.exit_code = code
        if not self.stopped_reason:
            self.stopped_reason = "crashed" if code else "exited"
        self.release_fingers("бот вышел")
        self._slots.close()
        self._calls.put(None)
        self._frame_calls.put(None)
        self.exited.set()
        self.on_exit(code, self.stopped_reason)

    def _kill(self) -> None:
        if self._proc is not None and self._proc.poll() is None:
            self._proc.kill()

    def wait(self, timeout: float | None = None) -> int | None:
        self.exited.wait(timeout)
        return self.exit_code

    def stop(self, reason: str = "user", timeout: float = STOP_TIMEOUT) -> int | None:
        """Ask the bot to stop; kill it if it does not exit in `timeout` seconds."""
        if self.exited.is_set():
            return self.exit_code
        self._stop_sent = True
        self.release_fingers("«Стоп»")
        # Bots with a workspace lose input right here (docs/WORKSPACE.md, раздел 7); older bots may still tap
        # in on_stop, exactly as in SDK 1.2.0.
        self._send({"type": "stop", "reason": reason, **({"input": "closed"} if self.input_stop else {})})
        if not self.exited.wait(timeout):
            self._log("warn", f"the bot did not stop in {timeout:.0f} s; killed")
            self._kill()
            self.exited.wait(5)
        return self.exit_code

    @property
    def running(self) -> bool:
        return self._proc is not None and not self.exited.is_set()

    def set_settings(self, values: dict[str, Any]) -> dict[str, Any]:
        """Merge new values into the saved ones (never reset the rest, B3 of docs/MCP_REVIEW.md)."""
        self.settings = self.manifest.coerce_settings({**self.settings, **values})
        self._send({"type": "settings", "values": self.settings})
        return self.settings

    def settings_schema(self) -> list[dict[str, Any]]:
        """Current value plus the form Astra Qt draws: type, label, min/max, options, default."""
        rows: list[dict[str, Any]] = []
        for s in self.manifest.settings:
            row: dict[str, Any] = {"key": s.key, "type": s.type, "label": s.label, "default": s.default,
                                   "value": self.settings.get(s.key, s.default)}
            if s.help:
                row["help"] = s.help
            for bound in ("min", "max", "step"):
                if getattr(s, bound) is not None:
                    row[bound] = getattr(s, bound)
            if s.options:
                row["options"] = s.options
            if s.type == "text":
                row["max_length"] = s.max_length
            rows.append(row)
        return rows

    # ----------------------------------------------------------------- log
    @property
    def log_cursor(self) -> int:
        """`seq` of the last log line: pass it back as `since` to get only what is new."""
        return self._log_seq

    def log_entries(self, *, since: int = 0, level: str = "info", lines: int = 60) -> list[LogEntry]:
        """Log lines after `since` (cursor) of at least `level`, the last `lines` of them."""
        minimum = LOG_LEVELS.get(str(level or "info"), 1)
        rows = [e for e in list(self.logs) if e.seq > int(since or 0) and LOG_LEVELS.get(e.level, 1) >= minimum]
        return rows[-int(lines or 60):] if lines else rows

    def pause(self) -> None:
        self.paused = True
        if self._work_from is not None:
            self._work_acc += max(0.0, time.monotonic() - self._work_from)
            self._work_from = None
        self.release_fingers("пауза")
        self._send({"type": "pause", "reason": "user"})

    def resume(self) -> None:
        self.paused = False
        if self._work_from is None:
            self._work_from = time.monotonic()
        self._send({"type": "resume"})

    def work_seconds(self) -> float:
        """Секунды работы без пауз: по ним идёт цель серии «время»."""
        running = max(0.0, time.monotonic() - self._work_from) if self._work_from is not None else 0.0
        return self._work_acc + running

    def set_preview(self, fps: float) -> None:
        self.preview_fps = fps
        self._send({"type": "preview", "on": fps > 0, "fps": fps or 1})

    # --------------------------------------------------------------- fingers
    @property
    def input_stop(self) -> bool:
        """Ботам с рабочим местом «Стоп» закрывает ввод сразу (docs/WORKSPACE.md, раздел 7)."""
        return self.manifest.workspace is not None

    @property
    def fingers(self) -> dict[int, tuple[int, int]]:
        """Пальцы бота, которые сейчас внизу: номер -> (x, y) в пикселях кадра."""
        with self._touch_lock:
            return dict(self._fingers)

    def release_fingers(self, why: str = "") -> int:
        """Отпустить все пальцы бота: пауза, «Стоп», ошибка, выход, молчание 5 секунд, потеря устройства."""
        with self._touch_lock:
            held = sorted(self._fingers.items())
            self._fingers.clear()
        for pointer, (x, y) in held:
            try:
                self.backend.touch("up", pointer, x, y)
            except Exception as exc:  # noqa: BLE001 - the device may already be gone
                self._log("debug", f"палец {pointer} не отпустился: {exc}")
        if held:
            self._log("info", f"пальцы отпущены ({len(held)}): {why or 'хост'}")
        return len(held)

    def _watchdog_loop(self) -> None:
        """Бот держит палец и не подаёт признаков жизни: через 5 секунд хост отпускает пальцы сам."""
        while not self.exited.wait(WATCHDOG_SEC):
            if self._fingers and time.monotonic() - self._heard > SILENCE_SEC:
                self.release_fingers(f"бот молчит {SILENCE_SEC:.0f} с")

    # ------------------------------------------------------------- workspace
    def series_changed(self) -> None:
        """Послать боту уведомление `series` (очередь, цель или пауза изменились)."""
        if self.series is not None:
            with self._series_lock:
                message = self.series.message()
            self._send(message)

    def set_hold(self, value: str = "after_match") -> None:
        """«Пауза после матча» («» — снять)."""
        with self._series_lock:
            self._need_series().set_hold(value)
        self.series_changed()

    def resolve_match(self, match_id: str, result: str) -> None:
        """Пользователь указал исход матча в «Истории»."""
        with self._series_lock:
            self._need_series().resolve(match_id, result)
        self.series_changed()

    def new_series(self, goal: Any = None, queue: Any = None) -> str:
        with self._series_lock:
            series_id = self._need_series().new_series(goal, queue)
        self.series_changed()
        return series_id

    def set_queue(self, queue: Any) -> None:
        with self._series_lock:
            self._need_series().set_queue(queue)
        self.series_changed()

    def set_goal(self, goal: Any) -> None:
        with self._series_lock:
            self._need_series().set_goal(goal)
        self.series_changed()

    def set_profile(self, profile: str) -> None:
        with self._series_lock:
            self._need_series().set_profile(profile)
        self.series_changed()

    def action(self, action_id: str, items: list[str] | None = None) -> str:
        """Пользователь нажал кнопку рабочего места: бот ответит сообщением `action_result`."""
        token = "a-" + secrets.token_hex(4)
        self._send({"type": "action", "token": token, "id": str(action_id),
                    "items": [str(i) for i in items or []]})
        return token

    def clip(self, clip_id: str, event: str = "saved", **fields: Any) -> None:
        """Сообщение о записи видео (`started`, `saved`, `failed`)."""
        self._send({"type": "clip", "id": str(clip_id), "event": str(event), **fields})

    def _need_series(self) -> SeriesHost:
        if self.series is None:
            raise ValueError("бот не объявил «workspace» в astra-bot.json: рабочего места нет")
        return self.series

    # ---------------------------------------------------------------- panels
    def ui_event(self, panel: str, widget: str, event: str = "change", value: Any = None) -> None:
        """The user touched a widget of a bot panel: apply it here and tell the bot (`ui` notification)."""
        panel_id, widget_id, kind = str(panel), str(widget), str(event or "change")
        target = self._ui_widget(panel_id, widget_id)
        message: dict[str, Any] = {"type": "ui", "panel": panel_id, "id": widget_id, "event": kind}
        if kind != "click":
            if target is not None:
                self._ui_apply(panel_id, target, value)
                value = target.get("value", value)
            message["value"] = value
        self._send(message)

    # ------------------------------------------------------------- messages
    def _send(self, message: dict[str, Any]) -> None:
        if self._conn is not None:
            self._conn.send(message)

    def _log(self, level: str, text: str) -> None:
        self._log_seq += 1
        self.logs.append(LogEntry(self._log_seq, time.time(), level, text))
        self.on_log(level, text)

    def _stderr_level(self, text: str) -> str:
        """stderr of the bot: crashes are `error`, anything before `ready` is `warn`, later lines are `debug`."""
        if "Traceback" in text or CRASH_RE.search(text):
            return "error"
        return "debug" if self.ready.is_set() else "warn"

    def _stderr_loop(self) -> None:
        assert self._proc is not None and self._proc.stderr is not None
        for raw in iter(self._proc.stderr.readline, b""):
            text = raw.decode("utf-8", "replace").rstrip()
            if text:
                self.stderr_tail.append(text)
                self._log(self._stderr_level(text), text)

    def _on_message(self, message: dict[str, Any]) -> None:
        kind = message.get("type")
        self._heard = time.monotonic()   # any line from the bot means it is alive (fingers watchdog)
        if kind == "call":
            # Frames go to their own thread: a waiting frame must never delay a touch (раздел 8).
            if message.get("method") == "device.frame":
                self._frame_calls.put(message)
            else:
                self._calls.put(message)
        elif kind == "alive":
            pass          # признак жизни бота, пока он держит палец: `self._heard` уже обновлён выше
        elif kind == "regions":
            items = message.get("items")
            self.regions.append({"items": items if isinstance(items, list) else [],
                                 "ttl_ms": int(message.get("ttl_ms") or 1500), "ts": time.time()})
        elif kind == "action_result":
            self.action_results.append({"token": str(message.get("token") or ""), "ok": bool(message.get("ok")),
                                        "text": str(message.get("text") or ""), "ts": time.time()})
            del self.action_results[:-200]
        elif kind == "ready":
            bot = (message.get("bot") or {}).get("id")
            if bot != self.manifest.id:
                self._log("error", f"the bot says it is {bot!r}, the manifest says {self.manifest.id!r}")
                self._kill()
                return
            self.sdk = dict(message.get("sdk") or {})
            self.nonce = str(message.get("nonce") or "")
            self.ready.set()
            if self.issue_tickets:
                self._send_ticket()
        elif kind == "match":
            self._on_match(str(message.get("id") or ""), message)
        elif kind == "log":
            self._log(str(message.get("level") or "info"), str(message.get("text") or ""))
        elif kind == "status":
            self.status = {"state": message.get("state", ""), "fields": message.get("fields") or {},
                           "ts": message.get("ts", time.time())}
            self.on_status(self.status)
        elif kind == "event":
            self.events.append(message)
            self.on_event(message)
        elif kind == "preview":
            import base64
            try:
                self.last_preview = base64.b64decode(message.get("jpeg") or "")
            except ValueError:
                pass
        elif kind == "stopped":
            self.stopped_reason = str(message.get("reason") or "")

    # -------------------------------------------------------------- licence
    def _on_match(self, match_id: str, message: dict[str, Any]) -> None:
        """The bot begins or ends a match: the answer is a new ticket at once."""
        if message.get("state") == "begin":
            self.hours.begin(match_id, str(message.get("level") or "") or None)
        else:
            self.hours.end(match_id)
        if self.issue_tickets:
            self._send_ticket()

    def _send_ticket(self) -> None:
        ticket = self.signer.ticket(bot_id=self.manifest.id, run_id=self.run_id, kind="test", account=self.account,
                                    hwid=self.hwid, devices=1, window=self.ticket_window, nonce=self.nonce, **self.hours.ticket())
        self._send({"type": "licence", **ticket})

    def _ticket_loop(self) -> None:
        while not self.exited.wait(self.renew_every):
            if self.issue_tickets and self.ready.is_set():
                self._send_ticket()

    # ---------------------------------------------------------------- calls
    def _call_loop(self) -> None:
        self._serve(self._calls)

    def _frame_loop(self) -> None:
        """Только `device.frame`: кадры между собой остаются по порядку, но касания их не ждут."""
        self._serve(self._frame_calls)

    def _serve(self, inbox: queue.Queue) -> None:
        while True:
            message = inbox.get()
            if message is None:
                return
            call_id = message.get("id")
            method = str(message.get("method") or "")
            params = message.get("params") if isinstance(message.get("params"), dict) else {}
            try:
                result = self._dispatch(method, params)
                if self._conn is not None:
                    self._conn.reply(call_id, result)
            except ReplayEnd as exc:
                # `stop` goes first: the bot then treats the failed frame call as part of a normal stop.
                if not self._stop_sent:
                    self._stop_sent = True
                    self._log("info", "the recording ended")
                    # Ровно как «Стоп»: боту с рабочим местом ввод закрыт с этой секунды (раздел 7).
                    self._send({"type": "stop", "reason": "replay_end",
                                **({"input": "closed"} if self.input_stop else {})})
                if self._conn is not None:
                    self._conn.reply(call_id, error=(exc.code, exc.message))
            except HostError as exc:
                if exc.code == "device_lost":
                    self.release_fingers("устройство потеряно")
                if self._conn is not None:
                    self._conn.reply(call_id, error=(exc.code, exc.message))
            except Exception as exc:  # noqa: BLE001 - every host failure becomes `internal`
                self._log("error", f"{method}: host error {type(exc).__name__}: {exc}")
                if self._conn is not None:
                    self._conn.reply(call_id, error=("internal", str(exc)))

    def _need(self, permission: str) -> None:
        if permission not in self.manifest.permissions:
            raise HostError("not_permitted", f"add \"{permission}\" to permissions in astra-bot.json")
        if permission not in self.permissions:
            raise HostError("not_permitted", f"the user did not allow \"{permission}\"")

    def _px(self, params: dict[str, Any], kx: str = "x", ky: str = "y") -> tuple[int, int]:
        try:
            x, y = float(params[kx]), float(params[ky])
        except (KeyError, TypeError, ValueError) as exc:
            raise HostError("bad_params", f"{kx}/{ky} are fractions 0..1") from exc
        if not (0.0 <= x <= 1.0 and 0.0 <= y <= 1.0):
            raise HostError("bad_params", f"{kx}/{ky} must be within 0..1")
        w, h = self._frame_size
        if w <= 0 or h <= 0:
            raise HostError("internal", "screen size unknown")
        return min(int(x * w), w - 1), min(int(y * h), h - 1)

    def _ms(self, params: dict[str, Any], lo: int, hi: int, default: int) -> int:
        try:
            ms = int(params.get("ms", default))
        except (TypeError, ValueError) as exc:
            raise HostError("bad_params", "ms is a number") from exc
        if not lo <= ms <= hi:
            raise HostError("bad_params", f"ms must be within {lo}..{hi}")
        return ms

    def _check_input(self, moving: bool = False) -> None:
        if self._stop_sent and self.input_stop:
            raise HostError("stopping", "ввод закрыт: бот останавливается")
        if self.paused:
            raise HostError("paused", "the user took the phone")
        now = time.monotonic()
        # Moves have a bucket of their own: dragging a stick must not eat the taps (раздел 8).
        times, limit = (self._move_times, self.move_rate) if moving else (self._input_times, self.input_rate)
        while times and now - times[0] > 1.0:
            times.popleft()
        if len(times) >= limit:
            raise HostError("rate_limited", f"more than {limit} input actions per second")
        times.append(now)
        if self.manifest.require_foreground and self.manifest.game_packages:
            package = self._current_foreground()
            if package and package not in self.manifest.game_packages:
                self.release_fingers("на экране не игра")
                raise HostError("not_foreground", f"{package} is on screen, not the bot's game")

    def _current_foreground(self, fresh: bool = False) -> str:
        package, at = self._foreground
        if fresh or time.monotonic() - at > FOREGROUND_CACHE_SEC:
            package = self.backend.foreground()
            self._foreground = (package, time.monotonic())
        return package

    def _record(self, method: str, params: dict[str, Any]) -> None:
        self.actions.append({"method": method, "params": params, "ts": time.time()})
        del self.actions[:-5000]

    def _touch(self, params: dict[str, Any]) -> None:
        """`device.touch` с учётом пальцев: порядок down → move → up, повторный down — это move (раздел 8)."""
        action = params.get("action")
        pointer = params.get("pointer", 0)
        if action not in ("down", "move", "up") or isinstance(pointer, bool) or not isinstance(pointer, int) \
                or not 0 <= pointer <= 9:
            raise HostError("bad_params", "action down/move/up, pointer 0..9")
        x, y = self._px(params)
        with self._touch_lock:
            down = pointer in self._fingers
            if action != "down" and not down:
                raise HostError("bad_params", f"палец {pointer} отпущен: сначала «down»")
            if action == "down" and down:
                action = "move"                       # a second `down` of the same finger is a move
            if action == "up":
                self._fingers.pop(pointer, None)
            else:
                self._fingers[pointer] = (x, y)
        self.backend.touch(action, pointer, x, y)

    def _dispatch(self, method: str, params: dict[str, Any]) -> Any:
        b = self.backend
        if method == "device.info":
            return dict(self._device_info(), backend=b.name, foreground=self._current_foreground(True))
        if method == "device.frame":
            return self._frame(params)
        if method in INPUT_METHODS:
            moving = method == "device.touch" and params.get("action") == "move"
            self._check_input(moving)
            self._record(method, params)
            if method == "device.tap":
                b.tap(*self._px(params))
            elif method == "device.hold":
                b.hold(*self._px(params), self._ms(params, 50, 10000, 600))
            elif method == "device.swipe":
                b.swipe(*self._px(params, "x1", "y1"), *self._px(params, "x2", "y2"), self._ms(params, 50, 5000, 300))
            elif method == "device.touch":
                self._touch(params)
            elif method == "device.key":
                code = params.get("code")
                if code is None:
                    code = KEYCODES.get(str(params.get("key")))
                if not isinstance(code, int) or not 0 < code < 400:
                    raise HostError("bad_params", "unknown key")
                action = params.get("action", "press")
                if action not in ("press", "down", "up"):
                    raise HostError("bad_params", "action press/down/up")
                b.key(code, action)
            else:
                text = params.get("text")
                if not isinstance(text, str) or len(text) > 1000:
                    raise HostError("bad_params", "text up to 1000 characters")
                b.text(text)
            return {}
        if method == "device.release":
            return {"released": self.release_fingers("бот попросил")}
        if method in MATCH_METHODS or method == "collection.update":
            return self._workspace_call(method, params)
        if method == "device.app":
            action = params.get("action")
            if action == "foreground":
                return {"package": self._current_foreground(True)}
            package = str(params.get("package") or "")
            if action not in ("start", "stop"):
                raise HostError("bad_params", "action foreground/start/stop")
            if package not in self.manifest.game_packages:
                raise HostError("not_permitted", "only packages from game.packages in astra-bot.json")
            if self.paused:
                raise HostError("paused", "the user took the phone")
            self._record(method, params)
            b.app(action, package)
            self._foreground = ("", 0.0)
            return {}
        if method == "device.clipboard":
            text = params.get("text")
            return {"text": b.clipboard(None if text is None else str(text)[:10000])}
        if method == "device.push_file":
            self._need("files")
            local = (self.folder / str(params.get("path") or "")).resolve()
            if self.folder not in local.parents or not local.is_file():
                raise HostError("bad_params", "path must be a file inside the bot folder")
            name = str(params.get("name") or local.name)
            if "/" in name or "\\" in name or name.startswith("."):
                raise HostError("bad_params", "name is a plain file name")
            return {"remote": b.push_file(local, name)}
        if method == "bridge.forward":
            self._need("bridge")
            return {"port": b.forward(str(params.get("remote") or ""))}
        if method in ("app.notify", "app.hud"):
            if method == "app.notify":
                self._log("info", f"[уведомление] {params.get('title', '')}: {params.get('text', '')}")
            else:
                items = params.get("items")
                self._log("debug", f"[фигуры] {len(items) if isinstance(items, list) else 0} шт., "
                                   f"ttl {params.get('ttl_ms', 1500)} мс")
            return {}
        if method == "app.ui":
            return self._ui_call(params)
        if method == "app.layout":
            self._need("app.profile")
            if not self.manifest.layout:
                raise HostError("unsupported", "своей раскладки у бота нет (поле «layout»), а профиль пользователя есть только в Astra Qt")
            from ..controls import read_layout
            return {"source": "bot", "layout": read_layout(self.folder / self.manifest.layout)}
        if method in APP_PERMISSIONS:
            self._need(APP_PERMISSIONS[method])
            raise HostError("unsupported", f"{method} works only inside Astra Qt")
        raise HostError("unknown_method", method)

    # ------------------------------------------------------------- workspace
    def _workspace_call(self, method: str, params: dict[str, Any]) -> dict[str, Any]:
        """`match.*` и `collection.update`: разрешений не требуют, но нужен `workspace` в манифесте."""
        now = time.monotonic()
        while self._series_times and now - self._series_times[0] > 1.0:
            self._series_times.popleft()
        if len(self._series_times) >= SERIES_RATE:
            raise HostError("rate_limited", f"больше {SERIES_RATE} вызовов серии в секунду")
        self._series_times.append(now)
        space = self.manifest.workspace
        if self.series is None or space is None:
            raise HostError("unsupported", "бот не объявил «workspace» в astra-bot.json")
        if method in MATCH_METHODS and space.series is None:
            raise HostError("unsupported", "бот не объявил «workspace.series» в astra-bot.json")
        changed = False
        try:
            with self._series_lock:      # «Пауза после матча» может прийти ровно в этот момент
                rev = self.series.rev
                try:
                    if method == "match.next":
                        return self.series.next()
                    if method == "match.begin":
                        return self.series.begin(params)
                    if method == "match.result":
                        return self.series.result(params)
                    if method == "match.cancel":
                        return self.series.cancel(params)
                    return self.series.collection_update(params)
                finally:
                    changed = self.series.rev != rev
        finally:
            if changed:
                self.series_changed()

    # ---------------------------------------------------------------- panels
    def _ui_call(self, params: dict[str, Any]) -> dict[str, Any]:
        """`app.ui`: show / set / close a developer panel (docs/dev/09-ui.md). Astra Qt draws what is kept here."""
        self._need("app.ui")
        op = str(params.get("op") or "")
        if op == "show":
            return self._ui_show(params.get("panel"))
        if op == "set":
            return self._ui_set(params)
        if op == "close":
            name = params.get("panel")
            if name is None:
                self._log("info", f"[панель] закрыты все ({len(self.ui_panels)})")
                self.ui_panels.clear()
                self.ui_logs.clear()
            else:
                panel_id = str(name)
                self.ui_panels.pop(panel_id, None)
                for key in [k for k in self.ui_logs if k.startswith(panel_id + ".")]:
                    del self.ui_logs[key]
                self._log("info", f"[панель] {panel_id}: закрыта")
            return {}
        raise HostError("bad_params", "op is show, set or close")

    def _ui_show(self, panel: Any) -> dict[str, Any]:
        if not isinstance(panel, dict) or not isinstance(panel.get("id"), str) or not panel["id"]:
            raise HostError("bad_params", "panel is an object with an id")
        panel_id = panel["id"]
        if panel_id not in self.ui_panels and len(self.ui_panels) >= MAX_UI_PANELS:
            raise HostError("bad_params", f"no more than {MAX_UI_PANELS} panels per bot")
        raw = panel.get("widgets")
        widgets = [dict(w) for w in raw if isinstance(w, dict)] if isinstance(raw, list) else []
        if len(widgets) > MAX_UI_WIDGETS:
            raise HostError("bad_params", f"no more than {MAX_UI_WIDGETS} widgets per panel")
        before = {w.get("id"): w["value"] for w in (self.ui_panels.get(panel_id) or {}).get("widgets") or []
                  if isinstance(w, dict) and "value" in w}
        for widget in widgets:
            if "value" in widget and widget.get("id") in before:
                widget["value"] = before[widget["id"]]  # what the user changed survives the next show()
        self.ui_panels[panel_id] = dict(panel, widgets=widgets)
        self._log("info", f"[панель] {panel_id}: показана, {len(widgets)} элементов")
        return {"values": self._ui_values(panel_id)}

    def _ui_set(self, params: dict[str, Any]) -> dict[str, Any]:
        panel_id = str(params.get("panel") or "")
        if panel_id not in self.ui_panels:
            raise HostError("bad_params", f"panel {panel_id!r} is not shown")
        values = params.get("values")
        if not isinstance(values, dict):
            raise HostError("bad_params", "values is an object")
        changed: list[str] = []
        for widget_id, value in values.items():
            widget = self._ui_widget(panel_id, str(widget_id))
            if widget is None:
                continue
            self._ui_apply(panel_id, widget, value)
            changed.append(str(widget_id))
        self._log("info", f"[панель] {panel_id}: новые значения ({', '.join(changed) or '—'})")
        return {}

    def _ui_widget(self, panel_id: str, widget_id: str) -> dict[str, Any] | None:
        for widget in (self.ui_panels.get(panel_id) or {}).get("widgets") or []:
            if isinstance(widget, dict) and widget.get("id") == widget_id:
                return widget
        return None

    def _ui_values(self, panel_id: str) -> dict[str, Any]:
        """What `show` answers: the current value of every value widget of the panel."""
        return {w["id"]: w["value"] for w in (self.ui_panels.get(panel_id) or {}).get("widgets") or []
                if isinstance(w, dict) and "id" in w and "value" in w}

    def _ui_apply(self, panel_id: str, widget: dict[str, Any], value: Any) -> None:
        """One new value in the host's copy of the panel (Astra Qt follows the same rules)."""
        kind = widget.get("type")
        if kind == "text":
            widget["text"] = str(value)[:MAX_UI_TEXT]
        elif kind == "log":
            if isinstance(value, list) and len(value) > MAX_UI_LOG_BATCH:
                raise HostError("bad_params", f"log takes at most {MAX_UI_LOG_BATCH} lines per call")
            lines = [str(line)[:MAX_UI_LOG_LINE] for line in (value if isinstance(value, list) else [value])]
            key = f"{panel_id}.{widget.get('id')}"
            self.ui_logs[key] = (self.ui_logs.get(key, []) + lines)[-MAX_UI_LOG_LINES:]
        elif kind == "table":
            widget["rows"] = [[str(row[0])[:MAX_UI_TEXT], str(row[1])[:MAX_UI_TEXT]] for row in (value or [])
                              if isinstance(row, (list, tuple)) and len(row) == 2][:MAX_UI_ROWS]
        elif kind == "toggle":
            widget["value"] = bool(value)
        elif kind in ("slider", "number", "progress"):
            try:
                number = float(value)
            except (TypeError, ValueError):
                return
            low, high = (0.0, 1.0) if kind == "progress" \
                else (float(widget.get("min") or 0), float(widget.get("max") or 1))
            number = min(max(number, low), high)
            whole = kind == "number" and isinstance(widget.get("value"), int)
            widget["value"] = int(round(number)) if whole else number
        elif kind == "input":
            widget["value"] = str(value)[:int(widget.get("max_length") or MAX_UI_TEXT)]
        elif kind == "choice":
            text = str(value)
            if text in {str(o.get("value")) for o in widget.get("options") or [] if isinstance(o, dict)}:
                widget["value"] = text

    def _frame(self, params: dict[str, Any]) -> dict[str, Any]:
        import cv2
        fmt = params.get("format", "bgr")
        if fmt not in ("bgr", "png", "jpeg"):
            raise HostError("bad_params", "format is bgr, png or jpeg")
        max_side = int(params.get("max_side") or 0)
        image = self.backend.frame()
        self.last_frame = image
        h, w = image.shape[:2]
        self._frame_size = (w, h)
        if max_side > 0 and max(w, h) > max_side:
            k = max_side / max(w, h)
            image = cv2.resize(image, (max(1, round(w * k)), max(1, round(h * k))), interpolation=cv2.INTER_AREA)
            h, w = image.shape[:2]
        if fmt == "bgr":
            data = np.ascontiguousarray(image).tobytes()
        else:
            ok, enc = cv2.imencode(".png" if fmt == "png" else ".jpg", image)
            if not ok:
                raise HostError("internal", "encode failed")
            data = enc.tobytes()
        self._seq += 1
        return {"seq": self._seq, "ts": time.time(), "width": int(w), "height": int(h), "format": fmt,
                **self._slots.write(data)}
