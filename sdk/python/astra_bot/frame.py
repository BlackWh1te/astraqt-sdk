"""Frames and points.

Coordinates in bot code are PIXELS of the frame (what you see in a screenshot) or FRACTIONS 0..1 written as floats.
`Frame.to_px` / `Frame.to_norm` convert; the device methods accept both.

Доли — это набор, где все числа лежат в 0..1 и хотя бы одно дробное: `(0, 0.5, 1, 0.5)` — нижняя половина кадра,
а `(0, 0, 1, 1)` целыми — область 1x1 пиксель. Дробные числа больше единицы — тоже пиксели (`(10.5, 20.5, 100.0, 50.0)`).
"""
from __future__ import annotations

from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any, Sequence, Union

import numpy as np


@dataclass(frozen=True)
class Point:
    """A point in frame pixels."""
    x: float
    y: float

    def offset(self, dx: float = 0, dy: float = 0) -> "Point":
        return Point(self.x + dx, self.y + dy)

    def __iter__(self):
        yield self.x
        yield self.y


@dataclass(frozen=True)
class Match:
    """A template found on a frame: top-left corner, size and score (0..1), all in frame pixels."""
    x: int
    y: int
    w: int
    h: int
    score: float
    name: str = ""

    @property
    def center(self) -> Point:
        return Point(self.x + self.w / 2.0, self.y + self.h / 2.0)

    @property
    def rect(self) -> tuple[int, int, int, int]:
        return (self.x, self.y, self.w, self.h)


@dataclass(frozen=True)
class Viewport:
    """Прямоугольник игры внутри кадра: `frame.viewport(16 / 9)` на экране подлиннее находит картинку без полос.

    `x`, `y`, `w`, `h` — пиксели кадра. `to_frame` принимает доли картинки игры и отдаёт доли кадра (их понимают
    `device.tap` и остальной ввод), `to_content` переводит обратно (docs/WORKSPACE.md, раздел 8).
    """
    x: float
    y: float
    w: float
    h: float
    frame_width: int
    frame_height: int

    @property
    def rect(self) -> tuple[int, int, int, int]:
        """(x, y, w, h) в пикселях кадра — так же, как `Match.rect`."""
        return int(round(self.x)), int(round(self.y)), int(round(self.w)), int(round(self.h))

    @property
    def size(self) -> tuple[int, int]:
        return int(round(self.w)), int(round(self.h))

    @property
    def aspect(self) -> float:
        return self.w / self.h if self.h else 0.0

    def to_frame(self, x: float, y: float | None = None) -> tuple[float, float]:
        """Доли картинки игры (0..1) -> доли кадра (0..1)."""
        cx, cy = as_xy(x, y)
        fx = (self.x + float(cx) * self.w) / max(self.frame_width, 1)
        fy = (self.y + float(cy) * self.h) / max(self.frame_height, 1)
        return min(max(fx, 0.0), 1.0), min(max(fy, 0.0), 1.0)

    def to_content(self, x: float, y: float | None = None) -> tuple[float, float]:
        """Доли кадра (0..1) -> доли картинки игры; точка на чёрной полосе выходит за 0..1."""
        fx, fy = as_xy(x, y)
        return ((float(fx) * self.frame_width - self.x) / max(self.w, 1e-9),
                (float(fy) * self.frame_height - self.y) / max(self.h, 1e-9))


PointLike = Union[Point, Match, tuple, list]


def _number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def is_norm(x: Any, y: Any) -> bool:
    """Доли кадра — обе координаты в 0..1 и хотя бы одна дробная; всё остальное — пиксели.

    Так `(0, 0.5)` читается как доля, а `(0, 0)` и `(1, 1)` целыми остаются пикселями, как и раньше.
    """
    if not (_number(x) and _number(y)) or not (isinstance(x, float) or isinstance(y, float)):
        return False
    return 0.0 <= x <= 1.0 and 0.0 <= y <= 1.0


