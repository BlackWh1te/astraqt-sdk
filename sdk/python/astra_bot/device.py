"""`self.device`: screen frames and input on the phone or emulator the bot runs on (docs/dev/03-api.md).

Coordinates: pixels of the last frame (ints, or a Point / Match from vision) or fractions 0..1 (floats).
"""
from __future__ import annotations

import base64
from contextlib import contextmanager
import logging
import sys
import threading
import time
from typing import Any, Callable, Iterator

import numpy as np

from .errors import CallError, Stopped
from .frame import Frame, PointLike, as_xy, is_norm

log = logging.getLogger("astra_bot")

_KEYS = {"back", "home", "recents", "enter", "del", "volume_up", "volume_down", "power", "menu", "tab", "escape"}


class _SharedMemory:
    """Reader for frames the host puts into named shared memory (Windows)."""

    def __init__(self) -> None:
        self._maps: dict[tuple[str, int], Any] = {}
        self._lock = threading.Lock()

    def read(self, name: str, size: int, capacity: int = 0) -> bytes:
        if sys.platform != "win32":
            raise OSError("shared memory frames need Windows")
        import mmap
        capacity = max(capacity, size)
        key = (name, capacity)
        with self._lock:
            m = self._maps.get(key)
            if m is None:
                for old in [k for k in self._maps if k[0] == name]:
                    self._maps.pop(old).close()
                if len(self._maps) >= 8:  # names change when the frame size grows: drop old generations
                    for old in list(self._maps)[:-4]:
                        self._maps.pop(old).close()
                m = mmap.mmap(-1, capacity, tagname=name, access=mmap.ACCESS_READ)
                self._maps[key] = m
            m.seek(0)
            return m.read(size)

    def close(self) -> None:
        with self._lock:
            for m in self._maps.values():
                try:
                    m.close()
                except Exception:  # noqa: BLE001
                    pass
            self._maps.clear()


class Finger:
    """Один палец бота внутри `with device.finger(...)`: двигается и сам поднимается в конце блока."""

    def __init__(self, device: "Device", pointer: int, target: PointLike | float, y: float | None = None) -> None:
        self.device = device
        self.pointer = pointer
        self.at: tuple[Any, Any] = (target, y)   # where the finger is now: the host lifts it right there

    def move(self, target: PointLike | float, y: float | None = None) -> None:
        """Передвинуть палец. Если хост его уже отпустил (пауза, «Стоп», молчание бота) — поставить снова."""
        self.at = (target, y)
        try:
            self.device.touch("move", target, y, self.pointer)
        except CallError as exc:
            if exc.code != "bad_params":
                raise
            # The host releases every finger on a pause, a lost device or 5 s of silence; `move` then answers
            # bad_params («палец отпущен»). Press it down again at the new point and go on.
            log.debug("палец %d отпущен хостом (%s): ставлю снова", self.pointer, exc.message)
            self.device.touch("down", target, y, self.pointer)
            self.device.press_open(skip=self.pointer)   # the other open fingers went up at the same moment

    def press(self) -> None:
        """Поставить палец туда, где он был (хост отпустил его сам)."""
        self.device.touch("down", self.at[0], self.at[1], self.pointer)

    def __repr__(self) -> str:
        return f"<Finger {self.pointer}>"


