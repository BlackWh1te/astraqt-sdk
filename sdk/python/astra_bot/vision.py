"""Computer vision helpers on top of OpenCV: templates, colours, screen change.

    from astra_bot import vision
    hit = vision.find(frame, "templates/play.png")        # Match or None
    if hit: self.device.tap(hit)

Templates are PNG crops of a screenshot (`astra-bot shot` + `astra-bot crop`). A transparent PNG is matched with its
alpha channel as a mask. If the manifest has `screen.base_width/base_height` (the screenshot size the templates were
cut from), templates are scaled to the device automatically.
"""
from __future__ import annotations

from collections import OrderedDict
from dataclasses import dataclass
from pathlib import Path
import threading
from typing import Iterable, Union

import cv2
import numpy as np

from .frame import Frame, Match, Point

Region = Union[tuple[float, float, float, float], None]
#: сколько памяти отдать шаблонам: тысяча обычных кнопок помещается, а без конца память не растёт
CACHE_BYTES = 64 * 1024 * 1024

_base_size: tuple[int, int] = (0, 0)
_root = Path(".")
_cache: "OrderedDict[tuple[str, float, float], Template]" = OrderedDict()
_cache_lock = threading.Lock()
_mask_ccoeff: bool | None = None       # умеет ли эта сборка OpenCV маску с TM_CCOEFF_NORMED


def configure(*, base_size: tuple[int, int] = (0, 0), root: str | Path | None = None) -> None:
    """Set by the SDK from the manifest: screenshot size templates were cut from, and the bot folder."""
    global _base_size, _root
    _base_size = (int(base_size[0]), int(base_size[1]))
    if root is not None:
        _root = Path(root)


@dataclass
class Template:
    name: str
    image: np.ndarray            # BGR
    mask: np.ndarray | None      # single channel, or None

    @property
    def size(self) -> tuple[int, int]:
        return int(self.image.shape[1]), int(self.image.shape[0])

    def scaled(self, k: float) -> "Template":
        if abs(k - 1.0) < 0.01:
            return self
        w = max(1, round(self.image.shape[1] * k))
        h = max(1, round(self.image.shape[0] * k))
        interp = cv2.INTER_AREA if k < 1 else cv2.INTER_LINEAR
        mask = None if self.mask is None else cv2.resize(self.mask, (w, h), interpolation=cv2.INTER_NEAREST)
        return Template(self.name, cv2.resize(self.image, (w, h), interpolation=interp), mask)


def template_path(path: str | Path) -> Path:
    """Relative paths of templates are taken from the bot folder."""
    p = Path(path)
    return p if p.is_absolute() else _root / p


def load_template(path: str | Path) -> Template:
    """Load (and cache) a template PNG. Relative paths are taken from the bot folder."""
    p = template_path(path)
    try:
        mtime = p.stat().st_mtime
    except OSError as exc:
        raise FileNotFoundError(f"template not found: {p}") from exc
    key = (str(p.resolve()), mtime, 1.0)
    with _cache_lock:
        cached = _cache.get(key)
        if cached is not None:
            _cache.move_to_end(key)
    if cached is not None:
        return cached
    raw = cv2.imdecode(np.fromfile(str(p), dtype=np.uint8), cv2.IMREAD_UNCHANGED)
    if raw is None:
        raise ValueError(f"cannot read template {p}")
    mask = None
    if raw.ndim == 2:
        image = cv2.cvtColor(raw, cv2.COLOR_GRAY2BGR)
    elif raw.shape[2] == 4:
        alpha = raw[:, :, 3]
        image = raw[:, :, :3].copy()
        if int(alpha.min()) < 250:
            mask = np.where(alpha > 127, 255, 0).astype(np.uint8)
    else:
        image = raw
    template = Template(p.stem, np.ascontiguousarray(image), mask)
    with _cache_lock:
        _cache[key] = template
        _cache.move_to_end(key)
        while len(_cache) > 1 and sum(t.image.nbytes for t in _cache.values()) > CACHE_BYTES:
            _cache.popitem(last=False)      # самый давний шаблон уходит первым
    return template


def _as_template(template: str | Path | Template | Frame | np.ndarray) -> Template:
    if isinstance(template, Template):
        return template
    if isinstance(template, Frame):
        return Template("frame", template.image, None)
    if isinstance(template, np.ndarray):
        return Template("array", template if template.ndim == 3 else cv2.cvtColor(template, cv2.COLOR_GRAY2BGR), None)
    return load_template(template)


