"""Клавиши и мышь (`self.keys`, `self.mouse`): бот играет теми же кнопками, что и человек в Astra Qt.

Раскладка (где на экране какая кнопка) — файл в формате профилей Astra Qt: свой, из папки бота (поле `layout` в
astra-bot.json), или профиль, который выбрал пользователь. Клавиши и движение мыши SDK сам переводит в касания
(`device.touch`), поэтому всё, что уже умеет устройство, работает и здесь: пауза, «Стоп», чужое приложение на экране,
отпускание пальцев при ошибке. Настройки мыши пользователя, размер окна и активное окно ни на что не влияют.
"""
from __future__ import annotations

from contextlib import contextmanager
import json
import logging
import math
from pathlib import Path
import threading
import time
from typing import Any, Callable, Iterator

from .errors import CallError

log = logging.getLogger("astra_bot")

#: Единица движения мыши: пиксель в окне телефона такой ширины при чувствительности 1,0.
REFERENCE_WIDTH = 1920.0
STEP_SEC = 0.012            # движения уходят до 83 раз в секунду: предел хоста 120 на все пальцы
UNITS_PER_MS = 3.75         # скорость поворота, если `ms` не задан (как у инструмента look в MCP)
LOOK_IDLE_SEC = 0.3         # столько палец обзора ждёт следующего движения, потом поднимается (как в самой Astra Qt)
MAX_LAYOUT_BYTES = 256 * 1024

MOUSE_BUTTONS = {"left": "LeftButton", "right": "RightButton", "middle": "MiddleButton", "back": "BackButton", "forward": "ForwardButton"}
SUPPORTED = ("KMT_CLICK", "KMT_CLICK_TWICE", "KMT_CLICK_MULTI", "KMT_DRAG", "KMT_STEER_WHEEL", "KMT_ANDROID_KEY")
_WORDS = {"space": "Key_Space", "shift": "Key_Shift", "ctrl": "Key_Control", "control": "Key_Control", "alt": "Key_Alt", "tab": "Key_Tab",
          "enter": "Key_Return", "esc": "Key_Escape", "escape": "Key_Escape", "up": "Key_Up", "down": "Key_Down",
          "left": "Key_Left", "right": "Key_Right", "`": "Key_QuoteLeft", "=": "Key_Equal", "-": "Key_Minus"}


def _point(value: Any) -> tuple[float, float]:
    x, y = float(value["x"]), float(value["y"])
    if not (0.0 <= x <= 1.0 and 0.0 <= y <= 1.0):
        raise ValueError("координаты кнопки — доли экрана от 0 до 1")
    return x, y


