"""End-to-end runs: a real bot process driven by DevHost over ABP v1 (docs/PROTOCOL.md).

Each test writes a tiny bot into tmp_path, runs it against a FakeBackend and checks what the host saw:
exit code, stop reason, log lines the bot wrote and the taps the backend recorded (in pixels).
"""
from __future__ import annotations

from pathlib import Path
import time

import cv2
import numpy as np
import pytest

from astra_bot.devhost.backends import FakeBackend
from conftest import finish, gradient_image, log_lines, log_text, paste_pattern, wait_for_log

IMAGE_SIZE = (320, 180)


def save_template(folder: Path, image: np.ndarray, name: str = "templates/t.png") -> Path:
    path = folder / name
    path.parent.mkdir(parents=True, exist_ok=True)
    ok, data = cv2.imencode(".png", image)
    assert ok
    path.write_bytes(data.tobytes())
    return path


# ------------------------------------------------------------ (a) vision
TEMPLATE_BOT = """
from astra_bot import Bot, run, vision


class B(Bot):
    def loop(self):
        frame = self.device.frame()
        hit = vision.find(frame, "templates/t.png", 0.9)
        if hit is None:
            self.log.error("template not found")
            return False
        self.log.info("hit %d,%d %dx%d score %.3f", hit.x, hit.y, hit.w, hit.h, hit.score)
        self.device.tap(hit)
        return False


if __name__ == "__main__":
    run(B)
"""


def test_bot_finds_a_template_and_taps_its_centre(bot_folder, make_host) -> None:
    image = gradient_image(*IMAGE_SIZE)
    x, y, w, h = paste_pattern(image, 200, 100, 32, 24)
    folder = bot_folder(TEMPLATE_BOT)
    save_template(folder, image[y:y + h, x:x + w].copy())

    backend = FakeBackend(image)
    host = make_host(folder, backend)
    host.start()

    assert finish(host) == 0
    assert host.stopped_reason == "finished"
    assert f"hit {x},{y} {w}x{h}" in log_text(host)
    assert len(backend.actions) == 1
    tap = backend.actions[0]
    assert tap["kind"] == "tap"
    assert tap["x"] == pytest.approx(x + w / 2, abs=1)
    assert tap["y"] == pytest.approx(y + h / 2, abs=1)


# ---------------------------------------------------------- (b) settings
SETTINGS_BOT = """
from astra_bot import Bot, run


class B(Bot):
    def on_start(self):
        self.log.info("start n=%s", self.settings["n"])

    def loop(self):
        self.sleep(0.1)

    def on_settings(self, changed):
        self.log.info("on_settings %r (now %s)", changed, self.settings["n"])


if __name__ == "__main__":
    run(B)
"""


def test_settings_change_while_the_bot_runs(bot_folder, make_host) -> None:
    folder = bot_folder(SETTINGS_BOT, settings=[
        {"key": "n", "type": "int", "label": "N", "default": 1, "min": 0, "max": 100}])
    host = make_host(folder, FakeBackend(gradient_image(*IMAGE_SIZE)), settings={"n": 3})
    host.start()

    assert host.ready.wait(25)
    assert wait_for_log(host, "start n=3"), log_text(host)
    assert host.set_settings({"n": 7}) == {"n": 7}
    assert wait_for_log(host, "on_settings {'n': 7} (now 7)"), log_text(host)

    host.stop()
    assert finish(host) == 0


# -------------------------------------------------------------- (c) stop
STOP_BOT = """
from astra_bot import Bot, run


class B(Bot):
    def on_start(self):
        self.log.info("running")

    def loop(self):
        try:
            self.sleep(0.1)
        except Exception as exc:                      # must NOT swallow Stopped (BaseException)
            self.log.error("swallowed %s", type(exc).__name__)

    def on_stop(self, reason):
        self.log.info("on_stop %s", reason)


if __name__ == "__main__":
    run(B)
"""


