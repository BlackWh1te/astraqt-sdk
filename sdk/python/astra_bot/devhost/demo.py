"""Демо-экран: устройство без телефона (docs/WORKSPACE.md, раздел 9).

Без сценария показывает сетку и касания. Со сценарием ведёт себя как простая игра: меню, поиск матча, бой со
стиками и экран результата. Кадр рисуется в момент запроса из состояния на эту секунду, поэтому бот видит
ровно то, что успело произойти.

    backend = DemoBackend("demo/scene.json", size=(1600, 900), seed=7)
    DevHost(folder, backend).start()
"""
from __future__ import annotations

import json
from pathlib import Path
import random
import threading
import time
from typing import Any, Callable

import numpy as np

from .backends import Backend, HostError

SIZES = ((1600, 900), (1600, 896), (1920, 1080))
RESULT_COLORS = {"win": "#2ecc71", "loss": "#e74c3c", "draw": "#f1c40f", "unknown": "#7f8c8d"}
GRID_STEP = 100
DEFAULT_PACKAGE = "com.astra.demo"
DEFAULT_COLOR = "#141a2e"
FINGER_COLOR = "#f5a623"
CODE_BITS = 32


def _bgr(color: Any, default: tuple[int, int, int] = (20, 26, 46)) -> tuple[int, int, int]:
    """«#rrggbb» -> (B, G, R)."""
    text = str(color or "").strip().lstrip("#")
    if len(text) not in (6, 8):
        return default
    try:
        r, g, b = int(text[0:2], 16), int(text[2:4], 16), int(text[4:6], 16)
    except ValueError:
        return default
    return b, g, r


