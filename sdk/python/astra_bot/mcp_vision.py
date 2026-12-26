"""Vision tools of `astra-bot mcp`: `cv_crop`, `cv_find`, `cv_color` (P0-5 of docs/MCP_REVIEW.md).

Thin wrappers around `astra_bot.vision`, so the agent gets numbers and pictures instead of guesses:

* `cv_crop` cuts a template out of the last screenshot at FULL size, warns when it looks like several places on the
  screen and writes `screen.base_width/base_height` into the manifest (that is what keeps templates working when the
  frames of Astra Qt and of ADB have different sizes);
* `cv_find` answers with every match in fractions and pixels, the best score even below the threshold, and a JPEG
  with the matches boxed;
* `cv_color` tells the colour under a point.

Coordinates here (and in every other MCP tool) are fractions 0..1 of the screen; JSON ints `0` and `1` are fractions
too. Pixels of the full-size frame are used only with `"units": "px"` (B6). This module also holds the small helpers
the phone tools use for the same job.
"""
from __future__ import annotations

import base64
import json
from typing import Any

from .frame import Frame
from .manifest import MANIFEST_NAME, read as read_manifest
from .mcp_errors import ToolError

MAX_IMAGE_SIDE = 1024
CROP_PREVIEW_SIDE = 400
UNIQUE_THRESHOLD = 0.9


# --------------------------------------------------------------- coordinates
def units_of(a: dict[str, Any]) -> str:
    """"fraction" (default) or "px" — the only way to pass pixels."""
    raw = str(a.get("units") or "fraction").strip().lower()
    if raw in ("px", "pixel", "pixels"):
        return "px"
    if raw in ("fraction", "fractions", "norm", "normalized", ""):
        return "fraction"
    raise ToolError("bad_params", f"units: «fraction» (доли 0..1) или «px» (пиксели), получено «{a.get('units')}».")