def is_norm_region(region: Sequence[Any]) -> bool:
    """Область (x, y, w, h): доли кадра или пиксели? Один общий ответ для Frame.rect, `self.regions()` и `crop`.

    Доли — все четыре числа в 0..1 и хотя бы одно дробное. Смесь настоящей доли (0 < v < 1) с числом больше
    единицы — ошибка: такую область не нарисуешь ни в пикселях, ни в долях.
    """
    values = tuple(region)
    fractions = [v for v in values if isinstance(v, float) and not isinstance(v, bool)]
    if not fractions:
        return False                                  # целые числа — всегда пиксели
    if all(_number(v) and 0.0 <= v <= 1.0 for v in values):
        return True
    if any(0.0 < v < 1.0 for v in fractions):
        raise ValueError(f"область {values}: доли кадра 0..1 и пиксели вместе не задают — "
                         "или все четыре числа в 0..1, или все в пикселях")
    return False                                      # дробные, но больше единицы — это пиксели


def as_xy(target: PointLike | float, y: float | None = None) -> tuple[Any, Any]:
    if isinstance(target, Match):
        c = target.center
        # Центр шаблона — всегда пиксели: (1.0, 1.0) не должно читаться как доля кадра.
        return int(round(c.x)), int(round(c.y))
    if isinstance(target, Point):
        return target.x, target.y
    if isinstance(target, (tuple, list)) and len(target) == 2 and y is None:
        return target[0], target[1]
    if y is None:
        raise TypeError("pass (x, y), a Point or a Match")
    return target, y


