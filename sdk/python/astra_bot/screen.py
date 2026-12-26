"""`self.screen`: координаты одного телефона на любом экране (docs/dev/13-any-screen.md). Пользоваться не обязательно.

    self.screen.tap(1290, 2950, anchor="bottom right")   # пиксели СВОЕГО снимка, угол — на экране игрока
    hit = self.screen.find("templates/play.png")         # масштаб и место шаблона SDK знает сам
    if hit:
        self.screen.tap(hit)

Размер своего снимка пишут в манифест (`screen.base_width`, `screen.base_height`). Чужой экран SDK измеряет теми же
единицами: на 1080x2400 при базе 1440x3120 рабочий экран — 1440x3200. Элементы на нём того же размера, а места
считаются от своего края экрана: игры прижимают кнопки к краям и углам, а не растягивают картинку.
"""
from __future__ import annotations

from dataclasses import dataclass
import json
import logging
import math
from pathlib import Path
import time
from typing import Any, Callable

import numpy as np

from . import vision
from .frame import Frame, Match, Point, PointLike, is_norm, is_norm_region

log = logging.getLogger("astra_bot")

Size = tuple[float, float]
Rect = tuple[float, float, float, float]
#: файл рядом с шаблонами: откуда вырезан каждый (пишут `astra-bot crop` и cv_crop)
PLACES_FILE = "places.json"
SCALES = ("short", "width", "height", "auto")
#: запас вокруг места шаблона, доля короткой стороны: вырез камеры и панель кнопок сдвигают край
MARGIN = 0.1
_X = {"left": "start", "right": "end"}
_Y = {"top": "start", "bottom": "end"}


# ------------------------------------------------------------------ anchors
def parse_anchor(anchor: str | None) -> tuple[str | None, str | None]:
    """«bottom right» -> («end», «end»). None по оси — SDK выберет ближайший край сам."""
    ax = ay = rest = None
    for word in str(anchor or "").replace("-", " ").lower().split():
        if word in _X and ax is None:
            ax = _X[word]
        elif word in _Y and ay is None:
            ay = _Y[word]
        elif word in ("center", "stretch") and rest is None:
            rest = word
        else:
            raise ValueError(f"anchor {anchor!r}: слова left, right, top, bottom, center, stretch, например \"bottom right\"")
    return ax or rest, ay or rest


def _nearest(value: float, base: float) -> str:
    return "start" if value < base / 3 else "end" if value > base * 2 / 3 else "center"


def _shift(value: float, base: float, size: float, how: str) -> float:
    if how == "stretch":
        return value * size / base
    return value + {"start": 0.0, "center": (size - base) / 2, "end": size - base}[how]


def place_point(x: float, y: float, base: Size, size: Size, anchor: str | None = None) -> tuple[float, float]:
    """Точка снимка `base` -> точка рабочего экрана `size` (единицы одни и те же)."""
    ax, ay = parse_anchor(anchor)
    return (_shift(x, base[0], size[0], ax or _nearest(x, base[0])),
            _shift(y, base[1], size[1], ay or _nearest(y, base[1])))


def _place_span(start: float, length: float, base: float, size: float, how: str | None) -> tuple[float, float]:
    end = start + length
    if how is None:
        if _nearest(start, base) == "start" and _nearest(end, base) == "end":
            return start, size - (base - end) - start         # на всю ширину: каждый край держится за свой
        how = _nearest(start + length / 2, base)
    if how == "stretch":
        return start * size / base, length * size / base
    return _shift(start, base, size, how), length


def place_rect(rect: Rect, base: Size, size: Size, anchor: str | None = None) -> Rect:
    """Область снимка `base` -> область рабочего экрана `size`."""
    ax, ay = parse_anchor(anchor)
    x, w = _place_span(rect[0], rect[2], base[0], size[0], ax)
    y, h = _place_span(rect[1], rect[3], base[1], size[1], ay)
    return x, y, w, h


# --------------------------------------------------------- where templates are from
@dataclass(frozen=True)
class Place:
    """Откуда вырезан шаблон: размер снимка, прямоугольник на нём и привязка (пусто — ближайший край)."""
    base: tuple[int, int]
    rect: tuple[int, int, int, int]
    anchor: str = ""


