"""self.screen: бот, написанный под один телефон, находит и нажимает кнопки на экранах других размеров.

Игру рисует `game()`: кнопки одного размера в своих единицах и держатся за край, угол или центр, как в Unity.
"""
from __future__ import annotations

import json
import math
from pathlib import Path
import shutil
from types import SimpleNamespace
from typing import Any

import cv2
import numpy as np
import pytest

from astra_bot import vision
from astra_bot.checks import check
from astra_bot.cli import main
from astra_bot.devhost.backends import FakeBackend, HostError
from astra_bot.devhost.resize import ScreenOverride, parse_screen
from astra_bot.frame import Frame, Point
from astra_bot.manifest import read as read_manifest
from astra_bot.screen import Screen, aspect_problem, parse_anchor, place_point, place_rect, read_places, remember_place
from conftest import write_bot

PORTRAIT = (720, 1560)          # 19,5:9, как S24 Ultra, вдвое меньше
LANDSCAPE = (1560, 720)
#: имя -> (x, y, w, h) на снимке разработчика и край, за который кнопка держится в игре
BUTTONS = {
    PORTRAIT: {"back": ((30, 40, 80, 80), "top left"), "menu": ((610, 40, 80, 80), "top right"),
               "table": ((280, 700, 160, 120), "center"), "play": ((520, 1400, 170, 110), "bottom right"),
               "card": ((40, 1390, 120, 130), "bottom left")},
    LANDSCAPE: {"back": ((30, 40, 80, 80), "top left"), "fire": ((1380, 560, 120, 120), "bottom right"),
                "stick": ((90, 520, 150, 150), "bottom left"), "start": ((680, 300, 200, 90), "center")},
}
PORTRAIT_SCREENS = [(720, 1560), (1080, 2400), (540, 1170), (720, 1600), (1080, 1920), (720, 1280), (800, 1280)]
LANDSCAPE_SCREENS = [(b, a) for a, b in PORTRAIT_SCREENS]


def texture(name: str, w: int, h: int) -> np.ndarray:
    """Своя, ни на что не похожая картинка для каждой кнопки (крупные пятна переживают масштаб)."""
    rng = np.random.default_rng(sum(name.encode()) * 7919)
    return cv2.resize(rng.integers(30, 255, (6, 6, 3), dtype=np.uint8), (w, h), interpolation=cv2.INTER_CUBIC)


def game(size: tuple[int, int], base: tuple[int, int], match: float | None = None) -> np.ndarray:
    """Кадр игры на экране `size`. `match`: 0 — интерфейс растёт с шириной, 1 — с высотой, None — с короткой стороной."""
    if match is None:
        match = 0.0 if base[0] < base[1] else 1.0
    k = math.exp((1 - match) * math.log(size[0] / base[0]) + match * math.log(size[1] / base[1]))
    image = np.full((size[1], size[0], 3), (46, 60, 34), dtype=np.uint8)
    for name, (rect, anchor) in BUTTONS[base].items():
        x, y, w, h = (round(v * k) for v in place_rect(rect, base, (size[0] / k, size[1] / k), anchor))
        image[y:y + h, x:x + w] = texture(name, w, h)
    return image


def centre(size: tuple[int, int], base: tuple[int, int], name: str, match: float | None = None) -> tuple[float, float]:
    if match is None:
        match = 0.0 if base[0] < base[1] else 1.0
    k = math.exp((1 - match) * math.log(size[0] / base[0]) + match * math.log(size[1] / base[1]))
    rect, anchor = BUTTONS[base][name]
    x, y, w, h = place_rect(rect, base, (size[0] / k, size[1] / k), anchor)
    return (x + w / 2) * k, (y + h / 2) * k


