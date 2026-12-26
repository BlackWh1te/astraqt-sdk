"""astra_bot.vision: template matching (incl. alpha masks and auto scale), colours, bars and frame diff."""
from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np
import pytest

from astra_bot import vision
from astra_bot.frame import Frame
from conftest import gradient_image, paste_pattern


@pytest.fixture(autouse=True)
def clean_vision_config():
    """Every test starts (and leaves) vision with no base size, so auto_scale is 1.0."""
    vision.configure(base_size=(0, 0), root=Path("."))
    yield
    vision.configure(base_size=(0, 0), root=Path("."))


def save_png(path: Path, image: np.ndarray) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    ok, data = cv2.imencode(".png", image)
    assert ok
    path.write_bytes(data.tobytes())
    return path


# ------------------------------------------------------------- templates
def test_find_exact_hit() -> None:
    image = gradient_image()
    x, y, w, h = paste_pattern(image, 200, 100)
    hit = vision.find(Frame(image), image[y:y + h, x:x + w].copy())
    assert hit is not None
    assert (hit.x, hit.y, hit.w, hit.h) == (x, y, w, h)
    assert hit.score == pytest.approx(1.0, abs=0.01)
    assert hit.center.x == pytest.approx(x + w / 2)
    assert hit.center.y == pytest.approx(y + h / 2)


def test_find_all_three_copies() -> None:
    image = gradient_image(320, 180)
    rects = [paste_pattern(image, 10, 10, 24, 18, seed=3),
             paste_pattern(image, 150, 10, 24, 18, seed=3),
             paste_pattern(image, 150, 120, 24, 18, seed=3)]
    hits = vision.find_all(Frame(image), image[10:28, 10:34].copy(), 0.9)
    assert len(hits) == 3
    assert sorted((h.x, h.y) for h in hits) == sorted((r[0], r[1]) for r in rects)


def test_find_miss_returns_none() -> None:
    image = gradient_image()
    paste_pattern(image, 200, 100, seed=7)
    elsewhere = gradient_image()
    other = paste_pattern(elsewhere, 0, 0, 32, 24, seed=99)
    template = elsewhere[0:other[3], 0:other[2]].copy()
    assert vision.find(Frame(image), template, 0.9) is None


def test_region_restricts_the_search() -> None:
    image = gradient_image(320, 180)
    paste_pattern(image, 20, 20, 24, 18, seed=5)
    paste_pattern(image, 220, 120, 24, 18, seed=5)
    frame = Frame(image)
    template = image[20:38, 20:44].copy()
    assert len(vision.find_all(frame, template, 0.9)) == 2
    hits = vision.find_all(frame, template, 0.9, region=(200, 100, 120, 80))
    assert len(hits) == 1
    assert (hits[0].x, hits[0].y) == (220, 120)


def test_template_with_alpha_matches_on_another_background(tmp_path: Path) -> None:
    w, h = 32, 24
    rng = np.random.default_rng(11)
    patch = rng.integers(0, 256, size=(h, w, 3), dtype=np.uint8)
    alpha = np.full((h, w), 255, dtype=np.uint8)
    alpha[:6, :8] = alpha[:6, -8:] = alpha[-6:, :8] = alpha[-6:, -8:] = 0   # transparent corners
    template = save_png(tmp_path / "t.png", np.dstack([patch, alpha]))

    scene = gradient_image(320, 180)                 # background differs from the template's own corners
    x, y = 120, 60
    area = scene[y:y + h, x:x + w]
    area[alpha > 127] = patch[alpha > 127]

    hit = vision.find(Frame(scene), template, 0.95)
    assert hit is not None
    assert (hit.x, hit.y) == (x, y)


def rounded_button(w: int = 60, h: int = 28, seed: int = 23) -> tuple[np.ndarray, np.ndarray]:
    """A button with rounded corners: a busy picture inside, transparent corners (BGR patch + alpha)."""
    patch = np.random.default_rng(seed).integers(0, 256, size=(h, w, 3), dtype=np.uint8)
    alpha = np.zeros((h, w), dtype=np.uint8)
    r = 8
    cv2.rectangle(alpha, (r, 0), (w - 1 - r, h - 1), 255, -1)
    cv2.rectangle(alpha, (0, r), (w - 1, h - 1 - r), 255, -1)
    for cx, cy in ((r, r), (w - 1 - r, r), (r, h - 1 - r), (w - 1 - r, h - 1 - r)):
        cv2.circle(alpha, (cx, cy), r, 255, -1)
    return patch, alpha