def auto_scale(frame: Frame) -> float:
    """Template scale for this frame from `screen.base_width/base_height` (1.0 when unknown).

    Масштаб идёт по КОРОТКОЙ стороне: размер интерфейса игра выбирает по высоте экрана, а не по его длине.
    Снимок 2400x1080 -> кадр 1920x1080 даёт 1.0, а 2560x1440 — 1.333. Портретные размеры считаются так же.
    """
    if frame.template_scale is not None:                # кадр self.screen.frame() уже в пикселях снимка
        return float(frame.template_scale)
    bw, bh = _base_size
    if bw <= 0 or bh <= 0:
        return 1.0
    return min(_whole(frame)) / min(bw, bh)


def _whole(frame: Frame) -> tuple[int, int]:
    """Размер экрана, с которого этот кадр: у вырезанного куска — не его собственный."""
    return frame.full_size or frame.size


def _long_scale(frame: Frame) -> float:
    """Старый масштаб по длинной стороне: запасной проход для кадра с другим отношением сторон."""
    bw, bh = _base_size
    if bw <= 0 or bh <= 0:
        return 1.0
    return max(_whole(frame)) / max(bw, bh)


def _other_aspect(frame: Frame) -> bool:
    """Отношение сторон кадра отличается от того, на котором вырезали шаблоны?"""
    bw, bh = _base_size
    size = _whole(frame)
    if bw <= 0 or bh <= 0 or min(size) <= 0:
        return False
    base = max(bw, bh) / min(bw, bh)
    now = max(size) / min(size)
    return abs(base - now) > 0.01


def _mask_with_ccoeff() -> bool:
    """Маска вместе с TM_CCOEFF_NORMED есть не во всех сборках OpenCV 4.x: проверяем один раз."""
    global _mask_ccoeff
    if _mask_ccoeff is None:
        area = np.zeros((4, 4, 3), dtype=np.uint8)
        templ = np.zeros((2, 2, 3), dtype=np.uint8)
        mask = np.full((2, 2), 255, dtype=np.uint8)
        try:
            cv2.matchTemplate(area, templ, cv2.TM_CCOEFF_NORMED, mask=mask)
            _mask_ccoeff = True
        except cv2.error:
            _mask_ccoeff = False
    return _mask_ccoeff


def _score_map(area: np.ndarray, t: Template, gray: bool) -> np.ndarray:
    image, templ = area, t.image
    if gray:
        image = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        templ = cv2.cvtColor(templ, cv2.COLOR_BGR2GRAY)
    if t.mask is not None:
        # Тот же метод, что и без маски: иначе счёт прозрачного шаблона (0.97 на пустом фоне) не сравнить
        # со счётом обычного.
        if not _mask_with_ccoeff():
            raise RuntimeError("эта сборка OpenCV не умеет маску прозрачности вместе с TM_CCOEFF_NORMED: "
                               "обновите opencv-python (pip install -U opencv-python)")
        result = cv2.matchTemplate(image, templ, cv2.TM_CCOEFF_NORMED, mask=t.mask)
    else:
        result = cv2.matchTemplate(image, templ, cv2.TM_CCOEFF_NORMED)
    # nan и бесконечность бывают на ровном фоне (делить не на что); с маской счёт изредка чуть выходит за 1.
    return np.clip(np.nan_to_num(result, nan=0.0, posinf=0.0, neginf=0.0), -1.0, 1.0)


def find_all(frame: Frame, template: str | Path | Template | Frame | np.ndarray, threshold: float = 0.85,
             region: Region = None, *, scale: float | None = None, gray: bool = False,
             max_results: int = 20) -> list[Match]:
    """Every place the template appears (best first), overlapping hits removed.

    Масштаб по умолчанию — `auto_scale` (короткая сторона). Если так ничего не нашлось, а отношение сторон кадра
    другое, SDK делает ещё один, последний проход со старым масштабом по длинной стороне.
    """
    t = _as_template(template)
    found = _find_scaled(frame, t, auto_scale(frame) if scale is None else scale, threshold, region, gray,
                         max_results)
    if found or scale is not None or frame.template_scale is not None:
        return found
    other = _long_scale(frame)
    if _other_aspect(frame) and abs(other - auto_scale(frame)) > 0.01:
        return _find_scaled(frame, t, other, threshold, region, gray, max_results)
    return found