class Layout:
    """Разобранная раскладка: клавиша -> что она делает, и обзор мышью."""

    def __init__(self, data: dict[str, Any], source: str = "bot") -> None:
        self.source = source
        self.keys: dict[str, tuple[str, dict[str, Any]]] = {}
        self.titles: dict[str, str] = {}
        self.problems: list[str] = []
        for number, node in enumerate(data.get("keyMapNodes") or []):
            try:
                self._add(node)
            except (AttributeError, KeyError, TypeError, ValueError) as exc:
                self.problems.append(f"кнопка {number + 1}: {exc}")
        self.look: dict[str, Any] | None = None
        look = data.get("mouseMoveMap")
        if isinstance(look, dict) and look:
            try:
                ratio = float(look.get("speedRatio") or 0)
                rx, ry = float(look.get("speedRatioX") or ratio), float(look.get("speedRatioY") or ratio / 2.25)
                if rx < 0.001 or ry < 0.001:
                    raise ValueError("нет speedRatio (или speedRatioX и speedRatioY)")
                self.look = {"at": _point(look["startPos"]), "ratio": (rx, ry)}
            except (KeyError, TypeError, ValueError) as exc:
                self.problems.append(f"обзор мышью (mouseMoveMap): {exc}")

    def _add(self, node: dict[str, Any]) -> None:
        kind = str(node.get("type") or "")
        if kind == "KMT_STEER_WHEEL":
            wheel = {"center": _point(node["centerPos"]), "id": f"wheel{len(self.keys)}"}
            for side, (dx, dy) in {"left": (-1, 0), "right": (1, 0), "up": (0, -1), "down": (0, 1)}.items():
                offset = float(node[f"{side}Offset"])
                self._bind(str(node[f"{side}Key"]), kind, {"wheel": wheel, "offset": (dx * offset, dy * offset)}, f"{node.get('comment') or 'джойстик'}: {side}")
            return
        item: dict[str, Any] = {}
        if kind in ("KMT_CLICK", "KMT_CLICK_TWICE"):
            item["at"] = _point(node["pos"])
        elif kind == "KMT_CLICK_MULTI":
            item["taps"] = [(max(0.0, float(n.get("delay") or 0)) / 1000.0, _point(n["pos"])) for n in node["clickNodes"]]
        elif kind == "KMT_DRAG":
            item.update(start=_point(node["startPos"]), end=_point(node["endPos"]), delay=max(0.0, float(node.get("startDelay") or 0)) / 1000.0,
                        speed=min(max(float(node.get("dragSpeed", 1.0)), 0.0), 1.0))
        elif kind == "KMT_ANDROID_KEY":
            item["code"] = int(node["androidKey"])
        elif not kind:
            raise ValueError("нет поля type")
        self._bind(str(node["key"]), kind, item, str(node.get("comment") or ""))

    def _bind(self, key: str, kind: str, item: dict[str, Any], title: str) -> None:
        if not key:
            raise ValueError("нет клавиши")
        self.keys[key] = (kind, item)
        self.titles[key] = title

    def find(self, key: str) -> str:
        """Имя клавиши в раскладке: «q», «Q» и «Key_Q» — одно и то же."""
        text = str(key).strip()
        for name in (text, _WORDS.get(text.lower(), ""), f"Key_{text.upper()}" if len(text) == 1 else "", f"Key_{text[:1].upper()}{text[1:]}"):
            if name and name in self.keys:
                return name
        same = next((name for name in self.keys if name.lower() == text.lower()), None)
        if same is None:
            known = ", ".join(sorted(k.replace("Key_", "") for k in self.keys)) or "пусто"
            raise ValueError(f"клавиши «{key}» нет в раскладке; есть: {known}")
        return same


def read_layout(path: Path) -> dict[str, Any]:
    """Файл раскладки из папки бота. ValueError с понятным текстом, если он не годится."""
    try:
        if path.stat().st_size > MAX_LAYOUT_BYTES:
            raise ValueError(f"{path.name}: больше 256 КБ")
        data = json.loads(path.read_text("utf-8-sig"))
    except OSError:
        raise ValueError(f"нет файла {path.name}") from None
    except ValueError as exc:
        raise ValueError(f"{path.name}: {exc}") from None
    if not isinstance(data, dict) or not (data.get("keyMapNodes") or data.get("mouseMoveMap")):
        raise ValueError(f"{path.name}: нет ни кнопок (keyMapNodes), ни обзора (mouseMoveMap)")
    return data


class _Held:
    """Палец, который держит кнопку, джойстик или обзор."""

    def __init__(self, device: Any, pointer: int, at: tuple[float, float]) -> None:
        self.at = at
        self.pointer = pointer
        self._block = device.finger(pointer, at)
        self._hand = self._block.__enter__()

    def move(self, at: tuple[float, float]) -> None:
        self.at = at
        self._hand.move(at)

    def up(self) -> None:
        self._block.__exit__(None, None, None)


