"""Касания: два пальца, принудительное отпускание, кадры в своём потоке и пределы (docs/WORKSPACE.md, раздел 8)."""
from __future__ import annotations

import threading
import time
from typing import Any

import numpy as np
import pytest

from astra_bot.devhost import host as host_module
from astra_bot.devhost.backends import FakeBackend
from conftest import finish, gradient_image, log_text, wait_for, wait_for_log

IMAGE = (320, 180)
#: манифест бота с рабочим местом: такому боту «Стоп» закрывает ввод сразу
WORKSPACE = {"version": 1, "series": {"goals": ["matches"]}}


def touches(backend: FakeBackend, action: str | None = None, pointer: int | None = None) -> list[dict[str, Any]]:
    return [a for a in backend.actions if a["kind"] == "touch"
            and (action is None or a["action"] == action)
            and (pointer is None or a["pointer"] == pointer)]


# ------------------------------------------------------------ two fingers
TWO_FINGERS_BOT = """
from astra_bot import Bot, run


class B(Bot):
    def loop(self):
        with self.device.finger(0, (0.2, 0.8)) as left, self.device.finger(1, (0.8, 0.8)) as right:
            left.move((0.25, 0.75))
            right.move((0.75, 0.75))
            self.log.info("держу двумя")
        self.log.info("отпустил")
        return False


if __name__ == "__main__":
    run(B)
"""


def test_two_fingers_go_down_move_and_come_up(bot_folder, make_host) -> None:
    backend = FakeBackend(gradient_image(*IMAGE))
    host = make_host(bot_folder(TWO_FINGERS_BOT), backend)
    host.start()

    assert finish(host) == 0
    assert "отпустил" in log_text(host)
    assert [(a["action"], a["pointer"]) for a in touches(backend)] == [
        ("down", 0), ("down", 1), ("move", 0), ("move", 1), ("up", 1), ("up", 0)]
    assert host.fingers == {}


# --------------------------------------------------------- pause and resume
HOLD_BOT = """
from astra_bot import Bot, run


class B(Bot):
    def loop(self):
        with self.device.finger(0, (0.2, 0.8)) as left, self.device.finger(1, (0.8, 0.8)) as right:
            self.log.info("оба пальца внизу")
            for step in range(200):
                left.move((0.2 + step % 3 / 100, 0.8))      # левый двигается, правый только держат
                self.sleep(0.05)
                if self.settings["stop"]:
                    break
        self.log.info("вышел из блока")
        return False


if __name__ == "__main__":
    run(B)
"""


def test_a_pause_lifts_the_fingers_and_the_sdk_presses_them_back(bot_folder, make_host) -> None:
    folder = bot_folder(HOLD_BOT, workspace=WORKSPACE,
                        settings=[{"key": "stop", "type": "bool", "label": "Стоп", "default": False}])
    backend = FakeBackend(gradient_image(*IMAGE))
    host = make_host(folder, backend)
    host.start()

    assert wait_for_log(host, "оба пальца внизу"), log_text(host)
    assert wait_for(lambda: len(touches(backend, "move", 0)) >= 2), "бот не начал двигать палец"
    host.pause()

    assert wait_for(lambda: host.fingers == {}), "хост не отпустил пальцы на паузе"
    assert {a["pointer"] for a in touches(backend, "up")} == {0, 1}, "подняты оба пальца, а не только тот, что двигался"
    ups = len(touches(backend, "up"))

    host.resume()
    assert wait_for(lambda: set(host.fingers) == {0, 1}, 10), f"после паузы внизу только {set(host.fingers)}"
    downs = [a for a in touches(backend, "down") if a["ts"] > touches(backend, "up")[-1]["ts"]]
    assert {a["pointer"] for a in downs} == {0, 1}, "SDK ставит обратно и тот палец, который только держат"
    assert len(touches(backend, "up")) == ups, "лишних отпусканий не было"
    assert not host.exited.is_set(), "бот должен пережить паузу"

    host.set_settings({"stop": True})
    assert finish(host) == 0
    assert "вышел из блока" in log_text(host)


def test_stop_closes_the_input_and_lifts_the_fingers(bot_folder, make_host) -> None:
    folder = bot_folder(HOLD_BOT, workspace=WORKSPACE,
                        settings=[{"key": "stop", "type": "bool", "label": "Стоп", "default": False}])
    backend = FakeBackend(gradient_image(*IMAGE))
    host = make_host(folder, backend)
    host.start()

    assert wait_for_log(host, "оба пальца внизу"), log_text(host)
    host.stop()

    assert finish(host) == 0
    assert host.fingers == {}
    assert {a["pointer"] for a in touches(backend, "up")} == {0, 1}