def _find_scaled(frame: Frame, template: Template, scale: float, threshold: float, region: Region, gray: bool,
                 max_results: int) -> list[Match]:
    t = template.scaled(scale)
    x0, y0, w, h = frame.rect(region)
    tw, th = t.size
    if tw > w or th > h or tw == 0 or th == 0:
        return []
    scores = _score_map(frame.image[y0:y0 + h, x0:x0 + w], t, gray).copy()
    found: list[Match] = []
    while len(found) < max_results:
        _, best, _, loc = cv2.minMaxLoc(scores)
        if best < threshold:
            break
        x, y = loc
        found.append(Match(x0 + x, y0 + y, tw, th, float(best), t.name))
        sx0, sy0 = max(0, x - tw // 2), max(0, y - th // 2)
        scores[sy0:y + th // 2 + 1, sx0:x + tw // 2 + 1] = -1.0
    return found


def find(frame: Frame, template: str | Path | Template | Frame | np.ndarray, threshold: float = 0.85,
         region: Region = None, *, scale: float | None = None, gray: bool = False) -> Match | None:
    """Best place the template appears, or None if nothing scores at least `threshold`."""
    hits = find_all(frame, template, threshold, region, scale=scale, gray=gray, max_results=1)
    return hits[0] if hits else None


def find_any(frame: Frame, templates: Iterable[str | Path | Template], threshold: float = 0.85,
             region: Region = None, *, scale: float | None = None) -> Match | None:
    """Best hit among several templates (for example, the same button in different states)."""
    best: Match | None = None
    for t in templates:
        hit = find(frame, t, threshold, region, scale=scale)
        if hit is not None and (best is None or hit.score > best.score):
            best = hit
    return best


def color_mask(frame: Frame, bgr: tuple[int, int, int], tolerance: int = 20, region: Region = None) -> np.ndarray:
    x0, y0, w, h = frame.rect(region)
    area = frame.image[y0:y0 + h, x0:x0 + w].astype(np.int16)
    target = np.array(bgr, dtype=np.int16)
    return (np.abs(area - target).max(axis=2) <= tolerance)


def find_color(frame: Frame, bgr: tuple[int, int, int], tolerance: int = 20, region: Region = None,
               min_pixels: int = 1) -> Point | None:
    """Centre of the pixels whose B, G and R are each within `tolerance` of `bgr` (None if fewer than min_pixels)."""
    x0, y0, _, _ = frame.rect(region)
    mask = color_mask(frame, bgr, tolerance, region)
    ys, xs = np.nonzero(mask)
    if len(xs) < max(1, min_pixels):
        return None
    return Point(x0 + float(xs.mean()), y0 + float(ys.mean()))


def count_color(frame: Frame, bgr: tuple[int, int, int], tolerance: int = 20, region: Region = None) -> int:
    return int(color_mask(frame, bgr, tolerance, region).sum())


def color_near(frame: Frame, point: Point | tuple[float, float], bgr: tuple[int, int, int],
               tolerance: int = 20) -> bool:
    """True if the pixel at `point` is within `tolerance` of `bgr`."""
    x, y = point
    b, g, r = frame.pixel(x, y)
    return max(abs(b - bgr[0]), abs(g - bgr[1]), abs(r - bgr[2])) <= tolerance


def bar_fill(frame: Frame, region: tuple[float, float, float, float], bgr: tuple[int, int, int],
             tolerance: int = 40) -> float:
    """Fill of a horizontal bar (HP, MP, progress) 0..1: share of columns that contain the bar colour."""
    mask = color_mask(frame, bgr, tolerance, region)
    if mask.size == 0:
        return 0.0
    columns = mask.any(axis=0)
    return float(columns.mean())


def diff(a: Frame, b: Frame, region: Region = None) -> float:
    """Mean absolute difference of two frames (0 = identical, 255 = opposite). Sizes must match."""
    if a.size != b.size:
        return 255.0
    x0, y0, w, h = a.rect(region)
    pa = a.image[y0:y0 + h, x0:x0 + w]
    pb = b.image[y0:y0 + h, x0:x0 + w]
    if pa.size == 0:
        return 0.0
    return float(cv2.absdiff(pa, pb).mean())


def changed(a: Frame, b: Frame, region: Region = None, threshold: float = 2.0) -> bool:
    """True if the screen (or region) visibly changed between two frames."""
    return diff(a, b, region) > threshold
