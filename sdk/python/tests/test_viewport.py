"""Кадр: прямоугольник игры внутри него, доли против пикселей и вырезанные куски (docs/WORKSPACE.md, раздел 8)."""
from __future__ import annotations

import pytest

from astra_bot.frame import Frame, Match, Point, Viewport, as_xy, is_norm, is_norm_region
from conftest import gradient_image


def frame(width: int, height: int) -> Frame:
    return Frame(gradient_image(width, height))


def test_a_frame_of_the_same_shape_has_no_bars() -> None:
    vp = frame(1920, 1080).viewport(16 / 9)
    assert vp.rect == (0, 0, 1920, 1080)
    assert vp.to_frame(0.5, 0.5) == (0.5, 0.5)
    assert vp.to_content(0.5, 0.5) == (0.5, 0.5)


def test_a_longer_screen_gets_bars_on_the_sides() -> None:
    vp = frame(2340, 1080).viewport(16 / 9)
    assert vp.rect == (210, 0, 1920, 1080)
    assert vp.size == (1920, 1080)
    assert vp.aspect == pytest.approx(16 / 9)
    left, top = vp.to_frame(0.0, 0.0)
    assert left == pytest.approx(210 / 2340)
    assert top == 0.0
    centre = vp.to_frame(0.5, 0.5)
    assert centre == (pytest.approx(0.5), pytest.approx(0.5))


def test_a_taller_screen_gets_bars_above_and_below() -> None:
    vp = frame(1600, 1200).viewport(16 / 9)
    assert vp.rect == (0, 150, 1600, 900)
    x, y = vp.to_frame(0.5, 1.0)
    assert x == pytest.approx(0.5)
    assert y == pytest.approx(1050 / 1200)


def test_to_frame_and_to_content_are_each_other() -> None:
    vp = frame(2340, 1080).viewport(16 / 9)
    for point in ((0.0, 0.0), (0.25, 0.75), (0.85, 0.85), (1.0, 1.0)):
        back = vp.to_content(*vp.to_frame(*point))
        assert back[0] == pytest.approx(point[0], abs=1e-6)
        assert back[1] == pytest.approx(point[1], abs=1e-6)


def test_a_point_on_the_bar_is_outside_the_content() -> None:
    vp = frame(2340, 1080).viewport(16 / 9)
    x, _ = vp.to_content(0.01, 0.5)
    assert x < 0.0, "левая полоса — это не картинка игры"


def test_to_frame_stays_within_the_frame() -> None:
    vp = frame(2340, 1080).viewport(16 / 9)
    assert vp.to_frame(-5.0, 9.0) == (0.0, 1.0), "доли кадра не выходят за 0..1: их ждёт device.tap"


def test_the_rounded_height_of_a_video_keeps_the_fractions() -> None:
    """Кодировщик округляет сторону до кратной 8: 1600×900 и 1600×896 — один экран (таблица раздела 8)."""
    for width, height in ((1600, 900), (1600, 896), (1920, 1080)):
        vp = frame(width, height).viewport(16 / 9)
        assert vp.to_frame(0.85, 0.85) == (pytest.approx(0.85, abs=0.01), pytest.approx(0.85, abs=0.01))


def test_a_viewport_is_frozen_and_bad_aspects_are_refused() -> None:
    vp = frame(1600, 900).viewport(16 / 9)
    assert isinstance(vp, Viewport)
    with pytest.raises(Exception):
        vp.x = 1  # type: ignore[misc]
    for bad in (0, -1, True, "16/9"):
        with pytest.raises(ValueError):
            frame(1600, 900).viewport(bad)  # type: ignore[arg-type]


# ------------------------------------------------------------ доли и пиксели
def test_a_region_is_fractions_when_one_number_is_fractional() -> None:
    """`region=(0, 0.5, 1, 0.5)` из docs/dev/03-api.md — нижняя половина кадра, а не область 1x1."""
    full = frame(320, 180)
    assert is_norm_region((0, 0.5, 1, 0.5)) is True
    assert full.rect((0, 0.5, 1, 0.5)) == (0, 90, 320, 90)
    assert full.rect((0.0, 0.0, 1.0, 1.0)) == (0, 0, 320, 180)
    assert is_norm_region((0, 0, 1, 1)) is False, "целые числа — всегда пиксели"
    assert full.rect((0, 0, 1, 1)) == (0, 0, 1, 1)
    assert is_norm_region((10.5, 20.5, 100.0, 50.0)) is False, "дробные, но больше единицы — пиксели"
    assert full.rect((10.5, 20.5, 100.0, 50.0)) == (10, 20, 100, 50)


def test_a_region_that_mixes_fractions_and_pixels_is_refused() -> None:
    for mixed in ((0, 0.5, 1920, 0.5), (0.25, 10, 100, 50), (0.5, 0.5, 1920.0, 1080.0)):
        with pytest.raises(ValueError, match="доли"):
            frame(320, 180).rect(mixed)  # type: ignore[arg-type]


def test_a_point_follows_the_same_rule() -> None:
    assert is_norm(0, 0.5) is True and is_norm(0.5, 1) is True
    assert is_norm(0, 0) is False and is_norm(1, 1) is False, "целые — пиксели, как и раньше"
    assert is_norm(100, 0.5) is False, "смесь у точки остаётся пикселями: боты 1.2.0 так пишут"
    assert frame(320, 180).to_px(0, 0.5) == Point(0.0, 90.0)


def test_the_centre_of_a_match_is_always_pixels() -> None:
    """`as_xy(Match(0, 0, 2, 2))` раньше давало (1.0, 1.0) — это читалось как правый нижний угол кадра."""
    assert as_xy(Match(0, 0, 2, 2, 1.0)) == (1, 1)
    assert is_norm(*as_xy(Match(0, 0, 2, 2, 1.0))) is False
    assert as_xy(Match(100, 50, 31, 21, 1.0)) == (116, 60)
    assert frame(320, 180).to_px(*as_xy(Match(0, 0, 2, 2, 1.0))) == Point(1.0, 1.0)


# ------------------------------------------------------------------- crop
def test_a_cropped_frame_remembers_where_it_was() -> None:
    full = frame(320, 180)
    piece = full.crop((40, 30, 60, 50))
    assert full.origin == (0, 0)
    assert piece.origin == (40, 30) and piece.size == (60, 50)
    assert piece.crop((10, 10, 20, 20)).origin == (50, 40), "кусок куска помнит общий угол"

    hit = Match(5, 7, 10, 10, 0.9, "btn")
    moved = piece.to_full(hit)
    assert (moved.x, moved.y, moved.w, moved.h) == (45, 37, 10, 10) and moved.name == "btn"
    assert piece.to_full(Point(1.0, 2.0)) == Point(41.0, 32.0)
    assert piece.to_full((1, 2)) == Point(41.0, 32.0)