# ------------------------------------------------------------------ crash
CRASH_HOLDER_BOT = """
from astra_bot import Bot, run


class B(Bot):
    def loop(self):
        self.device.touch("down", (0.3, 0.3), pointer=2)
        self.log.info("палец внизу")
        raise RuntimeError("бот упал с пальцем на экране")


if __name__ == "__main__":
    run(B)
"""


def test_a_crash_with_a_finger_down_releases_it(bot_folder, make_host) -> None:
    backend = FakeBackend(gradient_image(*IMAGE))
    host = make_host(bot_folder(CRASH_HOLDER_BOT, workspace=WORKSPACE), backend)
    host.start()

    assert finish(host) == 1
    assert host.fingers == {}
    assert [(a["action"], a["pointer"]) for a in touches(backend)] == [("down", 2), ("up", 2)]


# ---------------------------------------------------------------- silence
SILENT_BOT = """
from astra_bot import Bot, run


class B(Bot):
    def loop(self):
        self.device.touch("down", (0.5, 0.5), pointer=0)
        self.sleep(4)
        return False


if __name__ == "__main__":
    run(B)
"""


def test_five_seconds_of_silence_release_the_fingers(bot_folder, make_host, monkeypatch) -> None:
    monkeypatch.setattr(host_module, "SILENCE_SEC", 0.8)
    backend = FakeBackend(gradient_image(*IMAGE))
    host = make_host(bot_folder(SILENT_BOT, workspace=WORKSPACE), backend,
                     extra_env={"ASTRA_BOT_ALIVE_EVERY": "30"})   # без признаков жизни, как в SDK 1.2.0
    host.start()

    assert wait_for(lambda: touches(backend, "down"), 10), "бот не нажал"
    assert wait_for(lambda: host.fingers == {}, 10), "хост не отпустил палец молчащего бота"
    assert touches(backend, "up", 0)
    assert not host.exited.is_set()
    host.stop()
    assert finish(host) == 0


def test_a_waiting_bot_keeps_its_finger_down(bot_folder, make_host, monkeypatch) -> None:
    """Пока палец внизу, `self.sleep()` шлёт хосту признак жизни: ждать дольше 5 секунд теперь можно."""
    monkeypatch.setattr(host_module, "SILENCE_SEC", 1.2)
    backend = FakeBackend(gradient_image(*IMAGE))
    host = make_host(bot_folder(SILENT_BOT.replace("self.sleep(4)", "self.sleep(3)"), workspace=WORKSPACE),
                     backend, extra_env={"ASTRA_BOT_ALIVE_EVERY": "0.3"})
    host.start()

    assert wait_for(lambda: touches(backend, "down"), 10), "бот не нажал"
    deadline = time.monotonic() + 2.5
    while time.monotonic() < deadline:
        assert host.fingers, "палец отпустили, хотя бот подаёт признаки жизни"
        time.sleep(0.1)

    assert finish(host) == 0
    assert [(a["action"], a["pointer"]) for a in touches(backend)] == [("down", 0), ("up", 0)]


# ------------------------------------------------------------------ order
BAD_ORDER_BOT = """
from astra_bot import Bot, CallError, run


class B(Bot):
    def loop(self):
        for action in ("move", "up"):
            try:
                self.device.touch(action, (0.5, 0.5), pointer=3)
                self.log.error("%s без down прошёл", action)
            except CallError as exc:
                self.log.info("%s без down: %s", action, exc.code)
        self.device.touch("down", (0.5, 0.5), pointer=3)
        self.device.touch("down", (0.6, 0.5), pointer=3)      # повторный down — это move
        self.device.touch("up", (0.6, 0.5), pointer=3)
        return False


if __name__ == "__main__":
    run(B)
"""


def test_move_and_up_without_down_are_refused(bot_folder, make_host) -> None:
    backend = FakeBackend(gradient_image(*IMAGE))
    host = make_host(bot_folder(BAD_ORDER_BOT, workspace=WORKSPACE), backend)
    host.start()

    assert finish(host) == 0
    assert "move без down: bad_params" in log_text(host)
    assert "up без down: bad_params" in log_text(host)
    assert [(a["action"], a["pointer"]) for a in touches(backend)] == [("down", 3), ("move", 3), ("up", 3)]