class Device:
    def __init__(self, call: Callable[..., Any], gate: Callable[[], None], wait_resume: Callable[[float], bool],
                 info: dict[str, Any], game_packages: list[str] | None = None,
                 check: Callable[[], None] | None = None, input_closed: Callable[[], bool] | None = None,
                 on_stopping: Callable[[], None] | None = None, alive: Callable[[], None] | None = None) -> None:
        self._call = call
        self._gate = gate
        self._check = check or (lambda: None)
        self._alive = alive or (lambda: None)
        self._wait_resume = wait_resume
        self._input_closed = input_closed or (lambda: False)
        self._on_stopping = on_stopping or (lambda: None)
        self._said_closed = False
        #: bots with a workspace wait for the game; older ones get CallError("not_foreground") as before
        self.wait_game = False
        self._shm = _SharedMemory()
        self._frame_lock = threading.Lock()
        #: пальцы внутри открытых блоков `with device.finger(...)`: их SDK ставит обратно после паузы
        self._open: dict[int, Finger] = {}
        self._open_lock = threading.Lock()
        #: пальцы, которые бот опустил сам (`touch("down", ...)`): по ним SDK шлёт хосту признак жизни
        self._down: set[int] = set()
        self.info: dict[str, Any] = dict(info or {})
        self.game_packages = list(game_packages or [])
        self.last_frame: Frame | None = None

    # ------------------------------------------------------------------ info
    @property
    def size(self) -> tuple[int, int]:
        """(width, height) of the last frame, or of the screen from `hello` before the first frame."""
        if self.last_frame is not None:
            return self.last_frame.size
        return int(self.info.get("width") or 0), int(self.info.get("height") or 0)

    def refresh_info(self) -> dict[str, Any]:
        self.info.update(self._call("device.info", {}) or {})
        return self.info

    # ---------------------------------------------------------------- frames
    def frame(self, max_side: int = 0, fmt: str = "bgr") -> Frame:
        """Fresh screenshot of the device as a BGR Frame."""
        self._check()
        with self._frame_lock:
            result = self._call("device.frame", {"format": fmt, "max_side": int(max_side)})
            data = self._payload(result)
            w, h = int(result.get("width") or 0), int(result.get("height") or 0)
            seq, ts = int(result.get("seq") or 0), float(result.get("ts") or 0.0)
            if result.get("format", fmt) == "bgr":
                if len(data) < w * h * 3 or w <= 0 or h <= 0:
                    raise CallError("internal", f"frame is {len(data)} bytes, expected {w}x{h}x3", "device.frame")
                image = np.frombuffer(data, dtype=np.uint8, count=w * h * 3).reshape(h, w, 3).copy()
                frame = Frame(image, seq, ts)
            else:
                frame = Frame.decode(data, seq, ts)
            self.last_frame = frame
            return frame

    def _payload(self, result: dict[str, Any]) -> bytes:
        if result.get("inline") is not None:
            return base64.b64decode(result["inline"])
        shm = result.get("shm") or {}
        if not shm.get("name"):
            raise CallError("internal", "frame has neither shm nor inline data", "device.frame")
        return self._shm.read(str(shm["name"]), int(shm.get("size") or 0), int(shm.get("capacity") or 0))

    # ----------------------------------------------------------------- input
    def _norm(self, x: Any, y: Any) -> tuple[float, float]:
        if is_norm(x, y):
            return float(x), float(y)
        w, h = self.size
        if w <= 0 or h <= 0:
            raise CallError("bad_params", "pixel coordinates need a frame first (call device.frame())")
        return min(max(float(x) / w, 0.0), 1.0), min(max(float(y) / h, 0.0), 1.0)

    def _wait_for_game(self) -> None:
        """Another app is on the screen (a call, a notification, the player looked away): wait like on a pause."""
        log.warning("на экране не игра: жду, пока она вернётся")
        while True:
            time.sleep(1.0)
            self._alive()                # бот ждёт, но он жив: пальцы отпускать не надо
            self._gate()                 # «Стоп» ends the wait
            if self.game_open():
                log.info("игра снова на экране")
                return

    def _input(self, method: str, params: dict[str, Any]) -> Any:
        self._gate()
        if self._input_closed():
            # The host closed input with the `stop` message (input: "closed"): on_stop can still log and save,
            # but every tap is refused anyway. Say it once at debug and let the bot finish its work in peace.
            if not self._said_closed:
                self._said_closed = True
                log.debug("ввод закрыт («Стоп»): %s и дальнейшие нажатия пропускаются", method)
            return {}
        try:
            return self._call(method, params)
        except CallError as exc:
            if exc.code == "stopping":
                self._on_stopping()
                raise Stopped("stop") from exc
            if exc.code == "not_foreground" and self.wait_game:
                self._wait_for_game()
                return self._input(method, params)
            if exc.code != "paused":
                raise
        # The user took the phone; wait until the host resumes us, then try once more.
        while not self._wait_resume(1.0):
            self._gate()
        self._gate()
        return self._call(method, params)

    def tap(self, target: PointLike | float, y: float | None = None) -> None:
        """Tap a point: device.tap(540, 1200), device.tap(0.5, 0.8), device.tap(match)."""
        nx, ny = self._norm(*as_xy(target, y))
        self._input("device.tap", {"x": nx, "y": ny})

    def hold(self, target: PointLike | float, y: float | None = None, ms: int = 600) -> None:
        nx, ny = self._norm(*as_xy(target, y))
        self._input("device.hold", {"x": nx, "y": ny, "ms": int(ms)})

    def swipe(self, start: PointLike, end: PointLike, ms: int = 300) -> None:
        x1, y1 = self._norm(*as_xy(start))
        x2, y2 = self._norm(*as_xy(end))
        self._input("device.swipe", {"x1": x1, "y1": y1, "x2": x2, "y2": y2, "ms": int(ms)})

    def touch(self, action: str, target: PointLike | float, y: float | None = None, pointer: int = 0) -> None:
        """Low-level multi-touch: action "down" / "move" / "up", pointer 0..9."""
        if action not in ("down", "move", "up"):
            raise ValueError("action is down, move or up")
        nx, ny = self._norm(*as_xy(target, y))
        self._input("device.touch", {"action": action, "pointer": int(pointer), "x": nx, "y": ny})
        if action == "up":
            self._down.discard(int(pointer))
        else:
            self._down.add(int(pointer))

    def release(self) -> None:
        """Отпустить все пальцы бота (хост делает это и сам: пауза, «Стоп», ошибка, выход)."""
        try:
            self._call("device.release", {})
        except CallError as exc:
            if exc.code not in ("unknown_method", "unsupported"):
                raise

    @contextmanager
    def finger(self, pointer: int, start: PointLike | float, y: float | None = None) -> Iterator[Finger]:
        """Палец, который держат: `down` на входе, `up` на выходе — даже если внутри случилась ошибка.

            with self.device.finger(0, (0.2, 0.8)) as move, self.device.finger(1, (0.8, 0.8)) as aim:
                move.move((0.25, 0.70))      # левый стик: бежим вперёд
                aim.move((0.85, 0.75))       # правый стик: целимся
                self.sleep(1.2)              # оба пальца всё это время держат стики
        """
        if not isinstance(pointer, int) or isinstance(pointer, bool) or not 0 <= pointer <= 9:
            raise ValueError("pointer — число от 0 до 9")
        hand = Finger(self, pointer, start, y)
        self.touch("down", start, y, pointer)
        with self._open_lock:
            self._open[pointer] = hand
        try:
            yield hand
        finally:
            with self._open_lock:
                if self._open.get(pointer) is hand:
                    del self._open[pointer]
            try:
                self.touch("up", hand.at[0], hand.at[1], pointer)
            except Exception:  # noqa: BLE001 - the finger is released by the host anyway; never hide the real error
                log.debug("палец %d: «up» не прошёл", pointer)

    @property
    def open_fingers(self) -> dict[int, Finger]:
        """Пальцы открытых блоков `with device.finger(...)`: номер -> палец."""
        with self._open_lock:
            return dict(self._open)

    @property
    def holding(self) -> bool:
        """Держит ли бот сейчас хоть один палец (и `with finger(...)`, и свой `touch("down", ...)`)."""
        return bool(self._down) or bool(self._open)

    def press_open(self, skip: int | None = None) -> int:
        """Поставить обратно пальцы открытых блоков: хост отпускает их на паузе и при потере фокуса.

        Вызывается SDK, когда приходит `resume` (до `on_resume`) и когда `move` пришлось повторить как `down`:
        палец, который только держат и никуда не двигают, сам бы так и остался наверху, и игра ждала бы вечно.
        """
        pressed = 0
        for pointer, hand in sorted(self.open_fingers.items()):
            if pointer == skip:
                continue
            try:
                hand.press()
                pressed += 1
            except Exception as exc:  # noqa: BLE001 - a lost device must not break on_resume
                log.debug("палец %d не удалось поставить обратно: %s", pointer, exc)
        return pressed

    def key(self, key: str | int, action: str = "press") -> None:
        """Android key: "back", "home", "recents", "enter", ... or a keycode number."""
        params: dict[str, Any] = {"action": action}
        if isinstance(key, int):
            params["code"] = key
        elif key in _KEYS:
            params["key"] = key
        else:
            raise ValueError(f"unknown key {key!r}; use one of {sorted(_KEYS)} or a keycode")
        self._input("device.key", params)

    def back(self) -> None:
        self.key("back")

    def home(self) -> None:
        self.key("home")

    def text(self, text: str) -> None:
        self._input("device.text", {"text": str(text)[:1000]})

    # ------------------------------------------------------------------ apps
    def foreground(self) -> str:
        """Package of the app on screen ("" if unknown)."""
        return str((self._call("device.app", {"action": "foreground"}) or {}).get("package") or "")

    def game_open(self) -> bool:
        """True if one of the manifest's game packages is on screen (True when the manifest lists none)."""
        return not self.game_packages or self.foreground() in self.game_packages

    def start_app(self, package: str | None = None) -> None:
        self._input("device.app", {"action": "start", "package": package or self._default_package()})

    def stop_app(self, package: str | None = None) -> None:
        self._input("device.app", {"action": "stop", "package": package or self._default_package()})

    def _default_package(self) -> str:
        if not self.game_packages:
            raise ValueError("the manifest has no game.packages; pass the package name")
        return self.game_packages[0]

    def clipboard(self, text: str | None = None) -> str:
        params = {} if text is None else {"text": str(text)}
        return str((self._call("device.clipboard", params) or {}).get("text") or "")

    def push_file(self, path: str, name: str | None = None) -> str:
        params = {"path": str(path)}
        if name:
            params["name"] = name
        return str((self._call("device.push_file", params) or {}).get("remote") or "")

    def close(self) -> None:
        self._shm.close()