class Phone:
    """Телефон игрока: отдаёт кадр и запоминает касания в пикселях."""

    def __init__(self, image: np.ndarray) -> None:
        self.shot, self.taps, self.frames = Frame(image), [], 0
        self.size = self.shot.size

    def frame(self) -> Frame:
        self.frames += 1
        return self.shot

    def _px(self, target: Any) -> tuple[float, float]:
        assert all(isinstance(v, float) and 0.0 <= v <= 1.0 for v in target), target
        return target[0] * self.size[0], target[1] * self.size[1]

    def tap(self, target: Any) -> None:
        self.taps.append(self._px(target))

    def hold(self, target: Any, ms: int = 0) -> None:
        self.taps.append((*self._px(target), ms))

    def swipe(self, start: Any, end: Any, ms: int = 0) -> None:
        self.taps.append((*self._px(start), *self._px(end), ms))


@pytest.fixture(scope="module")
def cut(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Шаблоны, вырезанные `astra-bot crop` из снимков разработчика."""
    tmp_path = tmp_path_factory.mktemp("cut")
    for base, buttons in BUTTONS.items():
        shot = tmp_path / f"shot-{base[0]}.png"
        Frame(game(base, base)).save(shot)
        for name, (rect, _) in buttons.items():
            assert main(["crop", str(shot), *map(str, rect), "-o", str(tmp_path / f"t{base[0]}" / f"{name}.png")]) == 0
    return tmp_path


@pytest.fixture
def bot_dir(tmp_path: Path, cut: Path) -> Path:
    shutil.copytree(cut, tmp_path, dirs_exist_ok=True)
    vision.configure(base_size=(0, 0), root=tmp_path)
    return tmp_path


def screen_of(phone: Any, base: tuple[int, int], scale: Any = "short", **options: Any) -> Screen:
    vision.configure(base_size=base, root=vision._root)
    return Screen(phone, base, scale, sleep=lambda s: None, **options)


SCREENS = [(PORTRAIT, s) for s in PORTRAIT_SCREENS] + [(LANDSCAPE, s) for s in LANDSCAPE_SCREENS]


# ---------------------------------------------------------------- places
@pytest.mark.parametrize("base, size", SCREENS)
def test_every_button_is_found_and_tapped_on_every_screen(bot_dir: Path, base, size) -> None:
    phone = Phone(game(size, base))
    screen = screen_of(phone, base)
    for name in BUTTONS[base]:
        hit = screen.find(f"t{base[0]}/{name}.png", anywhere=False)      # только там, где кнопка должна быть
        assert hit is not None, name
        screen.tap(hit)
        assert phone.taps[-1] == pytest.approx(centre(size, base, name), abs=3), name


@pytest.mark.parametrize("base, size", SCREENS)
def test_numbers_from_my_screenshot_reach_the_same_button(base, size) -> None:
    phone = Phone(game(size, base))
    screen = screen_of(phone, base)
    for name, ((x, y, w, h), anchor) in BUTTONS[base].items():
        screen.tap(x + w // 2, y + h // 2, anchor=anchor)
        assert phone.taps[-1] == pytest.approx(centre(size, base, name), abs=2), name
        screen.tap(x + w // 2, y + h // 2)                               # без anchor — ближайший край
        assert phone.taps[-1] == pytest.approx(centre(size, base, name), abs=2), name


def test_fractions_and_found_points_are_taken_as_they_are() -> None:
    phone = Phone(np.zeros((2400, 1080, 3), np.uint8))
    screen = screen_of(phone, PORTRAIT)
    screen.tap(0.5, 0.25)
    screen.tap((0.5, 0.25))
    assert phone.taps == [(540.0, 600.0)] * 2
    screen.tap(Point(360, 800))                                          # рабочий экран 720x1600
    assert phone.taps[-1] == pytest.approx((540, 1200))


def test_swipe_and_hold() -> None:
    phone = Phone(np.zeros((1600, 720, 3), np.uint8))
    screen = screen_of(phone, PORTRAIT)
    screen.swipe((100, 1450), (360, 780), ms=250)                        # из руки на стол
    assert phone.taps[-1] == pytest.approx((100, 1490, 360, 800, 250))
    screen.hold(100, 1450, ms=700)
    assert phone.taps[-1] == pytest.approx((100, 1490, 700))


@pytest.mark.parametrize("anchor, point", [
    ("top left", (100, 200)), ("bottom right", (180, 600)), ("center", (140, 400)), ("stretch", (140, 280)),
    ("bottom", (140, 600)), ("center top", (140, 200)), ("Bottom-Right", (180, 600)),
])
def test_anchors(anchor: str, point: tuple[float, float]) -> None:
    assert place_point(100, 200, (200, 1000), (280, 1400), anchor) == pytest.approx(point)


def test_a_wrong_anchor_is_explained() -> None:
    for bad in ("bottom top", "corner", "left left"):
        with pytest.raises(ValueError, match="anchor"):
            parse_anchor(bad)


def test_a_wide_region_keeps_both_edges() -> None:
    assert place_rect((20, 900, 160, 80), (200, 1000), (300, 1400)) == pytest.approx((20, 1300, 260, 80))
    assert place_rect((0, 0, 200, 1000), (200, 1000), (300, 1400)) == pytest.approx((0, 0, 300, 1400))


# ----------------------------------------------------------------- scale
@pytest.mark.parametrize("scale, match", [("width", 0.0), ("height", 1.0), (0.5, 0.5)])
def test_the_scale_of_the_game_can_be_told(bot_dir: Path, scale, match) -> None:
    size = (1280, 800)
    phone = Phone(game(size, LANDSCAPE, match))
    hit = screen_of(phone, LANDSCAPE, scale).find("t1560/start.png", 0.95, anywhere=False)
    assert hit is not None


@pytest.mark.parametrize("match", [0.0, 0.5, 1.0])
def test_auto_measures_the_scale_once_and_remembers_it(bot_dir: Path, match: float) -> None:
    size, store = (1280, 800), bot_dir / "screen.json"
    phone = Phone(game(size, LANDSCAPE, match))
    screen = screen_of(phone, LANDSCAPE, "auto", store=store, package="com.game")
    hit = screen.find("t1560/start.png", 0.9)
    assert hit is not None
    screen.tap(hit)
    assert phone.taps[-1] == pytest.approx(centre(size, LANDSCAPE, "start", match), abs=3)
    assert json.loads(store.read_text("utf-8"))["1280x800 com.game"] == pytest.approx(match, abs=0.12)
    again = screen_of(phone, LANDSCAPE, "auto", store=store, package="com.game")
    again._again = float("inf")                                          # измерять больше не нужно
    assert again.find("t1560/fire.png", 0.9, anywhere=False) is not None


def test_auto_does_not_search_again_and_again(bot_dir: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    phone = Phone(np.zeros((800, 1280, 3), np.uint8))
    screen = screen_of(phone, LANDSCAPE, "auto")
    screen._pause = 600.0
    calls: list[float] = []
    real = vision.find_all
    monkeypatch.setattr(vision, "find_all", lambda *a, **k: calls.append(1) or real(*a, **k))
    for _ in range(5):
        assert screen.find("t1560/start.png") is None
    first = len(calls)
    assert first < 25 + 5 * 2, "перебор масштабов — один раз в RETRY секунд, а не на каждом кадре"


def test_auto_on_the_same_shape_measures_nothing(bot_dir: Path) -> None:
    screen = screen_of(Phone(game((540, 1170), PORTRAIT)), PORTRAIT, "auto")
    assert screen.find("t720/play.png") is not None and screen._measured() == {}


# ------------------------------------------------------------- templates
def test_places_are_written_by_crop_and_used(bot_dir: Path) -> None:
    places = read_places(bot_dir / "t720")
    assert places["play.png"].base == PORTRAIT and places["play.png"].rect == (520, 1400, 170, 110)


def test_a_template_from_another_phone_keeps_its_own_scale(bot_dir: Path) -> None:
    other = (1080, 2340)                                                 # вторым телефоном сняли в полтора раза крупнее
    shot = bot_dir / "other.png"
    Frame(game(other, PORTRAIT)).save(shot)
    assert main(["crop", str(shot), "780", "2100", "255", "165", "-o", str(bot_dir / "t720" / "play2.png"),
                 "--anchor", "bottom right"]) == 0
    size = (720, 1600)
    phone = Phone(game(size, PORTRAIT))
    screen = screen_of(phone, PORTRAIT)
    hit = screen.find("t720/play2.png", anywhere=False)
    assert hit is not None
    screen.tap(hit)
    assert phone.taps[-1] == pytest.approx(centre(size, PORTRAIT, "play"), abs=3)


def test_without_a_place_the_whole_screen_is_searched(bot_dir: Path) -> None:
    (bot_dir / "t720" / "places.json").unlink()
    phone = Phone(game((1080, 2400), PORTRAIT))
    assert screen_of(phone, PORTRAIT).find("t720/play.png") is not None


def test_a_button_that_moved_is_found_elsewhere_unless_told_not_to(bot_dir: Path) -> None:
    image = np.full((1560, 720, 3), 40, np.uint8)
    image[300:410, 100:270] = texture("play", 170, 110)
    screen = screen_of(Phone(image), PORTRAIT)
    assert screen.find("t720/play.png", anywhere=False) is None
    assert screen.find("t720/play.png") is not None


def test_a_broken_places_file_is_not_a_crash(bot_dir: Path) -> None:
    file = bot_dir / "t720" / "places.json"
    for text in ("{", "[]", '{"play.png": {"base": [1], "rect": "x"}}', '{"play.png": 5}'):
        file.write_text(text, "utf-8")
        assert read_places(bot_dir / "t720") == {}
    remember_place(bot_dir / "t720" / "a.png", (10, 20), (1, 2, 3, 4), "top")
    assert read_places(bot_dir / "t720")["a.png"].anchor == "top"


def test_region_is_given_in_my_pixels(bot_dir: Path) -> None:
    screen = screen_of(Phone(game((1080, 2400), PORTRAIT)), PORTRAIT)
    assert screen.find("t720/play.png", region=(480, 1360, 240, 190)) is not None
    assert screen.find("t720/play.png", region=(0, 0, 240, 190)) is None
    assert screen.find("t720/play.png", region=(0.5, 0.8, 0.5, 0.2)) is not None


# ---------------------------------------------------------------- frames
def test_the_frame_is_in_my_pixels(bot_dir: Path) -> None:
    phone = Phone(game((1080, 2400), PORTRAIT))
    screen = screen_of(phone, PORTRAIT)
    frame = screen.frame()
    assert frame.size == (720, 1600) and frame.image.shape == (1600, 720, 3)
    x, y, w, h = screen.region(520, 1400, 170, 110)
    piece = frame.crop((round(x), round(y), round(w), round(h)))
    assert float(np.abs(piece.image.astype(int) - texture("play", 170, 110)).mean()) < 6
    hit = vision.find(frame, "t720/play.png")                             # обычный поиск на таком кадре масштаб не меняет
    assert hit is not None and (hit.w, hit.h) == (170, 110)
    screen.tap(hit)
    assert phone.taps[-1] == pytest.approx(centre((1080, 2400), PORTRAIT, "play"), abs=3)


def test_without_a_base_size_everything_is_plain_pixels() -> None:
    phone = Phone(np.zeros((1600, 720, 3), np.uint8))
    screen = screen_of(phone, (0, 0))
    screen.tap(100, 1500)
    assert phone.taps == [pytest.approx((100, 1500))]
    assert screen.frame().size == (720, 1600)


def test_wait_for_and_tap_template(bot_dir: Path) -> None:
    phone = Phone(game((720, 1600), PORTRAIT))
    screen = screen_of(phone, PORTRAIT)
    assert screen.tap_template("t720/play.png", timeout=1)
    assert phone.taps[-1] == pytest.approx(centre((720, 1600), PORTRAIT, "play"), abs=3)
    phone.shot = Frame(np.zeros((1600, 720, 3), np.uint8))
    assert screen.tap_template("t720/play.png") is False


# -------------------------------------------------------------- manifest
def test_the_new_manifest_fields(tmp_path: Path) -> None:
    folder = write_bot(tmp_path / "a", "", screen={"base_width": 720, "base_height": 1560, "scale": "auto", "aspect": [1.7, 2.4]})
    manifest, problems, _ = read_manifest(folder)
    assert problems == [] and manifest.screen_scale == "auto" and manifest.aspect == (1.7, 2.4)
    manifest, problems, _ = read_manifest(write_bot(tmp_path / "b", ""))
    assert problems == [] and manifest.screen_scale == "short" and manifest.aspect is None
    for screen, word in (({"scale": "big"}, "scale"), ({"scale": 2}, "scale"), ({"scale": True}, "scale"),
                         ({"aspect": [2, 1]}, "aspect"), ({"aspect": 2}, "aspect")):
        manifest, problems, _ = read_manifest(write_bot(tmp_path / "c", "", screen=screen))
        assert manifest is None and word in " ".join(problems), screen


def test_aspect_problem() -> None:
    assert aspect_problem((1080, 2400), (2.1, 2.3)) == "" == aspect_problem((2400, 1080), (2.1, 2.3))
    assert aspect_problem((1080, 1920), None) == "" == aspect_problem((0, 0), (2.1, 2.3))
    assert "1080x1920" in aspect_problem((1080, 1920), (2.1, 2.3))


# ------------------------------------------------------------ a real run
BOT = """
from astra_bot import Bot, run

class B(Bot):
{extra}
    def loop(self):
        {body}
        return False

if __name__ == "__main__":
    run(B)
"""


def run_bot(make_host, folder: Path, image: np.ndarray) -> tuple[Any, FakeBackend]:
    backend = FakeBackend(image)
    host = make_host(folder, backend)
    host.start()
    assert host.exited.wait(20)
    return host, backend


def test_a_bot_taps_the_button_of_another_phone(tmp_path: Path, bot_dir: Path, make_host) -> None:
    folder = write_bot(tmp_path / "bot", BOT.format(extra="", body='assert self.screen.tap_template("t720/play.png")'),
                       screen={"base_width": 720, "base_height": 1560})
    (folder / "t720").mkdir()
    for name in ("play.png", "places.json"):
        (folder / "t720" / name).write_bytes((bot_dir / "t720" / name).read_bytes())
    host, backend = run_bot(make_host, folder, game((1080, 2400), PORTRAIT))
    assert host.exit_code == 0, host.stopped_reason
    taps = [a for a in backend.actions if a["kind"] == "tap"]
    assert (taps[0]["x"], taps[0]["y"]) == pytest.approx(centre((1080, 2400), PORTRAIT, "play"), abs=4)


def test_a_screen_out_of_range_is_refused_before_the_start(tmp_path: Path, make_host) -> None:
    folder = write_bot(tmp_path / "bot", BOT.format(extra="", body="self.device.tap(1, 1)"), screen={"aspect": [2.1, 2.3]})
    host, backend = run_bot(make_host, folder, np.zeros((1920, 1080, 3), np.uint8))
    assert (host.exit_code, host.stopped_reason) == (1, "screen")
    assert backend.actions == []


@pytest.mark.parametrize("extra", ["    def screen(self): return 'mine'\n    def keys(self): return 'k'",
                                   "    def __init__(self):\n        super().__init__()\n        self.screen = lambda: 'mine'\n        self.keys = lambda: 'k'"])
def test_an_old_bot_keeps_its_own_screen(tmp_path: Path, make_host, extra: str) -> None:
    folder = write_bot(tmp_path / "bot", BOT.format(extra=extra, body="assert (self.screen(), self.keys()) == ('mine', 'k')"))
    host, _ = run_bot(make_host, folder, np.zeros((100, 200, 3), np.uint8))
    assert host.exit_code == 0, host.stopped_reason


# -------------------------------------------------------------- commands
def test_the_screens_command_shows_what_is_found(tmp_path: Path, bot_dir: Path, capsys: pytest.CaptureFixture[str]) -> None:
    folder = write_bot(tmp_path / "bot", "", screen={"base_width": 720, "base_height": 1560, "aspect": [2.0, 2.3]})
    (bot_dir / "t720").rename(folder / "templates")
    shots = tmp_path / "shots"
    for w, h in ((1080, 2400), (720, 1280)):
        Frame(game((w, h), PORTRAIT)).save(shots / f"{w}x{h}.png")
    capsys.readouterr()
    assert main(["screens", str(shots), str(folder)]) == 0
    out = capsys.readouterr().out
    assert "не найдено 0" in out and out.count("найден ") == 10 and "не подходит" in out
    Frame(np.zeros((1600, 720, 3), np.uint8)).save(shots / "empty.png")
    assert main(["screens", str(shots / "empty.png"), str(folder)]) == 0
    assert "не найдено 5" in capsys.readouterr().out


class FakeWm:
    """`wm size` и `wm density` телефона."""

    def __init__(self, deny: str = "") -> None:
        self.size, self.density, self.deny, self.lost = None, None, deny, False

    def __call__(self, command: str) -> str:
        if self.lost:
            raise HostError("device_lost", "device offline")
        words = command.split()
        if len(words) == 3:
            if self.deny == "error":
                raise HostError("internal", "java.lang.SecurityException: WRITE_SECURE_SETTINGS")
            if self.deny != "silent":
                setattr(self, words[1], None if words[2] == "reset" else words[2])
            return ""
        physical, now = {"size": ("1440x3120", self.size), "density": ("600", self.density)}[words[1]]
        return f"Physical {words[1]}: {physical}\n" + (f"Override {words[1]}: {now}\n" if now else "")


def test_the_screen_is_changed_and_put_back(tmp_path: Path) -> None:
    wm = FakeWm()
    override = ScreenOverride(wm, "R5/1:2", tmp_path)
    override.set(1080, 2400, 420)
    assert (wm.size, wm.density) == ("1080x2400", "420")
    assert override.restore() is True and (wm.size, wm.density) == (None, None)
    assert override.restore() is False


def test_a_size_that_was_changed_before_us_comes_back(tmp_path: Path) -> None:
    wm = FakeWm()
    wm.size, wm.density = "1080x2340", "450"
    override = ScreenOverride(wm, "s", tmp_path)
    override.set(720, 1600, 280)
    override.restore()
    assert (wm.size, wm.density) == ("1080x2340", "450")


def test_after_a_break_the_next_start_puts_it_back(tmp_path: Path) -> None:
    wm = FakeWm()
    first = ScreenOverride(wm, "s", tmp_path)
    first.set(1080, 2400, 420)
    wm.lost = True
    with pytest.raises(HostError):
        first.restore()
    wm.lost = False
    second = ScreenOverride(wm, "s", tmp_path)                            # новый запуск, экран ещё чужой
    second.set(720, 1600, 280)
    assert second.restore() and (wm.size, wm.density) == (None, None)


@pytest.mark.parametrize("deny", ["error", "silent"])
def test_a_phone_that_refuses_is_explained(tmp_path: Path, deny: str) -> None:
    wm = FakeWm(deny)
    with pytest.raises(HostError) as caught:
        ScreenOverride(wm, "s", tmp_path).set(1080, 2400, 420)
    assert "Xiaomi" in caught.value.message and (wm.size, wm.density) == (None, None)


def test_the_screen_argument() -> None:
    assert parse_screen("1080x2400/420") == (1080, 2400, 420)
    assert parse_screen("1080x2400")[2] == 450 and parse_screen("720x1600")[2] == 320
    assert parse_screen("1600x2560")[2] == 320 == parse_screen("1500x2000")[2], "планшет, а не огромный телефон"
    assert parse_screen("1000x2200")[2] == 417
    for bad in ("1080", "100x200", "1080x9999", "axb"):
        with pytest.raises(ValueError, match="--screen"):
            parse_screen(bad)


# ------------------------------------------------- found by the review
def test_auto_is_quick_even_when_the_button_is_not_there(bot_dir: Path) -> None:
    phone = Phone(np.random.default_rng(1).integers(0, 255, (2560, 1600, 3), np.uint8))
    screen = screen_of(phone, PORTRAIT, "auto")
    passes: list[int] = []
    real = vision.find_all
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(vision, "find_all", lambda frame, *a, **k: passes.append(frame.width) or real(frame, *a, **k))
        assert screen.find("t720/play.png") is None
    assert len([w for w in passes if w > 700]) <= 3, "на полном кадре — только обычный поиск"
    assert screen._pause > Screen.RETRY


def test_numbers_without_a_base_size_warn_once(caplog: pytest.LogCaptureFixture) -> None:
    screen = screen_of(Phone(np.zeros((1600, 720, 3), np.uint8)), (0, 0))
    screen.tap(0.5, 0.5)
    assert not caplog.records
    screen.tap(10, 20)
    screen.tap(30, 40)
    assert len([r for r in caplog.records if "base_width" in r.getMessage()]) == 1


def test_strict_check_reminds_of_the_base_size(tmp_path: Path) -> None:
    code = BOT.format(extra="", body="self.screen.tap(1, 2)")
    warned = lambda folder: [f for f in check(folder, strict=True)[1] if "self.screen" in f.message]
    assert [f.severity for f in warned(write_bot(tmp_path / "a", code))] == ["warn"]
    assert not warned(write_bot(tmp_path / "b", code, screen={"base_width": 720, "base_height": 1560}))


def test_points_and_pieces_do_not_resize_the_whole_frame() -> None:
    size = (1080, 2400)
    frame = screen_of(Phone(game(size, PORTRAIT)), PORTRAIT).frame()
    whole = screen_of(Phone(game(size, PORTRAIT)), PORTRAIT).frame()
    assert whole.image.shape == (1600, 720, 3)
    x, y, w, h = 500, 1420, 200, 140
    piece = frame.crop((x, y, w, h))
    assert frame._image is None and piece.size == (w, h) and piece.origin == (x, y)
    assert float(np.abs(piece.image.astype(int) - whole.image[y:y + h, x:x + w]).mean()) < 4
    for px, py in ((0, 0), (719, 1599), (360, 800), (600, 1500)):
        assert frame.pixel(px, py) == pytest.approx(whole.pixel(px, py), abs=25)
    assert frame._image is None
    assert vision.find(piece, texture("play", 170, 110)) is not None


def test_find_wants_the_whole_frame(bot_dir: Path) -> None:
    phone = Phone(game((720, 1600), PORTRAIT))
    with pytest.raises(ValueError, match="region"):
        screen_of(phone, PORTRAIT).find("t720/play.png", frame=phone.shot.crop((0, 0, 300, 300)))


def test_crop_warns_about_an_area_outside_the_screenshot(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    Frame(game(PORTRAIT, PORTRAIT)).save(tmp_path / "s.png")
    assert main(["crop", str(tmp_path / "s.png"), "700", "1500", "340", "220", "-o", str(tmp_path / "t.png")]) == 0
    assert "20x60" in capsys.readouterr().out


@pytest.mark.parametrize("other", [["--demo"], ["--replay", "x"]])
def test_screen_needs_a_real_phone(tmp_path: Path, other: list[str]) -> None:
    with pytest.raises(SystemExit, match="--screen"):
        main(["run", str(tmp_path), "--screen", "1080x2400", *other])


def test_a_turned_base_size_is_noticed(tmp_path: Path) -> None:
    _, problems, warnings = read_manifest(write_bot(tmp_path / "a", "", screen={"base_width": 720, "base_height": 1560, "orientation": "landscape"}))
    assert problems == [] and any("orientation" in w for w in warnings)