# ------------------------------------------------------------- frame vs touch
class SlowFrames(FakeBackend):
    """Кадр едет целую секунду: касания из другого потока его ждать не должны."""
    name = "slow"

    def __init__(self, image: np.ndarray, seconds: float = 1.0) -> None:
        super().__init__(image)
        self.seconds = seconds
        self.frame_spans: list[tuple[float, float]] = []

    def frame(self) -> np.ndarray:
        started = time.time()
        time.sleep(self.seconds)
        image = super().frame()
        self.frame_spans.append((started, time.time()))
        return image


THREAD_BOT = """
import threading

from astra_bot import Bot, run


class B(Bot):
    def loop(self):
        taps = threading.Thread(target=self.tapping)
        taps.start()
        frame = self.device.frame()
        taps.join()
        self.log.info("кадр %dx%d", frame.width, frame.height)
        return False

    def tapping(self):
        for _ in range(3):
            self.device.tap(0.5, 0.5)


if __name__ == "__main__":
    run(B)
"""


def test_a_slow_frame_does_not_delay_touches(bot_folder, make_host) -> None:
    backend = SlowFrames(gradient_image(*IMAGE), seconds=1.0)
    host = make_host(bot_folder(THREAD_BOT, workspace=WORKSPACE), backend)
    host.start()

    assert finish(host) == 0
    assert len(backend.frame_spans) == 1
    started, ended = backend.frame_spans[0]
    taps = [a for a in backend.actions if a["kind"] == "tap"]
    assert len(taps) == 3, backend.actions
    assert all(tap["ts"] < ended for tap in taps), "касания ждали кадр"


# ------------------------------------------------------------------ limits
RATE_BOT = """
from astra_bot import Bot, CallError, run


class B(Bot):
    def loop(self):
        moved = limited = 0
        with self.device.finger(0, (0.5, 0.5)) as hand:
            for i in range(20):
                try:
                    hand.move((0.5 + i / 1000, 0.5))
                    moved += 1
                except CallError as exc:
                    limited += 1
                    self.log.info("move: %s", exc.code)
        taps = refused = 0
        for _ in range(10):
            try:
                self.device.tap(0.5, 0.5)
                taps += 1
            except CallError as exc:
                refused += 1
        self.log.info("moved=%d limited=%d taps=%d refused=%d", moved, limited, taps, refused)
        return False


if __name__ == "__main__":
    run(B)
"""


def test_moves_have_a_limit_of_their_own(bot_folder, make_host) -> None:
    backend = FakeBackend(gradient_image(*IMAGE))
    host = make_host(bot_folder(RATE_BOT, workspace=WORKSPACE), backend, input_rate=5, move_rate=60)
    host.start()

    assert finish(host) == 0
    line = next((t for t in log_text(host).splitlines() if t.startswith("moved=")), "")
    assert line, log_text(host)
    values = dict(part.split("=") for part in line.split())
    assert int(values["moved"]) == 20 and int(values["limited"]) == 0, "движения считаются отдельно от нажатий"
    assert int(values["taps"]) <= 5 and int(values["refused"]) >= 5, "нажатия упёрлись в свой предел"


# ------------------------------------------------ another app covers the game
FOCUS_BOT = """
from astra_bot import Bot, run


class B(Bot):
    def loop(self):
        with self.device.finger(0, (0.2, 0.7)) as move, self.device.finger(1, (0.8, 0.7)):
            for step in range(400):
                move.move((0.2 + step % 5 / 100, 0.7))
                self.status("бой", step=step)
                self.sleep(0.05)


if __name__ == "__main__":
    run(B)
"""


def test_the_sdk_waits_until_the_game_is_back(bot_folder, make_host) -> None:
    """A call or a notification covers the game: nothing is pressed, nothing crashes, both fingers come back after it."""
    game = "com.a.b"
    folder = bot_folder(FOCUS_BOT, game={"packages": [game]}, workspace={"version": 1})
    backend = FakeBackend(gradient_image(320, 180), foreground=game)
    host = make_host(folder, backend)
    host.start()
    assert wait_for(lambda: len(host.fingers) == 2, 15), log_text(host)
    backend.foreground_package = "com.phone.call"
    assert wait_for_log(host, "на экране не игра", 10), log_text(host)
    assert wait_for(lambda: not host.fingers, 5), "the host lifts the fingers"
    assert not host.exited.is_set()
    backend.foreground_package = game
    assert wait_for(lambda: len(host.fingers) == 2, 10), log_text(host)
    host.stop()
    assert finish(host) == 0