class Frame:
    """A BGR screenshot of the device (numpy array H x W x 3, uint8)."""

    def __init__(self, image: np.ndarray, seq: int = 0, ts: float = 0.0,
                 origin: tuple[int, int] = (0, 0)) -> None:
        if image.ndim == 2:
            image = np.stack([image] * 3, axis=-1)
        if image.ndim != 3 or image.shape[2] not in (3, 4):
            raise ValueError(f"expected a BGR image, got shape {image.shape}")
        if image.shape[2] == 4:
            image = image[:, :, :3]
        self.image = np.ascontiguousarray(image, dtype=np.uint8)
        self.seq = seq
        self.ts = ts
        #: левый верхний угол этого кадра в пикселях полного кадра (у `crop` — угол вырезанной области)
        self.origin = (int(origin[0]), int(origin[1]))
        #: размер полного кадра, из которого вырезан этот (у обычного кадра — None): по нему считают масштаб шаблонов
        self.full_size: tuple[int, int] | None = None
        #: готовый масштаб шаблонов, если он известен заранее (кадр `self.screen.frame()`)
        self.template_scale: float | None = None
        self._gray: np.ndarray | None = None

    @property
    def width(self) -> int:
        return int(self.image.shape[1])

    @property
    def height(self) -> int:
        return int(self.image.shape[0])

    @property
    def size(self) -> tuple[int, int]:
        return self.width, self.height

    @property
    def gray(self) -> np.ndarray:
        if self._gray is None:
            import cv2
            self._gray = cv2.cvtColor(self.image, cv2.COLOR_BGR2GRAY)
        return self._gray

    def to_px(self, x: float, y: float) -> Point:
        if is_norm(x, y):
            return Point(x * self.width, y * self.height)
        return Point(float(x), float(y))

    def to_norm(self, x: float, y: float) -> tuple[float, float]:
        if is_norm(x, y):
            return float(x), float(y)
        return min(max(x / self.width, 0.0), 1.0), min(max(y / self.height, 0.0), 1.0)

    def rect(self, region: tuple[float, float, float, float] | None, *,
             fractions: bool | None = None) -> tuple[int, int, int, int]:
        """Region (x, y, w, h) in pixels or fractions -> pixel rect clipped to the frame.

        `fractions` оставляют пустым: SDK решает сам (`is_norm_region`). True/False — когда вызывающий уже знает,
        что у него доли или пиксели (так делает mcp_vision, который сам перевёл доли в пиксели).
        """
        if region is None:
            return 0, 0, self.width, self.height
        x, y, w, h = region
        if is_norm_region(region) if fractions is None else fractions:
            x, w = x * self.width, w * self.width
            y, h = y * self.height, h * self.height
        x0 = int(max(0, min(self.width, round(x))))
        y0 = int(max(0, min(self.height, round(y))))
        x1 = int(max(x0, min(self.width, round(x + w))))
        y1 = int(max(y0, min(self.height, round(y + h))))
        return x0, y0, x1 - x0, y1 - y0

    def viewport(self, aspect: float) -> Viewport:
        """Прямоугольник игры с таким отношением сторон, вписанный по центру кадра (полосы по бокам или сверху)."""
        if not isinstance(aspect, (int, float)) or isinstance(aspect, bool) or aspect <= 0:
            raise ValueError("aspect — отношение ширины к высоте, например 16 / 9")
        w, h = float(self.width), float(self.height)
        if w <= 0 or h <= 0:
            raise ValueError("пустой кадр")
        if w / h > aspect:
            content_w, content_h = h * aspect, h
        else:
            content_w, content_h = w, w / aspect
        return Viewport(x=(w - content_w) / 2.0, y=(h - content_h) / 2.0, w=content_w, h=content_h,
                        frame_width=self.width, frame_height=self.height)

    def crop(self, region: tuple[float, float, float, float]) -> "Frame":
        """Часть кадра. Координаты на нём свои, от угла области; `origin` и `to_full` помнят, где она была."""
        x, y, w, h = self.rect(region)
        piece = Frame(self.image[y:y + h, x:x + w].copy(), self.seq, self.ts,
                      origin=(self.origin[0] + x, self.origin[1] + y))
        piece.full_size, piece.template_scale = self.full_size or self.size, self.template_scale
        return piece

    def to_full(self, target: PointLike | float, y: float | None = None) -> Any:
        """Найденное на вырезанном кадре -> координаты полного кадра: `full.tap(piece.to_full(hit))`.

        `vision.find` на вырезанном кадре (как и раньше) отдаёт координаты самого куска, а не полного кадра.
        """
        ox, oy = self.origin
        if isinstance(target, Match):
            return replace(target, x=target.x + ox, y=target.y + oy)
        tx, ty = as_xy(target, y)
        return Point(float(tx) + ox, float(ty) + oy)

    def pixel(self, x: float, y: float) -> tuple[int, int, int]:
        """(B, G, R) at a point."""
        p = self.to_px(x, y)
        px = int(min(max(round(p.x), 0), self.width - 1))
        py = int(min(max(round(p.y), 0), self.height - 1))
        b, g, r = self.image[py, px]
        return int(b), int(g), int(r)

    def scaled(self, max_side: int) -> "Frame":
        side = max(self.width, self.height)
        if max_side <= 0 or side <= max_side:
            return self
        import cv2
        k = max_side / side
        image = cv2.resize(self.image, (max(1, round(self.width * k)), max(1, round(self.height * k))),
                           interpolation=cv2.INTER_AREA)
        small = Frame(image, self.seq, self.ts)
        if self.full_size is not None:
            small.full_size = max(1, round(self.full_size[0] * k)), max(1, round(self.full_size[1] * k))
        if self.template_scale is not None:
            small.template_scale = self.template_scale * k
        return small

    def save(self, path: str | Path) -> Path:
        import cv2
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        ok, data = cv2.imencode(path.suffix or ".png", self.image)
        if not ok:
            raise ValueError(f"cannot encode {path.suffix}")
        path.write_bytes(data.tobytes())
        return path

    def encode(self, ext: str = ".jpg", quality: int = 80) -> bytes:
        import cv2
        params = [cv2.IMWRITE_JPEG_QUALITY, quality] if ext in (".jpg", ".jpeg") else []
        ok, data = cv2.imencode(ext, self.image, params)
        if not ok:
            raise ValueError(f"cannot encode {ext}")
        return data.tobytes()

    @classmethod
    def load(cls, path: str | Path) -> "Frame":
        import cv2
        data = np.fromfile(str(path), dtype=np.uint8)  # works with non-ASCII Windows paths
        image = cv2.imdecode(data, cv2.IMREAD_COLOR)
        if image is None:
            raise ValueError(f"cannot read image {path}")
        return cls(image)

    @classmethod
    def decode(cls, data: bytes, seq: int = 0, ts: float = 0.0) -> "Frame":
        import cv2
        image = cv2.imdecode(np.frombuffer(data, dtype=np.uint8), cv2.IMREAD_COLOR)
        if image is None:
            raise ValueError("cannot decode image")
        return cls(image, seq, ts)

    def __repr__(self) -> str:
        return f"<Frame #{self.seq} {self.width}x{self.height}>"