def test_host_stop_ends_the_run(bot_folder, make_host) -> None:
    folder = bot_folder(STOP_BOT)
    host = make_host(folder, FakeBackend(gradient_image(*IMAGE_SIZE)))
    host.start()

    assert wait_for_log(host, "running"), log_text(host)
    host.stop()

    assert finish(host) == 0
    assert host.stopped_reason == "user"
    assert "on_stop user" in log_text(host)
    assert "swallowed" not in log_text(host)


STOP_IN_ON_STOP_BOT = """
from astra_bot import Bot, run


class B(Bot):
    def on_start(self):
        self.log.info("running")

    def loop(self):
        self.sleep(0.1)

    def on_stop(self, reason):
        self.log.info("on_stop %s", reason)
        self.stop("finished")          # Stopped прямо из on_stop: конец запуска он съедать не должен


if __name__ == "__main__":
    run(B)
"""


def test_a_stop_before_the_licence_ends_the_run_at_once(bot_folder) -> None:
    """«Стоп» right after the start, before the bot has read hello: it must not wait for a licence nobody will send."""
    import json, os, subprocess, sys
    folder = bot_folder("from astra_bot import Bot, run\n\n\nclass B(Bot):\n    def loop(self):\n        raise RuntimeError\n\n\nrun(B)\n")
    bot = json.loads((folder / "astra-bot.json").read_text(encoding="utf-8"))["id"]
    words = [{"type": "stop", "reason": "user"}, {"type": "hello", "protocol": 1, "bot": {"id": bot}, "run": {"id": "r-1", "kind": "test"}, "licence": {"key": "00" * 32}}]
    started = time.monotonic()
    process = subprocess.Popen([sys.executable, "main.py"], cwd=folder, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                               env=os.environ | {"PYTHONPATH": str(Path(__file__).resolve().parents[1])})
    process.stdin.write("".join(json.dumps(w) + "\n" for w in words).encode())
    process.stdin.flush()
    try:
        assert process.wait(12) == 0
    finally:
        process.kill()
    said = [json.loads(line) for line in process.stdout.read().decode("utf-8").splitlines() if line.startswith("{")]
    assert said[-1]["type"] == "stopped" and said[-1]["reason"] == "user" and time.monotonic() - started < 10


def test_stop_called_inside_on_stop_still_ends_the_run(bot_folder, make_host) -> None:
    host = make_host(bot_folder(STOP_IN_ON_STOP_BOT), FakeBackend(gradient_image(*IMAGE_SIZE)))
    host.start()

    assert wait_for_log(host, "running"), log_text(host)
    host.stop()

    assert finish(host) == 0, log_text(host)
    assert host.stopped_reason == "user", "причина остаётся той, с которой запуск закончился"
    assert "on_stop user" in log_text(host)
    assert "Traceback" not in log_text(host)


# ------------------------------------------------------------- (d) crash
CRASH_BOT = """
from astra_bot import Bot, run


class B(Bot):
    def loop(self):
        raise RuntimeError("boom in the loop")


if __name__ == "__main__":
    run(B)
"""


def test_exception_in_loop_exits_with_an_error(bot_folder, make_host) -> None:
    folder = bot_folder(CRASH_BOT)
    host = make_host(folder, FakeBackend(gradient_image(*IMAGE_SIZE)))
    host.start()

    assert finish(host) == 1
    assert host.stopped_reason == "error:RuntimeError"
    crashes = [t for t in log_lines(host, "error") if "RuntimeError" in t]
    assert crashes, log_text(host)
    assert "Traceback" in crashes[0]
    assert "boom in the loop" in crashes[0]


BAD_MANIFEST_BOT = """
import astra_bot.bot as runtime

from astra_bot import Bot, run


def broken(folder):
    raise ValueError("манифест не разобрать")


runtime.read_manifest = broken        # как будто astra-bot.json сломан так, что проверка упала


class B(Bot):
    def loop(self):
        return False


if __name__ == "__main__":
    run(B)
"""