class DemoBackend(Backend):
    """Экран «Демо» у тестового бота: телефон, аккаунт и настоящий матч не нужны."""
    name = "demo"
    kind = "demo"

    def __init__(self, scene: str | Path | dict[str, Any] | None = None, size: tuple[int, int] = (1600, 900),
                 seed: int | None = None, clock: Callable[[], float] = time.monotonic, package: str = "") -> None:
        self.clock = clock
        self.size = (int(size[0]), int(size[1]))
        if self.size[0] < 160 or self.size[1] < 90:
            raise HostError("bad_params", "размер демо-экрана — от 160×90 точек")
        self.scene: dict[str, Any] = {}
        self.scene_path: Path | None = None
        if isinstance(scene, dict):
            self.scene = scene
        elif scene is not None:
            self.scene_path = Path(scene)
            try:
                self.scene = json.loads(self.scene_path.read_text(encoding="utf-8-sig"))
            except (OSError, ValueError) as exc:
                raise HostError("bad_params", f"сценарий демо-экрана не читается: {exc}") from exc
            if not isinstance(self.scene, dict):
                raise HostError("bad_params", "сценарий демо-экрана — объект JSON")
        self.random = random.Random(seed)
        self.package = package          # игра бота из манифеста: на демо-экране открыта именно она
        self.session = self.random.randrange(1, 1 << 20)
        self.scene_size = tuple(int(v) for v in (self.scene.get("size") or self.size))[:2] or self.size
        self.screens: dict[str, Any] = self.scene.get("screens") or {}
        self.start = str(self.scene.get("start") or next(iter(self.screens), ""))
        self.results: list[str] = [str(r) for r in (self.scene.get("results") or [])]
        self.vars: dict[str, int] = {str(k): 0 for k in (self.scene.get("vars") or {})}
        self.var_max: dict[str, int] = {str(k): max(1, int(v)) for k, v in (self.scene.get("vars") or {}).items()}
        self.screen = self.start
        self.match_number = 0
        self.result = ""
        self.results_taken = 0
        self.fingers: dict[int, tuple[float, float]] = {}
        self.held: dict[int, str] = {}           # палец -> стик, который он держит
        self.connected = True
        self.background_on = False
        self.actions: list[dict[str, Any]] = []
        self._lock = threading.RLock()
        self._entered = clock()
        self._ticked = clock()
        self._held_ms = 0.0
        self._frames = 0

    # -------------------------------------------------------------- device
    def info(self) -> dict[str, Any]:
        w, h = self.size
        return {"id": "demo:0", "kind": self.kind, "model": str(self.scene.get("title") or "Демо-экран"),
                "width": w, "height": h, "rotation": 0 if h >= w else 1}

    def foreground(self) -> str:
        if self.background_on:
            return "com.android.launcher"
        return str(self.scene.get("package") or self.package or DEFAULT_PACKAGE)

    def background(self, on: bool = True) -> None:
        """Кнопка «Свернуть игру»: на экране другое приложение."""
        self.background_on = bool(on)

    def disconnect(self) -> None:
        """Кнопка «Отключить»: устройство потеряно."""
        self.connected = False

    def connect(self) -> None:
        self.connected = True

    def close(self) -> None:
        self.connected = False

    def _alive(self) -> None:
        if not self.connected:
            raise HostError("device_lost", "демо-экран отключён")

    # --------------------------------------------------------------- state
    def _screen(self) -> dict[str, Any]:
        value = self.screens.get(self.screen)
        return value if isinstance(value, dict) else {}

    def _goto(self, name: str) -> None:
        self.screen = str(name)
        self._entered = self.clock()
        self._held_ms = 0.0

    def _next_result(self) -> str:
        if not self.results:
            return "win"
        value = self.results[self.results_taken % len(self.results)]
        self.results_taken += 1
        return value

    def _sticks_held(self, names: list[str]) -> bool:
        """Время идёт, только пока каждый названный стик держит свой, отдельный палец."""
        pointers: set[int] = set()
        for name in names:
            owner = next((p for p, stick in self.held.items() if stick == name and p not in pointers), None)
            if owner is None:
                return False
            pointers.add(owner)
        return True

    def tick(self) -> None:
        """Перейти по `after`, если время этого экрана вышло. Вызывается перед кадром и на каждом касании."""
        with self._lock:
            now = self.clock()
            delta = max(0.0, now - self._ticked) * 1000.0
            self._ticked = now
            after = self._screen().get("after")
            if not isinstance(after, dict):
                return
            held = [str(s) for s in (after.get("held") or [])]
            if held:
                if self._sticks_held(held):
                    self._held_ms += delta
                passed = self._held_ms
            else:
                passed = max(0.0, now - self._entered) * 1000.0
            if passed < float(after.get("ms") or 0):
                return
            target = str(after.get("goto") or self.start)
            if self._screen().get("match") == "find":
                outcome = self._next_result()
                if outcome == "cancel":
                    self._goto(self.start)                 # поиск отменён: матча не было
                    return
                self.match_number += 1
                if outcome == "lost":
                    self.result = ""
                    self._goto(self.start)                 # обрыв связи: экрана результата нет
                    return
                self.result = outcome
            self._goto(target)

    # --------------------------------------------------------------- input
    def _scene_xy(self, x: int, y: int) -> tuple[float, float]:
        sw, sh = self.scene_size
        return x * sw / max(self.size[0], 1), y * sh / max(self.size[1], 1)

    def _record(self, **action: Any) -> None:
        self.actions.append(dict(action, ts=time.time(), screen=self.screen))
        del self.actions[:-5000]

    def touch(self, action: str, pointer: int, x: int, y: int) -> None:
        self._alive()
        self.tick()
        with self._lock:
            point = self._scene_xy(x, y)
            self._record(kind="touch", action=action, pointer=pointer, x=x, y=y)
            if action == "up":
                self.fingers.pop(pointer, None)
                self.held.pop(pointer, None)
                self._zone(point)
                return
            if action == "down" and pointer not in self.fingers:
                stick = self._stick_at(point)
                if stick:
                    self.held[pointer] = stick
            self.fingers[pointer] = point

    def _stick_at(self, point: tuple[float, float]) -> str:
        for stick in self._screen().get("sticks") or []:
            if not isinstance(stick, dict):
                continue
            at, r = stick.get("at") or (0, 0), float(stick.get("r") or 0)
            if (point[0] - float(at[0])) ** 2 + (point[1] - float(at[1])) ** 2 <= r * r:
                return str(stick.get("id") or "")
        return ""

    def _zone(self, point: tuple[float, float]) -> None:
        for zone in self._screen().get("zones") or []:
            if not isinstance(zone, dict):
                continue
            rect = zone.get("rect") or (0, 0, 0, 0)
            x, y, w, h = (float(v) for v in rect)
            if not (x <= point[0] <= x + w and y <= point[1] <= y + h):
                continue
            name = zone.get("next")
            if name and str(name) in self.vars:
                key = str(name)
                self.vars[key] = (self.vars[key] + 1) % self.var_max[key]
            if zone.get("goto"):
                self._goto(str(zone["goto"]))
            return

    def tap(self, x: int, y: int) -> None:
        self.touch("down", 0, x, y)
        self.touch("up", 0, x, y)

    def hold(self, x: int, y: int, ms: int) -> None:
        self.touch("down", 0, x, y)
        time.sleep(min(max(ms, 0), 10000) / 1000.0)
        self.touch("up", 0, x, y)

    def swipe(self, x1: int, y1: int, x2: int, y2: int, ms: int) -> None:
        self.touch("down", 0, x1, y1)
        self.touch("move", 0, x2, y2)
        self.touch("up", 0, x2, y2)

    def key(self, code: int, action: str) -> None:
        self._alive()
        self._record(kind="key", code=code, action=action)
        if code == 4 and action in ("press", "down"):      # «назад» возвращает в начало
            self._goto(self.start)

    def text(self, text: str) -> None:
        self._alive()
        self._record(kind="text", text=text)

    def app(self, action: str, package: str) -> None:
        self._alive()
        self._record(kind="app", action=action, package=package)
        if action == "start":
            self.background_on = False
            self._goto(self.start)
        elif action == "stop":
            self.background_on = True

    def clipboard(self, text: str | None) -> str:
        if text is not None:
            self._clip = text
        return getattr(self, "_clip", "")

    # -------------------------------------------------------------- drawing
    def frame(self) -> np.ndarray:
        """Кадр на эту секунду: сначала сдвигаем время сценария, потом рисуем."""
        self._alive()
        self.tick()
        import cv2
        with self._lock:
            sw, sh = self.scene_size
            if self.background_on:
                image = np.full((sh, sw, 3), 24, dtype=np.uint8)
                self._text(cv2, image, (0, sh // 2 - 40, sw, 80), "Игра свёрнута", 48, "#9aa3b2")
            elif self.screens:
                image = self._draw_screen(cv2, sw, sh)
            else:
                image = self._draw_grid(cv2, sw, sh)
            for pointer, (x, y) in sorted(self.fingers.items()):
                cv2.circle(image, (int(x), int(y)), 36, _bgr(FINGER_COLOR), 4)
                self._text(cv2, image, (int(x) - 20, int(y) - 14, 40, 28), str(pointer), 26, "#ffffff")
            self._frames += 1
            if (sw, sh) != self.size:
                image = cv2.resize(image, self.size, interpolation=cv2.INTER_NEAREST)
            return np.ascontiguousarray(image)

    def _draw_grid(self, cv2: Any, sw: int, sh: int) -> np.ndarray:
        image = np.full((sh, sw, 3), 32, dtype=np.uint8)
        line = _bgr("#2a3350")
        for x in range(0, sw, GRID_STEP):
            cv2.line(image, (x, 0), (x, sh), line, 1)
        for y in range(0, sh, GRID_STEP):
            cv2.line(image, (0, y), (sw, y), line, 1)
        cv2.line(image, (sw // 2, 0), (sw // 2, sh), _bgr("#3f6bf2"), 2)
        cv2.line(image, (0, sh // 2), (sw, sh // 2), _bgr("#3f6bf2"), 2)
        self._text(cv2, image, (0, 20, sw, 40), f"Демо-экран {sw}x{sh}", 34, "#ffffff")
        return image

    def _draw_screen(self, cv2: Any, sw: int, sh: int) -> np.ndarray:
        screen = self._screen()
        image = np.zeros((sh, sw, 3), dtype=np.uint8)
        image[:, :] = _bgr(screen.get("color") or self.scene.get("color") or DEFAULT_COLOR)
        for item in screen.get("draw") or []:
            if isinstance(item, dict):
                self._draw_item(cv2, image, item)
        for stick in screen.get("sticks") or []:
            if not isinstance(stick, dict):
                continue
            at, r = stick.get("at") or (0, 0), int(float(stick.get("r") or 0))
            cv2.circle(image, (int(at[0]), int(at[1])), r, _bgr("#3a4668"), 3)
        return image

    def _draw_item(self, cv2: Any, image: np.ndarray, item: dict[str, Any]) -> None:
        kind = str(item.get("kind") or "rect")
        rect = tuple(int(float(v)) for v in (item.get("rect") or (0, 0, 0, 0)))[:4]
        if len(rect) != 4:
            return
        x, y, w, h = rect
        if kind == "rect":
            cv2.rectangle(image, (x, y), (x + w, y + h), _bgr(item.get("color"), (63, 107, 242)), -1)
        elif kind == "text":
            self._text(cv2, image, rect, str(item.get("text") or ""), int(item.get("size") or 32),
                       item.get("color") or "#ffffff")
        elif kind == "result":
            cv2.rectangle(image, (x, y), (x + w, y + h), _bgr(RESULT_COLORS.get(self.result, "#7f8c8d")), -1)
        elif kind == "code":
            self._code(cv2, image, rect, item)
        elif kind == "image":
            self._image(cv2, image, rect, item)

    def _code(self, cv2: Any, image: np.ndarray, rect: tuple[int, int, int, int], item: dict[str, Any]) -> None:
        """Клетки слева направо, старший бит первый: белая — 1, чёрная — 0."""
        x, y, w, h = rect
        bits = int(item.get("bits") or CODE_BITS)
        name = str(item.get("value") or "")
        value = (self.session << 12 | self.match_number & 0xFFF) if name == "match" else self.vars.get(name, 0)
        cell = w / max(bits, 1)
        for i in range(bits):
            on = (value >> (bits - 1 - i)) & 1
            x0 = int(x + i * cell)
            x1 = int(x + (i + 1) * cell)
            cv2.rectangle(image, (x0, y), (x1, y + h), (255, 255, 255) if on else (0, 0, 0), -1)

    def _image(self, cv2: Any, image: np.ndarray, rect: tuple[int, int, int, int], item: dict[str, Any]) -> None:
        x, y, w, h = rect
        files = item.get("files")
        name = item.get("file")
        if isinstance(files, list) and files:
            number = self.vars.get(str(item.get("value") or ""), 0)
            name = files[number % len(files)]
        path = (self.scene_path.parent / str(name)) if (self.scene_path and name) else None
        picture = None
        if path is not None and path.is_file():
            picture = cv2.imdecode(np.fromfile(str(path), dtype=np.uint8), cv2.IMREAD_COLOR)
        if picture is None:
            cv2.rectangle(image, (x, y), (x + w, y + h), _bgr("#3a4668"), -1)
            return
        image[y:y + h, x:x + w] = cv2.resize(picture, (max(w, 1), max(h, 1)), interpolation=cv2.INTER_AREA)

    def _text(self, cv2: Any, image: np.ndarray, rect: tuple[int, int, int, int], text: str, size: int,
              color: Any) -> None:
        x, y, w, h = rect
        scale = max(0.3, size / 30.0)
        thickness = max(1, int(round(scale * 1.6)))
        (tw, th), _ = cv2.getTextSize(text, cv2.FONT_HERSHEY_SIMPLEX, scale, thickness)
        cv2.putText(image, text, (int(x + (w - tw) / 2), int(y + (h + th) / 2)), cv2.FONT_HERSHEY_SIMPLEX,
                    scale, _bgr(color, (255, 255, 255)), thickness, cv2.LINE_AA)

    def __repr__(self) -> str:
        return f"<DemoBackend {self.size[0]}x{self.size[1]} screen={self.screen or '—'} match={self.match_number}>"