@pytest.mark.parametrize("name", ["plain", "gradient"])
def test_a_button_with_alpha_scores_high_only_where_it_is(tmp_path: Path, name: str) -> None:
    """Прозрачный шаблон считается тем же методом, что и обычный: на фоне без кнопки счёт больше не 0.97."""
    patch, alpha = rounded_button()
    h, w = alpha.shape
    template = save_png(tmp_path / f"button-{name}.png", np.dstack([patch, alpha]))
    empty = np.full((180, 320, 3), 40, dtype=np.uint8) if name == "plain" else gradient_image(320, 180)

    assert vision.find(Frame(empty), template, 0.85) is None, "кнопки на экране нет, а шаблон «нашёлся»"
    best = vision.find_all(Frame(empty), template, -1.0, max_results=1)
    assert best and best[0].score < 0.6, f"счёт пустого фона {best[0].score:.3f} — слишком близко к порогу"

    scene = empty.copy()
    x, y = 150, 70
    area = scene[y:y + h, x:x + w]
    area[alpha > 127] = patch[alpha > 127]
    hit = vision.find(Frame(scene), template, 0.9)
    assert hit is not None and (hit.x, hit.y) == (x, y)
    assert hit.score == pytest.approx(1.0, abs=0.02)


def test_an_opencv_without_masked_ccoeff_says_so(tmp_path: Path, monkeypatch) -> None:
    """Сборка OpenCV без маски для TM_CCOEFF_NORMED: понятная просьба обновить, а не ошибка cv2."""
    patch, alpha = rounded_button()
    template = save_png(tmp_path / "button-old-cv.png", np.dstack([patch, alpha]))
    monkeypatch.setattr(vision, "_mask_ccoeff", False)
    with pytest.raises(RuntimeError, match="opencv"):
        vision.find(Frame(gradient_image(320, 180)), template)


def test_auto_scale_follows_the_short_side() -> None:
    """Интерфейс игры растёт с высотой экрана: 2400x1080 -> 1920x1080 это 1.0, а не 0.8."""
    vision.configure(base_size=(2400, 1080))
    assert vision.auto_scale(Frame(gradient_image(1920, 1080))) == pytest.approx(1.0)
    assert vision.auto_scale(Frame(gradient_image(2560, 1440))) == pytest.approx(4 / 3, abs=0.001)
    vision.configure(base_size=(1080, 2400))              # портретные базовые размеры: короткая сторона та же
    assert vision.auto_scale(Frame(gradient_image(1920, 1080))) == pytest.approx(1.0)