def test_a_manifest_that_cannot_be_read_ends_as_bad_manifest(bot_folder, make_host) -> None:
    """Сломанный манифест заканчивается как остальные ошибки старта: `stopped`/`bad_manifest`, а не traceback."""
    host = make_host(bot_folder(BAD_MANIFEST_BOT), FakeBackend(gradient_image(*IMAGE_SIZE)))
    host.start()

    assert finish(host) == 1
    assert host.stopped_reason == "bad_manifest"
    assert "манифест не разобрать" in log_text(host)


# ---------------------------------------------------------- (e) licence
def test_no_licence_exits_with_code_two(bot_folder, make_host) -> None:
    folder = bot_folder(STOP_BOT)
    host = make_host(folder, FakeBackend(gradient_image(*IMAGE_SIZE)), issue_tickets=False,
                     extra_env={"ASTRA_BOT_LICENCE_TIMEOUT": "1"})
    host.start()

    assert finish(host) == 2
    assert host.stopped_reason == "no_licence"


# -------------------------------------------------------- (f) permission
PUSH_BOT = """
from astra_bot import Bot, CallError, run


class B(Bot):
    def loop(self):
        try:
            self.device.push_file("main.py")
        except CallError as exc:
            self.log.info("push_file refused: %s", exc.code)
            return False
        self.log.error("push_file worked without the permission")
        return False


if __name__ == "__main__":
    run(B)
"""


def test_push_file_without_the_files_permission(bot_folder, make_host) -> None:
    folder = bot_folder(PUSH_BOT)
    host = make_host(folder, FakeBackend(gradient_image(*IMAGE_SIZE)))
    host.start()

    assert finish(host) == 0
    assert "push_file refused: not_permitted" in log_text(host)


# -------------------------------------------------------- (g) foreground
FOREGROUND_BOT = """
from astra_bot import Bot, CallError, run


class B(Bot):
    def loop(self):
        try:
            self.device.tap(0.5, 0.5)
        except CallError as exc:
            self.log.info("tap refused: %s", exc.code)
            return False
        self.log.error("tap worked while another app is on screen")
        return False


if __name__ == "__main__":
    run(B)
"""


def test_tap_outside_the_game_is_refused(bot_folder, make_host) -> None:
    folder = bot_folder(FOREGROUND_BOT,
                        game={"title": "Game", "packages": ["com.a.b"], "require_foreground": True})
    backend = FakeBackend(gradient_image(*IMAGE_SIZE), foreground="com.other")
    host = make_host(folder, backend)
    host.start()

    assert finish(host) == 0
    assert "tap refused: not_foreground" in log_text(host)
    assert backend.actions == []


# -------------------------------------------------------- (h) rate limit
RATE_BOT = """
from astra_bot import Bot, CallError, run


class B(Bot):
    def loop(self):
        limited = 0
        ok = 0
        for _ in range(20):
            try:
                self.device.tap(0.5, 0.5)
                ok += 1
            except CallError as exc:
                if exc.code == "rate_limited":
                    limited += 1
                else:
                    self.log.error("unexpected %s", exc.code)
        self.log.info("taps ok=%d rate_limited=%d", ok, limited)
        return False


if __name__ == "__main__":
    run(B)
"""


def test_input_rate_limit(bot_folder, make_host) -> None:
    folder = bot_folder(RATE_BOT)
    backend = FakeBackend(gradient_image(*IMAGE_SIZE))
    host = make_host(folder, backend, input_rate=5)
    host.start()

    assert finish(host) == 0
    line = next((t for t in log_lines(host) if t.startswith("taps ok=")), "")
    assert line, log_text(host)
    ok, limited = (int(part.split("=")[1]) for part in line.replace("taps ", "").split(" "))
    assert ok + limited == 20
    assert limited >= 1, "nothing was rate limited"
    assert ok <= 10, f"{ok} taps went through with input_rate=5"
    assert len(backend.actions) == ok