def read_places(folder: Path) -> dict[str, Place]:
    try:
        data = json.loads((folder / PLACES_FILE).read_text(encoding="utf-8-sig"))
    except FileNotFoundError:
        return {}
    except (OSError, ValueError) as exc:
        log.warning("%s не прочитался (%s): шаблоны ищу на всём экране", folder / PLACES_FILE, exc)
        return {}
    places: dict[str, Place] = {}
    for name, item in (data.items() if isinstance(data, dict) else ()):
        try:
            base, rect = tuple(int(v) for v in item["base"]), tuple(int(v) for v in item["rect"])
            anchor = str(item.get("anchor") or "")
            parse_anchor(anchor)
            if len(base) != 2 or len(rect) != 4 or min(base) <= 0 or min(rect[2:]) <= 0:
                raise ValueError("base — 2 числа, rect — 4")
            places[str(name)] = Place(base, rect, anchor)            # type: ignore[arg-type]
        except (TypeError, KeyError, ValueError, AttributeError) as exc:
            log.warning("%s: запись «%s» пропущена (%s)", folder / PLACES_FILE, name, exc)
    return places


def remember_place(template: Path, base: tuple[int, int], rect: tuple[int, int, int, int], anchor: str = "") -> Path:
    """Записать рядом с шаблоном, откуда он вырезан. Остальные записи файла не меняются."""
    parse_anchor(anchor)
    path = template.parent / PLACES_FILE
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
        if not isinstance(data, dict):
            data = {}
    except (OSError, ValueError):
        data = {}
    item: dict[str, Any] = {"base": [int(v) for v in base], "rect": [int(v) for v in rect]}
    if anchor:
        item["anchor"] = anchor
    data[template.name] = item
    lines = ",\n".join(f"  {json.dumps(k, ensure_ascii=False)}: {json.dumps(v, ensure_ascii=False)}"
                       for k, v in sorted(data.items()))
    path.write_text("{\n" + lines + "\n}\n", encoding="utf-8", newline="\n")
    return path


# ------------------------------------------------------------------- frames
class ScreenFrame(Frame):
    """Кадр в единицах своего снимка: 1080x2400 при базе 1440x3120 выглядит как 1440x3200.

    `image` считается при первом обращении: поиску шаблонов (`self.screen.find`) увеличенная картинка не нужна.
    Координаты, найденные на этом кадре, нажимает `self.screen.tap`, а не `self.device.tap`.
    """
    template_scale = 1.0

    def __init__(self, raw: Frame, k: float) -> None:
        self.raw, self.k = raw, k
        self.seq, self.ts, self.origin = raw.seq, raw.ts, (0, 0)
        self._gray = None
        self._size = max(1, round(raw.width / k)), max(1, round(raw.height / k))
        self._image: np.ndarray | None = None

    @property
    def image(self) -> np.ndarray:                                    # type: ignore[override]
        if self._image is None:
            if self._size == self.raw.size:
                self._image = self.raw.image
            else:
                import cv2
                self._image = cv2.resize(self.raw.image, self._size,
                                         interpolation=cv2.INTER_AREA if self.k > 1 else cv2.INTER_LINEAR)
        return self._image

    @property
    def width(self) -> int:
        return self._size[0]

    @property
    def height(self) -> int:
        return self._size[1]