def test_a_frame_of_another_shape_falls_back_to_the_long_side(tmp_path: Path) -> None:
    """Кадр другой формы: после пустого прохода по короткой стороне SDK пробует старый масштаб по длинной."""
    big = gradient_image(1600, 900)
    x, y, w, h = paste_pattern(big, 400, 300, 64, 48, seed=17)
    template = save_png(tmp_path / "half.png", big[y:y + h, x:x + w].copy())
    letterboxed = np.zeros((600, 800, 3), dtype=np.uint8)   # 4:3 с полосами: картинка ужата ровно вдвое
    letterboxed[75:525] = cv2.resize(big, (800, 450), interpolation=cv2.INTER_AREA)
    frame = Frame(letterboxed)

    vision.configure(base_size=(1600, 900))
    assert vision.auto_scale(frame) == pytest.approx(600 / 900)
    hit = vision.find(frame, template, 0.8)
    assert hit is not None, "запасной проход по длинной стороне не сработал"
    assert (hit.w, hit.h) == (w // 2, h // 2)
    assert hit.x == pytest.approx(x // 2, abs=2)
    assert hit.y == pytest.approx(y // 2 + 75, abs=2)


def test_the_template_cache_does_not_grow_for_ever(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    vision._cache.clear()
    for i in range(200):                                    # бот с двумя сотнями кнопок читает каждую с диска один раз
        vision.load_template(save_png(tmp_path / f"t{i}.png", gradient_image(8, 8)[:, :] // 2 + i % 100))
    assert len(vision._cache) == 200
    monkeypatch.setattr(vision, "CACHE_BYTES", 50 * 8 * 8 * 3)
    vision.load_template(save_png(tmp_path / "last.png", gradient_image(8, 8)))
    names = [t.name for t in vision._cache.values()]
    assert len(names) == 50 and names[-1] == "last" and "t0" not in names, "самый давний уходит первым"


def test_a_piece_of_a_frame_keeps_the_scale_of_the_screen(tmp_path: Path) -> None:
    big = gradient_image(1600, 900)
    x, y, w, h = paste_pattern(big, 400, 300, 64, 48, seed=23)
    template = save_png(tmp_path / "piece.png", big[y:y + h, x:x + w].copy())
    vision.configure(base_size=(1600, 900))
    for size in ((1600, 900), (800, 450)):
        frame = Frame(cv2.resize(big, size, interpolation=cv2.INTER_AREA))
        k = size[0] / 1600
        piece = frame.crop((round(340 * k), round(250 * k), round(200 * k), round(160 * k)))
        for part in (piece, piece.crop((0, 0, round(190 * k), round(150 * k)))):          # и кусок куска
            hit = vision.find(part, template, 0.8)
            assert hit is not None, (size, part.size)
            assert part.to_full(hit).center.x == pytest.approx((x + w / 2) * k, abs=2)


def test_auto_scale_from_base_size(tmp_path: Path) -> None:
    big = gradient_image(1600, 900)
    x, y, w, h = paste_pattern(big, 400, 300, 64, 48, seed=13)
    template = save_png(tmp_path / "big.png", big[y:y + h, x:x + w].copy())
    small = cv2.resize(big, (800, 450), interpolation=cv2.INTER_AREA)
    frame = Frame(small)

    assert vision.find(frame, template, 0.8) is None     # unscaled template does not fit the small frame content
    vision.configure(base_size=(1600, 900))
    assert vision.auto_scale(frame) == pytest.approx(0.5)
    hit = vision.find(frame, template, 0.8)
    assert hit is not None
    assert hit.x == pytest.approx(x // 2, abs=2)
    assert hit.y == pytest.approx(y // 2, abs=2)
    assert (hit.w, hit.h) == (w // 2, h // 2)


def test_find_any_picks_the_best() -> None:
    image = gradient_image()
    x, y, w, h = paste_pattern(image, 100, 50, 24, 18, seed=21)
    present = image[y:y + h, x:x + w].copy()
    absent = np.random.default_rng(77).integers(0, 256, size=(18, 24, 3), dtype=np.uint8)
    hit = vision.find_any(Frame(image), [absent, present], 0.9)
    assert hit is not None and (hit.x, hit.y) == (x, y)


# --------------------------------------------------------------- colours
def colour_scene(w: int = 120, h: int = 80) -> tuple[np.ndarray, tuple[int, int, int]]:
    image = np.zeros((h, w, 3), dtype=np.uint8)
    colour = (10, 200, 30)
    image[20:40, 30:50] = colour
    return image, colour


def test_find_color() -> None:
    image, colour = colour_scene()
    point = vision.find_color(Frame(image), colour, tolerance=5)
    assert point is not None
    assert point.x == pytest.approx(39.5)      # columns 30..49
    assert point.y == pytest.approx(29.5)      # rows 20..39
    assert vision.find_color(Frame(image), (255, 0, 255), tolerance=5) is None
    assert vision.find_color(Frame(image), colour, tolerance=5, min_pixels=10_000) is None


def test_count_color() -> None:
    image, colour = colour_scene()
    assert vision.count_color(Frame(image), colour, tolerance=5) == 20 * 20
    assert vision.count_color(Frame(image), colour, tolerance=5, region=(30, 20, 10, 20)) == 10 * 20
    assert vision.count_color(Frame(image), (255, 255, 255), tolerance=5) == 0


def test_color_near() -> None:
    image, colour = colour_scene()
    frame = Frame(image)
    assert vision.color_near(frame, (35, 25), colour, tolerance=5) is True
    assert vision.color_near(frame, (5, 5), colour, tolerance=5) is False


def test_bar_fill_half() -> None:
    image = np.zeros((40, 200, 3), dtype=np.uint8)
    colour = (0, 0, 220)
    bar = (20, 10, 100, 12)                     # x, y, w, h in pixels
    image[10:22, 20:70] = colour                # left half of the bar
    fill = vision.bar_fill(Frame(image), bar, colour)
    assert fill == pytest.approx(0.5, abs=0.05)
    image[10:22, 20:120] = colour
    assert vision.bar_fill(Frame(image), bar, colour) == pytest.approx(1.0, abs=0.01)
    assert vision.bar_fill(Frame(np.zeros((40, 200, 3), dtype=np.uint8)), bar, colour) == 0.0


# ------------------------------------------------------------ frame diff
def test_diff_and_changed() -> None:
    a = Frame(gradient_image(64, 48))
    same = Frame(gradient_image(64, 48))
    assert vision.diff(a, same) == 0.0
    assert vision.changed(a, same) is False

    moved = gradient_image(64, 48)
    moved[0:24, 0:32] = 255
    b = Frame(moved)
    assert vision.diff(a, b) > 2.0
    assert vision.changed(a, b) is True
    assert vision.changed(a, b, region=(32, 24, 32, 24)) is False   # untouched quarter
    assert vision.diff(a, Frame(gradient_image(32, 24))) == 255.0