class Controls:
    """Общая часть `self.keys` и `self.mouse`: раскладка и пальцы, которые сейчас заняты."""

    def __init__(self, call: Callable[..., Any], device: Any, sleep: Callable[[float], None], own_layout: Path | None = None) -> None:
        self._call = call
        self._device = device
        self._sleep = sleep
        self._own_layout = own_layout
        self._layout: Layout | None = None
        self._lock = threading.RLock()
        self._held: dict[str, Any] = {}            # клавиша -> _Held, колесо или None (держать нечего)
        self._wheels: dict[str, dict[str, Any]] = {}
        self._look: _Held | None = None
        self._look_used = 0.0
        self._used: set[int] = set()

    # ------------------------------------------------------------ раскладка
    @property
    def layout(self) -> Layout:
        if self._layout is None:
            try:
                answer = self._call("app.layout", {}) or {}
                data, source = answer.get("layout") or {}, str(answer.get("source") or "bot")
            except CallError as exc:
                if exc.code != "unknown_method" or self._own_layout is None:   # Astra Qt старше 1.5.0: своя раскладка всё равно под рукой
                    raise
                data, source = read_layout(self._own_layout), "bot"
            self._layout = Layout(data, source)
            for problem in self._layout.problems:
                log.warning("раскладка: %s", problem)
        return self._layout

    def forget_layout(self) -> None:
        """Прочитать раскладку заново при следующем нажатии (пользователь выбрал другой профиль)."""
        self.release()
        self._layout = None

    # ------------------------------------------------------------ пальцы
    @property
    def fingers(self) -> int:
        return int(self._device.info.get("fingers") or 10)

    def _finger(self, at: tuple[float, float]) -> _Held:
        with self._lock:
            busy = self._used | set(self._device.open_fingers) | set(getattr(self._device, "_down", ()))
            pointer = next((p for p in reversed(range(self.fingers)) if p not in busy), None)
            if pointer is None:
                raise CallError("busy", "на этом устройстве работает один палец: сначала отпустите клавишу или мышь" if self.fingers == 1
                                else "все десять пальцев заняты", "device.touch")
            self._used.add(pointer)
        try:
            return _Held(self._device, pointer, at)
        except BaseException:
            self._used.discard(pointer)
            raise

    def _free(self, held: _Held) -> None:
        try:
            held.up()
        finally:
            self._used.discard(held.pointer)

    def _tap(self, at: tuple[float, float], seconds: float = 0.03) -> None:
        held = self._finger(at)
        try:
            self._sleep(seconds)
        finally:
            self._free(held)

    def _glide(self, held: _Held, target: tuple[float, float], seconds: float) -> None:
        start, begun = held.at, time.monotonic()
        steps = max(1, math.ceil(seconds / STEP_SEC))
        for i in range(1, steps + 1):
            self._move(held, (start[0] + (target[0] - start[0]) * i / steps, start[1] + (target[1] - start[1]) * i / steps))
            left = begun + seconds * i / steps - time.monotonic()
            if left > 0:
                self._sleep(left)

    def _move(self, held: _Held, at: tuple[float, float]) -> None:
        at = (min(max(at[0], 0.0), 1.0), min(max(at[1], 0.0), 1.0))
        for attempt in range(4):
            try:
                held.move(at)
                return
            except CallError as exc:
                if exc.code != "rate_limited" or attempt == 3:
                    raise
                self._sleep(0.05)

    # ------------------------------------------------------------ клавиши
    def down(self, key: str) -> None:
        name = self.layout.find(key)
        if name in self._held:
            return
        kind, item = self.layout.keys[name]
        if kind == "KMT_CLICK":
            self._held[name] = self._finger(item["at"])
        elif kind == "KMT_STEER_WHEEL":
            self._held[name] = None
            self._steer(item["wheel"], name, item["offset"])
        elif kind == "KMT_CLICK_TWICE":
            self._held[name] = None
            self._tap(item["at"])
        elif kind == "KMT_CLICK_MULTI":
            self._held[name] = None
            for delay, at in item["taps"]:
                self._sleep(delay)
                self._tap(at)
        elif kind == "KMT_DRAG":
            self._held[name] = None
            self._drag(item)
        elif kind == "KMT_ANDROID_KEY":
            self._held[name] = None
            self._device.key({3: "home", 4: "back"}.get(item["code"], item["code"]))
        elif self.layout.source == "user":     # прицел и макросы профиля умеет только сама Astra Qt
            self._call("app.press_key", {"key": name, "action": "down"})
            self._held[name] = "host"
        else:
            raise ValueError(f"кнопка «{key}» типа {kind} из бота не нажимается; есть: {', '.join(SUPPORTED)}")

    def up(self, key: str) -> None:
        name = self.layout.find(key)
        if name not in self._held:
            return
        held = self._held.pop(name)
        kind, item = self.layout.keys[name]
        if isinstance(held, _Held):
            self._free(held)
        elif held == "host":
            self._call("app.press_key", {"key": name, "action": "up"})
        elif kind == "KMT_STEER_WHEEL":
            self._steer(item["wheel"], name, None)
        elif kind == "KMT_CLICK_TWICE":
            self._tap(item["at"])

    def _steer(self, wheel: dict[str, Any], name: str, offset: tuple[float, float] | None) -> None:
        state = self._wheels.setdefault(wheel["id"], {"sides": {}, "finger": None})
        if offset is None:
            state["sides"].pop(name, None)
        else:
            state["sides"][name] = offset
        if not state["sides"]:
            held, state["finger"] = state["finger"], None
            if held is not None:
                self._free(held)
            return
        if state["finger"] is None:
            state["finger"] = self._finger(wheel["center"])
        cx, cy = wheel["center"]
        target = (cx + sum(o[0] for o in state["sides"].values()), cy + sum(o[1] for o in state["sides"].values()))
        self._glide(state["finger"], target, 0.06)

    def _drag(self, item: dict[str, Any]) -> None:
        (x1, y1), (x2, y2) = item["start"], item["end"]
        slow = 1.0 - item["speed"]
        steps = max(abs(x2 - x1), abs(y2 - y1)) / 0.01          # как в Astra Qt: точка на каждый процент экрана
        held = self._finger(item["start"])
        try:
            self._sleep(item["delay"])
            self._glide(held, item["end"], max(0.05, steps * (1.5 + slow * 33.5) / 1000.0))
        finally:
            self._free(held)

    # ------------------------------------------------------------ обзор
    def look(self, dx: float, dy: float, ms: float | None) -> None:
        look = self.layout.look
        if look is None:
            raise ValueError("в раскладке нет обзора мышью (mouseMoveMap)")
        width, height = self._device.size
        tall = REFERENCE_WIDTH * (height / width if width and height else 9 / 16)
        total = (float(dx) / look["ratio"][0] / REFERENCE_WIDTH, float(dy) / look["ratio"][1] / tall)
        ax, ay = look["at"]
        # Настолько палец отходит от начала, потом поднимается и ставится заново (те же границы, что в Astra Qt).
        rx, ry = max(0.08, min(ax - 0.03, 0.97 - ax)), max(0.08, min(ay - 0.03, 0.97 - ay))
        seconds = min(max(max(abs(dx), abs(dy)) / UNITS_PER_MS if ms is None else float(ms), 0.0), 5000.0) / 1000.0
        steps = max(1, math.ceil(seconds / STEP_SEC), math.ceil(abs(total[0]) / rx), math.ceil(abs(total[1]) / ry))
        sx, sy = total[0] / steps, total[1] / steps
        begun = time.monotonic()
        try:
            for i in range(1, steps + 1):
                if self._look is None:
                    self._look = self._finger((ax, ay))
                x, y = self._look.at[0] + sx, self._look.at[1] + sy
                if abs(x - ax) > rx + 1e-9 or abs(y - ay) > ry + 1e-9:
                    self.end_look()
                    self._look = self._finger((ax, ay))
                    x, y = ax + sx, ay + sy
                self._move(self._look, (x, y))
                self._look_used = time.monotonic()
                left = begun + seconds * i / steps - time.monotonic()
                if left > 0:
                    self._sleep(left)
        except BaseException:
            self.end_look()
            raise
        if self.fingers == 1:
            self.end_look()      # палец один: он нужен следующему нажатию

    def end_look(self) -> None:
        held, self._look = self._look, None
        if held is not None:
            self._free(held)

    def pulse(self) -> None:
        """Зовёт SDK между шагами бота: палец обзора, который давно не двигался, пора поднять."""
        if self._look is not None and time.monotonic() - self._look_used > LOOK_IDLE_SEC:
            self.end_look()

    def release(self) -> None:
        """Отпустить всё, что держат клавиши и мышь."""
        for name in list(self._held):
            try:
                self.up(name)
            except Exception as exc:  # noqa: BLE001 - остальные клавиши всё равно надо отпустить
                log.debug("клавиша %s: %s", name, exc)
        self._held.clear()
        self.end_look()


