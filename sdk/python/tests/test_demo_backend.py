"""Демо-экран (docs/WORKSPACE.md, раздел 9): сценарий, коды, стики, размеры, свёрнутая игра и отключение."""
from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
import pytest

from astra_bot.devhost.backends import HostError
from astra_bot.devhost.demo import SIZES, DemoBackend

REPO = Path(__file__).resolve().parents[3]
PLAY = (800, 710)          # центр кнопки в координатах сценария
HERO_CARD = (260, 430)
MOVE_STICK = (300, 640)
AIM_STICK = (1300, 640)

SCENE: dict[str, Any] = {
    "version": 1, "title": "Проверка", "package": "com.astra.demo.test", "size": [1600, 900], "start": "menu",
    "vars": {"hero": 4},
    "results": ["win", "cancel", "lost", "draw"],
    "screens": {
        "menu": {"color": "#141a2e",
                 "draw": [{"kind": "code", "rect": [40, 40, 240, 40], "value": "hero", "bits": 6},
                          {"kind": "rect", "rect": [600, 640, 400, 140], "color": "#3f6bf2"},
                          {"kind": "text", "rect": [600, 640, 400, 140], "text": "PLAY", "size": 56,
                           "color": "#ffffff"}],
                 "zones": [{"rect": [600, 640, 400, 140], "goto": "search"},
                           {"rect": [80, 200, 360, 460], "next": "hero"}]},
        "search": {"color": "#2b2140", "match": "find", "after": {"ms": 600, "goto": "battle"}},
        "battle": {"color": "#1c4a2e",
                   "draw": [{"kind": "code", "rect": [320, 40, 960, 40], "value": "match", "bits": 32}],
                   "sticks": [{"id": "move", "at": MOVE_STICK, "r": 150},
                              {"id": "aim", "at": AIM_STICK, "r": 150}],
                   "after": {"ms": 1000, "goto": "result", "held": ["move", "aim"]}},
        "result": {"color": "#0e3340",
                   "draw": [{"kind": "result", "rect": [500, 240, 600, 200]}],
                   "zones": [{"rect": [600, 640, 400, 140], "goto": "menu"}]},
    },
}


@pytest.fixture
def clock() -> list[float]:
    return [0.0]


@pytest.fixture
def demo(clock: list[float]) -> DemoBackend:
    return DemoBackend(SCENE, size=(1600, 900), seed=7, clock=lambda: clock[0])


def read_code(image: np.ndarray, x: int, y: int, w: int, h: int, bits: int) -> int:
    """Код из кадра: клетки слева направо, старший бит первый, белая — 1."""
    value = 0
    for bit in range(bits):
        px = int(x + w * (bit + 0.5) / bits)
        b, g, r = image[int(y + h / 2), px]
        value = value * 2 + (int(b) + int(g) + int(r) > 380)
    return value


def tap(demo: DemoBackend, point: tuple[int, int]) -> None:
    demo.touch("down", 0, *point)
    demo.touch("up", 0, *point)


# ------------------------------------------------------------------- codes
def test_code_cells_carry_a_number(demo: DemoBackend) -> None:
    assert read_code(demo.frame(), 40, 40, 240, 40, 6) == 0
    tap(demo, HERO_CARD)
    assert read_code(demo.frame(), 40, 40, 240, 40, 6) == 1
    for _ in range(3):
        tap(demo, HERO_CARD)
    assert read_code(demo.frame(), 40, 40, 240, 40, 6) == 0, "переменная идёт по кругу 0…N−1"


def test_the_match_code_is_the_session_and_the_number(demo: DemoBackend, clock: list[float]) -> None:
    tap(demo, PLAY)
    assert demo.screen == "search"
    clock[0] += 0.7
    image = demo.frame()
    assert demo.screen == "battle"
    code = read_code(image, 320, 40, 960, 40, 32)
    assert code & 0xFFF == 1, "младшие 12 бит — номер матча"
    assert code >> 12 == demo.session, "старшие 20 — номер сеанса демо-экрана"
    assert 1 <= demo.session < 1 << 20
    assert read_code(demo.frame(), 320, 40, 960, 40, 32) == code, "повторный кадр показывает тот же код"


# ------------------------------------------------------------------ sticks
def hold_sticks(demo: DemoBackend, clock: list[float]) -> None:
    tap(demo, PLAY)
    clock[0] += 0.7
    demo.frame()
    assert demo.screen == "battle"


def test_sticks_need_two_different_fingers(demo: DemoBackend, clock: list[float]) -> None:
    hold_sticks(demo, clock)
    demo.touch("down", 0, *MOVE_STICK)
    clock[0] += 2.0
    demo.frame()
    assert demo.screen == "battle", "один стик держат — время боя не идёт"

    demo.touch("move", 0, *AIM_STICK)       # тот же палец переехал: стик «move» он уже не держит
    clock[0] += 2.0
    demo.frame()
    assert demo.screen == "battle", "один палец не может держать два стика"

    demo.touch("down", 1, *AIM_STICK)       # второй палец: теперь держат оба
    clock[0] += 0.5
    demo.frame()
    assert demo.screen == "battle", "время идёт только пока держат оба"
    clock[0] += 0.6
    demo.frame()
    assert demo.screen == "result"