# ------------------------------------------------------------------- screen
class Screen:
    RETRY = 2.0            # «auto»: не чаще раза в 2 с подбирать масштаб, пока шаблона нет на экране

    def __init__(self, device: Any, base: tuple[int, int] = (0, 0), scale: str | float = "short", *,
                 sleep: Callable[[float], None] = time.sleep, store: Path | None = None, package: str = "") -> None:
        self.device = device
        self.base = (int(base[0]), int(base[1]))
        self.scale = scale
        self._sleep, self._store, self._package = sleep, store, package
        self._found: dict[str, float] | None = None                   # «auto»: размер экрана -> измеренный масштаб
        self._tried = -1e9
        self._places: dict[Path, tuple[float, dict[str, Place]]] = {}
        self._said_turned = False

    # ------------------------------------------------------------- geometry
    def _key(self, size: tuple[int, int]) -> str:
        return f"{size[0]}x{size[1]} {self._package}".strip()

    def _measured(self) -> dict[str, float]:
        if self._found is None:
            self._found = {}
            try:
                data = json.loads(self._store.read_text(encoding="utf-8")) if self._store else {}
                self._found = {str(k): float(v) for k, v in data.items() if 0.0 <= float(v) <= 1.0}
            except (OSError, ValueError, TypeError, AttributeError):
                pass
        return self._found

    def _match(self, size: tuple[int, int], base: Size) -> float:
        """0 — интерфейс растёт с шириной экрана, 1 — с высотой, между ними — как Match в Unity CanvasScaler."""
        short = 0.0 if base[0] <= base[1] else 1.0
        if self.scale == "auto":
            return self._measured().get(self._key(size), short)
        return {"short": short, "width": 0.0, "height": 1.0}.get(self.scale, self.scale)     # type: ignore[arg-type,return-value]

    def factor(self, size: tuple[int, int], base: Size | None = None, match: float | None = None) -> float:
        """Сколько пикселей экрана `size` в одном пикселе снимка `base`."""
        base = base or self.base
        if min(base) <= 0 or min(size) <= 0:
            return 1.0
        if (size[0] > size[1]) != (base[0] > base[1]) and size[0] != size[1] and base[0] != base[1]:
            if not self._said_turned:
                self._said_turned = True
                log.warning("экран %dx%d повёрнут не так, как снимок %dx%d: места кнопок не совпадут",
                            *size, *(int(v) for v in base))
            return min(size) / min(base)
        m = self._match(size, base) if match is None else match
        return math.exp((1 - m) * math.log(size[0] / base[0]) + m * math.log(size[1] / base[1]))

    @property
    def size(self) -> tuple[float, float]:
        """Рабочий экран: размер экрана игрока в пикселях своего снимка."""
        w, h = self.device.size
        k = self.factor((w, h))
        return w / k, h / k

    def _base(self) -> Size:
        return self.base if min(self.base) > 0 else self.size

    def point(self, x: float, y: float, anchor: str | None = None) -> Point:
        """Точка своего снимка -> точка рабочего экрана. Без `anchor` — от ближайшего края, середина от центра."""
        return Point(*place_point(x, y, self._base(), self.size, anchor))

    def region(self, x: float, y: float, w: float, h: float, anchor: str | None = None) -> Rect:
        """Область своего снимка -> область рабочего экрана (для `self.screen.frame().crop(...)` и `vision`)."""
        return place_rect((x, y, w, h), self._base(), self.size, anchor)

    def to_device(self, target: PointLike | float, y: float | None = None, anchor: str | None = None) -> tuple[float, float]:
        """Доли экрана для `self.device`: `with self.device.finger(0, self.screen.to_device(300, 2700))`."""
        if isinstance(target, Match):
            px, py = target.center
        elif isinstance(target, Point):
            px, py = target
        else:
            px, py = target if y is None else (target, y)             # type: ignore[misc]
            if is_norm(px, py):
                return float(px), float(py)
            px, py = self.point(px, py, anchor)
        w, h = self.size
        if w <= 0 or h <= 0:
            raise ValueError("размер экрана ещё не известен: сначала возьмите кадр")
        return min(max(px / w, 0.0), 1.0), min(max(py / h, 0.0), 1.0)

    # ---------------------------------------------------------------- input
    def tap(self, target: PointLike | float, y: float | None = None, *, anchor: str | None = None) -> None:
        """Числа — пиксели своего снимка (место считается от края), `Match` и `Point` — уже найденное место."""
        self.device.tap(self.to_device(target, y, anchor))

    def hold(self, target: PointLike | float, y: float | None = None, ms: int = 600, *, anchor: str | None = None) -> None:
        self.device.hold(self.to_device(target, y, anchor), ms=ms)

    def swipe(self, start: PointLike, end: PointLike, ms: int = 300, *, anchor: str | None = None) -> None:
        self.device.swipe(self.to_device(start, None, anchor), self.to_device(end, None, anchor), ms=ms)

    # --------------------------------------------------------------- vision
    def frame(self) -> ScreenFrame:
        """Свежий кадр в пикселях своего снимка: для кода, который сам читает точки и области."""
        raw = self.device.frame()
        return ScreenFrame(raw, self.factor(raw.size))

    def place(self, template: Any) -> Place | None:
        """Откуда вырезан шаблон, если это записано в `places.json` рядом с ним."""
        if not isinstance(template, (str, Path)):
            return None
        path = vision.template_path(template)
        try:
            mtime = (path.parent / PLACES_FILE).stat().st_mtime
        except OSError:
            return None
        cached = self._places.get(path.parent)
        if cached is None or cached[0] != mtime:
            cached = self._places[path.parent] = (mtime, read_places(path.parent))
        return cached[1].get(path.name)

    def find(self, template: Any, threshold: float = 0.85, region: Rect | None = None, *, anchor: str | None = None,
             frame: Frame | None = None, margin: float = MARGIN, anywhere: bool = True, gray: bool = False) -> Match | None:
        """Найти шаблон. Место — на рабочем экране, нажимает его `self.screen.tap`.

        `region` — область своего снимка (или доли экрана). Без неё SDK смотрит там, откуда шаблон вырезан, с запасом
        `margin`, а не нашёл — на всём экране (`anywhere=False` — не смотреть).
        """
        raw = frame.raw if isinstance(frame, ScreenFrame) else frame if frame is not None else self.device.frame()
        place = self.place(template)
        base = place.base if place else self._base()
        if self.scale == "auto":
            self._measure(raw, template, base, threshold, gray)
        k = self.factor(raw.size, base)
        areas: list[Rect | None] = [None]
        if region is not None:
            areas = [tuple(raw.rect(region)) if is_norm_region(region) else self._pixels(raw, region, self._base(), anchor, 0.0)]
        elif place is not None:
            areas = [self._pixels(raw, place.rect, base, anchor or place.anchor, margin)] + ([None] if anywhere else [])
        for area in areas:
            hits = vision.find_all(raw, template, threshold, area, scale=k, gray=gray, max_results=1)
            if hits:
                hit, unit = hits[0], self.factor(raw.size)
                return Match(round(hit.x / unit), round(hit.y / unit), max(1, round(hit.w / unit)),
                             max(1, round(hit.h / unit)), hit.score, hit.name)
        return None

    def wait_for(self, template: Any, timeout: float = 10.0, threshold: float = 0.85, region: Rect | None = None, *,
                 interval: float = 0.3, **options: Any) -> Match | None:
        """Брать кадры, пока шаблон не появится (`Match`) или не выйдет время (`None`)."""
        deadline = time.monotonic() + timeout
        while True:
            hit = self.find(template, threshold, region, **options)
            if hit is not None or time.monotonic() >= deadline:
                return hit
            self._sleep(interval)

    def tap_template(self, template: Any, timeout: float = 0.0, threshold: float = 0.85, region: Rect | None = None,
                     **options: Any) -> bool:
        """Найти шаблон (ждать до `timeout` с) и нажать в его центр. True, если нажал."""
        hit = self.wait_for(template, timeout, threshold, region, **options)
        if hit is None:
            return False
        self.tap(hit)
        return True

    def _pixels(self, raw: Frame, rect: Rect, base: Size, anchor: str | None, margin: float) -> Rect:
        """Область снимка `base` -> пиксели кадра с запасом, целыми числами."""
        k = self.factor(raw.size, base)
        x, y, w, h = place_rect(rect, base, (raw.width / k, raw.height / k), anchor)
        extra = margin * min(base)
        x0, y0 = math.floor((x - extra) * k), math.floor((y - extra) * k)
        x1, y1 = math.ceil((x + w + extra) * k), math.ceil((y + h + extra) * k)
        x0, y0 = max(0, x0), max(0, y0)
        return x0, y0, max(0, min(raw.width, x1) - x0), max(0, min(raw.height, y1) - y0)

    # ----------------------------------------------------------------- auto
    def _measure(self, raw: Frame, template: Any, base: Size, threshold: float, gray: bool) -> None:
        """«auto»: один раз на экран подобрать масштаб между ширинным и высотным по первому найденному шаблону."""
        key = self._key(raw.size)
        if key in self._measured() or min(base) <= 0:
            return
        spread = abs(math.log(raw.width / base[0]) - math.log(raw.height / base[1]))
        if spread < 0.01 or time.monotonic() - self._tried < self.RETRY:        # пропорции те же: выбирать не из чего
            return
        steps = max(1, math.ceil(spread / 0.02))
        best, best_match = threshold, None
        for i in range(steps + 1):
            hits = vision.find_all(raw, template, best, scale=self.factor(raw.size, base, i / steps), gray=gray, max_results=1)
            if hits and hits[0].score >= best:
                best, best_match = hits[0].score, i / steps
        self._tried = time.monotonic()              # от конца: на слабом ПК сам перебор может идти дольше паузы
        if best_match is None:
            return
        self._measured()[key] = best_match
        log.info("масштаб игры на экране %dx%d: %.3f (счёт %.2f)", raw.width, raw.height,
                 self.factor(raw.size, base, best_match), best)
        if self._store:
            try:
                self._store.write_text(json.dumps(self._measured(), indent=1) + "\n", encoding="utf-8")
            except OSError as exc:
                log.debug("масштаб не сохранён: %s", exc)


def aspect_problem(size: tuple[int, int], aspect: tuple[float, float] | None) -> str:
    """Почему бот не подходит к этому экрану ("" — подходит). `aspect` — от и до, длинная сторона к короткой."""
    if not aspect or min(size) <= 0:
        return ""
    now = max(size) / min(size)
    if aspect[0] - 0.01 <= now <= aspect[1] + 0.01:
        return ""
    return (f"Экран {size[0]}x{size[1]} (пропорции {now * 9:.1f}:9) этому боту не подходит: "
            f"он рассчитан на экраны от {aspect[0] * 9:.1f}:9 до {aspect[1] * 9:.1f}:9.")