class Keys:
    """`self.keys`: клавиши раскладки.

        self.keys.press("Q")              нажать и отпустить
        self.keys.hold("W", 1.5)          держать полторы секунды
        with self.keys.held("W", "Shift"):
            self.mouse.move(300, 0)       бежим и поворачиваем камеру
    """

    def __init__(self, controls: Controls) -> None:
        self._controls = controls

    @property
    def names(self) -> dict[str, str]:
        """Клавиши раскладки и подписи к ним: {"Key_Q": "Атака"}."""
        return dict(self._controls.layout.titles)

    @property
    def source(self) -> str:
        """Чья раскладка: "bot" (из папки бота) или "user" (профиль пользователя)."""
        return self._controls.layout.source

    def down(self, key: str) -> None:
        self._controls.down(key)

    def up(self, key: str) -> None:
        self._controls.up(key)

    def press(self, key: str, ms: int = 60) -> None:
        with self.held(key):
            self._controls._sleep(max(0, ms) / 1000.0)

    def hold(self, key: str, seconds: float) -> None:
        with self.held(key):
            self._controls._sleep(seconds)

    @contextmanager
    def held(self, *keys: str) -> Iterator["Keys"]:
        """Держать клавиши, пока идёт блок. Отпускаются и при ошибке."""
        pressed: list[str] = []
        try:
            for key in keys:
                pressed.append(key)
                self.down(key)
            yield self
        finally:
            for key in reversed(pressed):
                self.up(key)

    def release(self) -> None:
        """Отпустить все клавиши и мышь."""
        self._controls.release()

    def reload(self) -> None:
        """Перечитать раскладку: пользователь выбрал другой профиль."""
        self._controls.forget_layout()