# ------------------------------------------------------------- (i) frame
FRAME_BOT = """
from astra_bot import Bot, run


class B(Bot):
    def loop(self):
        frame = self.device.frame()
        self.log.info("frame %dx%d sum=%d seq=%d", frame.width, frame.height, int(frame.image.sum()), frame.seq)
        return False


if __name__ == "__main__":
    run(B)
"""


def test_frame_arrives_byte_for_byte(bot_folder, make_host) -> None:
    image = gradient_image(*IMAGE_SIZE)
    paste_pattern(image, 40, 40)
    folder = bot_folder(FRAME_BOT)
    host = make_host(folder, FakeBackend(image))
    host.start()

    assert finish(host) == 0
    expected = f"frame {image.shape[1]}x{image.shape[0]} sum={int(image.sum())} seq=1"
    assert expected in log_text(host), log_text(host)


# ------------------------------------------------------------- (j) print
PRINT_BOT = """
from astra_bot import Bot, run


class B(Bot):
    def loop(self):
        print("hello from print")
        self.log.info("after print")
        return False


if __name__ == "__main__":
    run(B)
"""


def test_print_does_not_break_the_protocol(bot_folder, make_host) -> None:
    folder = bot_folder(PRINT_BOT)
    host = make_host(folder, FakeBackend(gradient_image(*IMAGE_SIZE)))
    host.start()

    assert finish(host) == 0
    assert host.stopped_reason == "finished"
    assert "after print" in log_lines(host, "info")
    assert any("hello from print" in t for t in log_lines(host, "debug")), log_text(host)
    assert not any("bad protocol line" in t for t in log_lines(host))


# ------------------------------------------------------------- (k) pause
PAUSE_BOT = """
import time

from astra_bot import Bot, run


class B(Bot):
    def on_start(self):
        self.log.info("waiting for go")

    def loop(self):
        if not self.settings["go"]:
            time.sleep(0.02)
            return
        self.log.info("tapping")
        self.device.tap(0.5, 0.5)
        self.log.info("tapped")
        return False

    def on_pause(self):
        self.log.info("on_pause")

    def on_resume(self):
        self.log.info("on_resume")


if __name__ == "__main__":
    run(B)
"""


def test_pause_blocks_input_until_resume(bot_folder, make_host) -> None:
    folder = bot_folder(PAUSE_BOT, settings=[
        {"key": "go", "type": "bool", "label": "Go", "default": False}])
    backend = FakeBackend(gradient_image(*IMAGE_SIZE))
    host = make_host(folder, backend)
    host.start()

    assert host.ready.wait(25)
    assert wait_for_log(host, "waiting for go"), log_text(host)
    host.pause()
    assert wait_for_log(host, "on_pause", 5), log_text(host)
    host.set_settings({"go": True})
    assert wait_for_log(host, "tapping", 5), log_text(host)

    time.sleep(1.0)
    assert backend.actions == [], "input went through while the user held the phone"

    resumed_at = time.time()
    host.resume()

    assert finish(host) == 0
    assert host.stopped_reason == "finished"
    assert len(backend.actions) == 1
    assert backend.actions[0]["ts"] >= resumed_at - 0.05
    assert "tapped" in log_text(host)


# ---------------------------------------------------------- (l) finished
FINISH_BOT = """
from astra_bot import Bot, run


class B(Bot):
    def loop(self):
        self.status("Готово", passes=self.counter("passes", 1))
        self.event("lap", "one pass")
        self.log.info("one pass")
        return False


if __name__ == "__main__":
    run(B)
"""


def test_loop_returning_false_finishes_the_run(bot_folder, make_host) -> None:
    folder = bot_folder(FINISH_BOT, status_fields=[{"key": "passes", "label": "Проходов"}])
    host = make_host(folder, FakeBackend(gradient_image(*IMAGE_SIZE)))
    host.start()

    assert finish(host) == 0
    assert host.stopped_reason == "finished"
    assert "one pass" in log_lines(host, "info")
    assert host.status.get("state") == "Готово"
    assert host.status.get("fields") == {"passes": 1}
    assert [e.get("kind") for e in host.events] == ["lap"]