def test_a_finger_that_goes_up_stops_the_clock(demo: DemoBackend, clock: list[float]) -> None:
    hold_sticks(demo, clock)
    demo.touch("down", 0, *MOVE_STICK)
    demo.touch("down", 1, *AIM_STICK)
    clock[0] += 0.5
    demo.frame()
    demo.touch("up", 1, *AIM_STICK)
    clock[0] += 5.0
    demo.frame()
    assert demo.screen == "battle"


# ----------------------------------------------------------------- results
def test_cancel_and_lost_do_not_show_a_result_screen(demo: DemoBackend, clock: list[float]) -> None:
    def search() -> None:
        tap(demo, PLAY)
        clock[0] += 0.7
        demo.frame()

    search()                                  # «win»
    assert (demo.screen, demo.match_number, demo.result) == ("battle", 1, "win")
    demo.screen = "menu"
    search()                                  # «cancel»: матча не было
    assert (demo.screen, demo.match_number) == ("menu", 1)
    search()                                  # «lost»: матч был, экрана результата нет
    assert (demo.screen, demo.match_number, demo.result) == ("menu", 2, "")
    search()                                  # «draw»
    assert (demo.screen, demo.match_number, demo.result) == ("battle", 3, "draw")


def test_the_result_screen_is_painted_by_the_outcome(demo: DemoBackend, clock: list[float]) -> None:
    tap(demo, PLAY)
    clock[0] += 0.7
    demo.frame()
    demo.touch("down", 0, *MOVE_STICK)
    demo.touch("down", 1, *AIM_STICK)
    clock[0] += 1.1
    image = demo.frame()
    assert demo.screen == "result"
    b, g, r = image[340, 800]
    assert (int(b), int(g), int(r)) == (0x71, 0xCC, 0x2E), "«win» — зелёная заливка #2ecc71"


# ------------------------------------------------------------------- sizes
@pytest.mark.parametrize("size", SIZES)
def test_every_size_of_the_screen(size: tuple[int, int], clock: list[float]) -> None:
    demo = DemoBackend(SCENE, size=size, clock=lambda: clock[0])
    image = demo.frame()
    assert image.shape == (size[1], size[0], 3)
    assert demo.info()["width"] == size[0] and demo.info()["height"] == size[1]
    # Кнопка стоит на той же доле экрана при любом размере.
    demo.touch("down", 0, int(0.5 * size[0]), int(0.79 * size[1]))
    demo.touch("up", 0, int(0.5 * size[0]), int(0.79 * size[1]))
    assert demo.screen == "search", f"кнопка не нажалась на {size}"


def test_a_too_small_screen_is_refused() -> None:
    with pytest.raises(HostError):
        DemoBackend(None, size=(100, 50))


# -------------------------------------------------------- game and device
def test_background_hides_the_game(demo: DemoBackend) -> None:
    assert demo.foreground() == "com.astra.demo.test"
    demo.background(True)
    assert demo.foreground() != "com.astra.demo.test"
    assert demo.frame() is not None
    demo.background(False)
    assert demo.foreground() == "com.astra.demo.test"


def test_disconnect_loses_the_device(demo: DemoBackend) -> None:
    demo.disconnect()
    with pytest.raises(HostError) as info:
        demo.frame()
    assert info.value.code == "device_lost"
    with pytest.raises(HostError):
        tap(demo, PLAY)
    demo.connect()
    assert demo.frame() is not None


# -------------------------------------------------------------- no scene
def test_without_a_scene_there_is_a_grid_and_the_fingers() -> None:
    demo = DemoBackend(None, size=(1600, 900))
    empty = demo.frame()
    assert empty.shape == (900, 1600, 3)
    demo.touch("down", 0, 400, 500)
    demo.touch("down", 1, 1200, 500)
    drawn = demo.frame()
    assert int(np.abs(drawn.astype(int) - empty.astype(int)).sum()) > 0, "пальцы видно на кадре"
    assert len(demo.fingers) == 2
    demo.touch("up", 0, 400, 500)
    assert len(demo.fingers) == 1


def test_the_example_scene_plays(tmp_path: Path) -> None:
    scene = REPO / "examples" / "workspace-demo" / "demo" / "scene.json"
    if not scene.is_file():
        pytest.skip("пример рабочего места отсутствует")
    clock = [0.0]
    demo = DemoBackend(scene, size=(1920, 1080), seed=3, clock=lambda: clock[0])
    assert demo.info()["model"] == "Spark Arena"
    assert demo.foreground() == "com.astra.demo.sparks"
    demo.tap(int(0.5 * 1920), int(0.87 * 1080))
    clock[0] += 0.6
    demo.frame()
    assert demo.screen == "battle"
    demo.touch("down", 0, int(300 / 1600 * 1920), int(640 / 900 * 1080))
    demo.touch("down", 1, int(1300 / 1600 * 1920), int(640 / 900 * 1080))
    clock[0] += 1.3
    demo.frame()
    assert demo.screen == "result"
    assert demo.result == "win"