class Mouse:
    """`self.mouse`: обзор и кнопки мыши.

        self.mouse.move(400, 0)           камера вправо; одна и та же команда — один и тот же поворот на любом ПК
        self.mouse.move(0, -150, ms=300)  вверх, плавно за 0,3 с
        self.mouse.click()                левая кнопка
    """

    def __init__(self, controls: Controls) -> None:
        self._controls = controls

    def move(self, dx: float, dy: float, ms: float | None = None) -> None:
        """Сдвинуть мышь на dx вправо и dy вниз.

        Единица — пиксель движения мыши в окне телефона шириной 1920 точек при чувствительности 1,0. Чувствительность, DPI и
        размер окна у пользователя не важны. `ms` — за сколько повернуть (до 5000), без него 3750 единиц в секунду.
        """
        self._controls.look(dx, dy, ms)

    @staticmethod
    def _button(button: str) -> str:
        if button not in MOUSE_BUTTONS:
            raise ValueError(f"кнопка мыши: {', '.join(MOUSE_BUTTONS)}")
        return MOUSE_BUTTONS[button]

    def down(self, button: str = "left") -> None:
        self._controls.down(self._button(button))

    def up(self, button: str = "left") -> None:
        self._controls.up(self._button(button))

    def click(self, button: str = "left", ms: int = 60) -> None:
        name = self._button(button)
        try:
            self._controls.down(name)
            self._controls._sleep(max(0, ms) / 1000.0)
        finally:
            self._controls.up(name)