# -------------------------------------------------------------- (m) event
EVENT_BOT = """
from pathlib import Path

import numpy as np

from astra_bot import Bot, run


class Thing:
    def __repr__(self):
        return "Thing()"


class B(Bot):
    def loop(self):
        self.event("drop", "меч", count=np.int64(3), ratio=np.float64(0.5), where=Path("a/b.png"),
                   tags={"epic"}, thing=Thing())
        self.log.info("событие ушло")
        return False


if __name__ == "__main__":
    run(B)
"""


def test_event_values_are_converted_like_status(bot_folder, make_host) -> None:
    """numpy, Path, set и свой класс в `self.event(...)` раньше роняли бота на json.dumps."""
    host = make_host(bot_folder(EVENT_BOT), FakeBackend(gradient_image(*IMAGE_SIZE)))
    host.start()

    assert finish(host) == 0, log_text(host)
    assert host.stopped_reason == "finished"
    assert "событие ушло" in log_text(host)
    assert len(host.events) == 1
    data = host.events[0]["data"]
    assert data["count"] == "3" and data["ratio"] == 0.5
    assert data["where"] == str(Path("a/b.png"))
    assert data["tags"] == "{'epic'}" and data["thing"] == "Thing()"


# ------------------------------------------------------------ (n) threads
THREADS_BOT = """
from astra_bot import Bot, run


class B(Bot):
    def on_start(self):
        self.thread(self.boom, name="падучий")
        self.waiter = self.thread(self.waiting, name="ждущий")
        self.log.info("потоки пущены")

    def boom(self):
        raise RuntimeError("поток упал")

    def waiting(self):
        while True:
            self.sleep(0.05)            # «Стоп» прилетит сюда и выйдет тихо

    def loop(self):
        self.sleep(0.1)
        self.log.info("живу дальше")


if __name__ == "__main__":
    run(B)
"""


def test_a_thread_of_the_bot_does_not_kill_the_run(bot_folder, make_host) -> None:
    host = make_host(bot_folder(THREADS_BOT), FakeBackend(gradient_image(*IMAGE_SIZE)))
    host.start()

    assert wait_for_log(host, "живу дальше"), log_text(host)
    crashes = [t for t in log_lines(host, "error") if "падучий" in t]
    assert crashes, log_text(host)
    assert "Traceback" in crashes[0] and "поток упал" in crashes[0]

    host.stop()
    assert finish(host) == 0
    assert host.stopped_reason == "user"
    assert not any("ждущий" in t for t in log_lines(host, "error")), "Stopped в потоке — не ошибка"


# ------------------------------------------------- (o) hooks in one thread
HOOK_THREAD_BOT = """
import threading
import time

from astra_bot import Bot, run


class B(Bot):
    def on_start(self):
        self.thread(self.spin, name="фоновый")
        self.log.info("готов")

    def spin(self):
        while True:
            self.sleep(0.02)            # чужой поток тоже ждёт через SDK

    def loop(self):
        time.sleep(2.0)                 # поток run() надолго уходит из service()
        self.sleep(0.01)

    def on_settings(self, changed):
        self.log.info("on_settings в потоке %s", threading.current_thread().name)


if __name__ == "__main__":
    run(B)
"""


def test_hooks_run_in_the_thread_of_loop(bot_folder, make_host) -> None:
    """Пока фоновый поток спит, настройки меняются: хук должен достаться потоку run(), а не ему."""
    folder = bot_folder(HOOK_THREAD_BOT, settings=[
        {"key": "n", "type": "int", "label": "N", "default": 1, "min": 0, "max": 100}])
    host = make_host(folder, FakeBackend(gradient_image(*IMAGE_SIZE)))
    host.start()

    assert host.ready.wait(25)
    assert wait_for_log(host, "готов"), log_text(host)
    host.set_settings({"n": 7})
    assert wait_for_log(host, "on_settings в потоке", 15), log_text(host)
    assert "on_settings в потоке MainThread" in log_text(host), log_text(host)

    host.stop()
    assert finish(host) == 0