def _number(value: Any, name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ToolError("bad_params", f"{name}: нужно число, получено {value!r}.")
    return float(value)


def fraction(value: Any, name: str) -> float:
    """A fraction 0..1 (ints 0 and 1 count as fractions, that is the whole point of B6)."""
    number = _number(value, name)
    if not 0.0 <= number <= 1.0:
        raise ToolError("bad_params", f"{name} = {value}: координаты — доли 0..1 "
                                      f"(для пикселей добавьте \"units\": \"px\").")
    return number


def xy_fraction(a: dict[str, Any], kx: str = "x", ky: str = "y", *,
                size: tuple[int, int] | None = None) -> tuple[float, float]:
    """x/y from tool arguments as fractions of the screen."""
    for key in (kx, ky):
        if key not in a:
            raise ToolError("bad_params", f"Нужны {kx} и {ky} — доли 0..1 от ширины и высоты экрана.")
    if units_of(a) == "px":
        width, height = _need_size(size)
        return (min(max(_number(a[kx], kx) / width, 0.0), 1.0), min(max(_number(a[ky], ky) / height, 0.0), 1.0))
    return fraction(a[kx], kx), fraction(a[ky], ky)


def xy_px(a: dict[str, Any], size: tuple[int, int], kx: str = "x", ky: str = "y") -> tuple[int, int]:
    """x/y from tool arguments as pixels of a frame of this size."""
    width, height = _need_size(size)
    fx, fy = xy_fraction(a, kx, ky, size=size)
    return min(int(fx * width), width - 1), min(int(fy * height), height - 1)


def _need_size(size: tuple[int, int] | None) -> tuple[int, int]:
    if not size or size[0] <= 0 or size[1] <= 0:
        raise ToolError("no_screenshot", "Размер экрана пока неизвестен.",
                        hint="Сделайте снимок экрана: phone_screenshot.")
    return int(size[0]), int(size[1])


def region_px(value: Any, frame: Frame) -> tuple[int, int, int, int] | None:
    """Region [x, y, w, h] in fractions (or {"x","y","w","h"[, "units"]}) -> pixel rect of this frame."""
    if value is None:
        return None
    if isinstance(value, dict):
        a = dict(value)
        for key in ("x", "y", "w", "h"):
            if key not in a:
                raise ToolError("bad_params", "region: [x, y, w, h] в долях 0..1.")
        values = [a["x"], a["y"], a["w"], a["h"]]
        units = units_of(a)
    elif isinstance(value, (list, tuple)) and len(value) == 4:
        values = list(value)
        units = "fraction"
    else:
        raise ToolError("bad_params", "region: [x, y, w, h] в долях 0..1 (ширина и высота — тоже доли).")
    names = ("region.x", "region.y", "region.w", "region.h")
    if units == "px":
        numbers = [_number(v, n) for v, n in zip(values, names)]
    else:
        numbers = [fraction(v, n) for v, n in zip(values, names)]
        numbers = [numbers[0] * frame.width, numbers[1] * frame.height,
                   numbers[2] * frame.width, numbers[3] * frame.height]
    # Доли здесь уже переведены в пиксели кадра, поэтому гадать Frame.rect не нужно (frame.is_norm_region).
    rect = frame.rect((numbers[0], numbers[1], numbers[2], numbers[3]), fractions=False)
    if rect[2] <= 0 or rect[3] <= 0:
        raise ToolError("bad_params", f"Пустая область {list(values)}: ширина и высота должны быть больше нуля.")
    return rect


def rect_fractions(rect: tuple[int, int, int, int], frame: Frame) -> list[float]:
    x, y, w, h = rect
    return [round(x / frame.width, 4), round(y / frame.height, 4),
            round(w / frame.width, 4), round(h / frame.height, 4)]


# -------------------------------------------------------------------- images
def image_content(frame: Frame, max_side: int = MAX_IMAGE_SIDE, ext: str = ".jpg", quality: int = 80
                  ) -> dict[str, Any]:
    """An MCP image item: JPEG by default and no wider than `max_side` (snapshots cost the child tokens)."""
    small = frame.scaled(max_side) if max_side else frame
    mime = "image/png" if ext == ".png" else "image/jpeg"
    return {"type": "image", "mimeType": mime, "data": base64.b64encode(small.encode(ext, quality)).decode()}


def _text(text: str) -> dict[str, Any]:
    return {"type": "text", "text": text}


# ---------------------------------------------------------------------- tools
def cv_crop(server: Any, a: dict[str, Any]) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Cut a template out of the last screenshot and save it as `templates/<name>.png` in the bot folder."""
    from . import vision
    frame = server.cv_frame(fresh=False)
    project = server.project(a.get("id"))
    rect = region_px({"x": a.get("x"), "y": a.get("y"), "w": a.get("w"), "h": a.get("h"),
                      "units": a.get("units")}, frame)
    assert rect is not None
    piece = frame.crop(rect)
    if piece.width < 4 or piece.height < 4:
        raise ToolError("bad_params", f"Кусок {piece.width}x{piece.height} пикселей слишком мал: возьмите побольше.")

    rel = str(a.get("output") or "").strip().replace("\\", "/")
    if not rel:
        name = str(a.get("name") or "").strip()
        if not name:
            raise ToolError("bad_params", "Нужно имя шаблона: name (например, \"collect\").")
        safe = "".join(ch for ch in name.replace(" ", "-") if ch.isalnum() or ch in "-_")
        if not safe:
            raise ToolError("bad_params", f"Имя «{name}» не годится: латиница, цифры, - и _.")
        rel = f"templates/{safe}.png"
    if not rel.lower().endswith(".png"):
        rel += ".png"
    path = project.resolve(rel, kinds=("image",))
    piece.save(path)
    from .screen import remember_place
    remember_place(path, frame.size, rect)

    warnings: list[str] = []
    others = [h for h in vision.find_all(frame, piece, UNIQUE_THRESHOLD, scale=1.0, max_results=5)][1:]
    if others:
        warnings.append(f"Похоже ещё на {len(others)} мест(а) на этом экране: возьмите область побольше "
                        f"или ищите в region.")
    warnings += _write_base_size(project, frame)

    structured = {"path": project.rel(path), "folder": str(project.folder), "size": [piece.width, piece.height],
                  "rect_px": list(rect), "rect": rect_fractions(rect, frame),
                  "frame": [frame.width, frame.height], "looks_like_elsewhere": len(others),
                  "warnings": warnings, "next": "cv_find"}
    text = (f"Шаблон сохранён: {structured['path']} ({piece.width}x{piece.height} пикселей) из кадра "
            f"{frame.width}x{frame.height}. Область в долях: {structured['rect']}.")
    if warnings:
        text += "\n" + "\n".join("Внимание: " + w for w in warnings)
    text += "\nДальше проверьте шаблон: cv_find."
    return [image_content(piece, CROP_PREVIEW_SIDE, ".png"), _text(text)], structured


def _write_base_size(project: Any, frame: Frame) -> list[str]:
    """Put the screenshot size into `screen.base_width/base_height` (or warn when it is a different size)."""
    path = project.folder / MANIFEST_NAME
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as exc:
        return [f"{MANIFEST_NAME} не прочитался ({exc}): базовый размер кадра не записан."]
    if not isinstance(data, dict):
        return [f"{MANIFEST_NAME} не объект JSON: базовый размер кадра не записан."]
    screen = data.get("screen") if isinstance(data.get("screen"), dict) else {}
    base_w, base_h = screen.get("base_width") or 0, screen.get("base_height") or 0
    if base_w == frame.width and base_h == frame.height:
        return []
    if base_w and base_h:
        return [f"В манифесте базовый размер {base_w}x{base_h}, а кадр {frame.width}x{frame.height}. "
                f"Шаблоны из разных кадров смешивать нельзя: вырежьте заново или поправьте screen.base_*."]
    screen = dict(screen, base_width=frame.width, base_height=frame.height)
    screen.setdefault("orientation", "any")
    data["screen"] = screen
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    return [f"В {MANIFEST_NAME} записан базовый размер кадра {frame.width}x{frame.height}."]


def cv_find(server: Any, a: dict[str, Any]) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Look for a template on a fresh (or the last) screenshot: matches, the best score and a picture with boxes."""
    from . import vision
    project = server.project(a.get("id"))
    template = str(a.get("template") or "").strip()
    if not template:
        raise ToolError("bad_params", "Нужен путь к шаблону: template (например, templates/collect.png).")
    path = project.resolve(template if template.lower().endswith(".png") else template + ".png", kinds=("image",))
    if not path.is_file():
        raise ToolError("bad_params", f"Нет шаблона {project.rel(path)}: сначала вырежьте его cv_crop.",
                        next_tool="cv_crop")
    threshold = float(a.get("threshold") if a.get("threshold") is not None else 0.85)
    if not 0.0 < threshold <= 1.0:
        raise ToolError("bad_params", "threshold — число от 0 до 1 (обычно 0.85).")
    frame = server.cv_frame(fresh=a.get("fresh", True))
    manifest, _, _ = read_manifest(project.folder)
    vision.configure(base_size=(manifest.base_width, manifest.base_height) if manifest else (0, 0),
                     root=project.folder)
    rect = region_px(a.get("region"), frame)

    hits = vision.find_all(frame, path, threshold, rect, max_results=10)
    best = hits[0].score if hits else 0.0
    if not hits:
        probe = vision.find_all(frame, path, 0.0, rect, max_results=1)
        best = probe[0].score if probe else 0.0
    matches = [{"center": [round(h.center.x / frame.width, 4), round(h.center.y / frame.height, 4)],
                "center_px": [int(h.center.x), int(h.center.y)], "rect": rect_fractions(h.rect, frame),
                "rect_px": list(h.rect), "score": round(h.score, 3)} for h in hits]
    structured = {"template": project.rel(path), "found": len(hits), "threshold": threshold,
                  "best_score": round(float(best), 3), "frame": [frame.width, frame.height],
                  "region": rect_fractions(rect, frame) if rect else None, "matches": matches}
    if hits:
        first = matches[0]
        structured["next"] = "phone_tap"
        text = (f"Нашёл {len(hits)} шт. Лучшее совпадение {first['score']} в точке {first['center']} "
                f"(пиксели {first['center_px']}) кадра {frame.width}x{frame.height}. "
                f"Нажать: phone_tap x={first['center'][0]} y={first['center'][1]}.")
    else:
        structured["next"] = "cv_crop"
        structured["hint"] = (f"Лучший счёт на этом экране {structured['best_score']} при пороге {threshold}: "
                              f"если картинка та же, снизьте threshold; если нет — вырежьте шаблон заново cv_crop.")
        text = (f"Не нашёл. Лучший счёт {structured['best_score']} при пороге {threshold} "
                f"(кадр {frame.width}x{frame.height}).\n{structured['hint']}")
    return [image_content(_draw(frame, hits)), _text(text)], structured


def _draw(frame: Frame, hits: Any) -> Frame:
    """Copy of the frame with every match boxed and its score written next to it."""
    if not hits:
        return frame
    import cv2
    image = frame.image.copy()
    thickness = max(2, round(max(frame.width, frame.height) / 400))
    for hit in hits:
        cv2.rectangle(image, (hit.x, hit.y), (hit.x + hit.w, hit.y + hit.h), (0, 0, 255), thickness)
        cv2.putText(image, f"{hit.score:.2f}", (hit.x, max(14, hit.y - 4)), cv2.FONT_HERSHEY_SIMPLEX,
                    max(0.4, frame.width / 1600), (0, 0, 255), thickness)
    return Frame(image, frame.seq, frame.ts)


def cv_color(server: Any, a: dict[str, Any]) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """The colour of one point: B, G, R (as OpenCV sees it) and the hex code."""
    frame = server.cv_frame(fresh=a.get("fresh", False))
    x, y = xy_px(a, (frame.width, frame.height))
    b, g, r = frame.pixel(x, y)
    structured = {"bgr": [b, g, r], "rgb": [r, g, b], "hex": f"#{r:02x}{g:02x}{b:02x}",
                  "point": [round(x / frame.width, 4), round(y / frame.height, 4)], "point_px": [x, y],
                  "frame": [frame.width, frame.height], "tolerance": 20,
                  "next": "cv_find"}
    text = (f"Цвет в точке {structured['point']} (пиксели {x},{y}): B={b} G={g} R={r}, {structured['hex']}. "
            f"В коде бота: vision.color_near(frame, ({x}, {y}), ({b}, {g}, {r}), tolerance=20).")
    return [_text(text)], structured
