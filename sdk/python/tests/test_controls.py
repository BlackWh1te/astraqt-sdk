"""Клавиши и мышь: раскладка превращается в касания, ничего не остаётся нажатым, поворот всюду одинаков."""
from __future__ import annotations

import json
import time
from pathlib import Path

import pytest

from astra_bot.controls import REFERENCE_WIDTH, Controls, Keys, Layout, Mouse, read_layout
from astra_bot.device import Device
from astra_bot.errors import CallError

LAYOUT = {
    "mouseMoveMap": {"startPos": {"x": 0.6, "y": 0.5}, "speedRatioX": 2.0, "speedRatioY": 1.0},
    "keyMapNodes": [
        {"type": "KMT_STEER_WHEEL", "centerPos": {"x": 0.2, "y": 0.7}, "leftOffset": 0.1, "rightOffset": 0.1, "upOffset": 0.2, "downOffset": 0.2,
         "leftKey": "Key_A", "rightKey": "Key_D", "upKey": "Key_W", "downKey": "Key_S"},
        {"type": "KMT_CLICK", "key": "Key_Q", "pos": {"x": 0.9, "y": 0.8}, "comment": "Атака"},
        {"type": "KMT_CLICK", "key": "LeftButton", "pos": {"x": 0.85, "y": 0.6}},
        {"type": "KMT_CLICK_TWICE", "key": "Key_E", "pos": {"x": 0.1, "y": 0.3}},
        {"type": "KMT_CLICK_MULTI", "key": "Key_R", "clickNodes": [{"delay": 0, "pos": {"x": 0.3, "y": 0.3}}, {"delay": 10, "pos": {"x": 0.4, "y": 0.4}}]},
        {"type": "KMT_DRAG", "key": "Key_1", "startPos": {"x": 0.5, "y": 0.5}, "endPos": {"x": 0.7, "y": 0.5}},
        {"type": "KMT_AIM", "key": "Key_X", "pos": {"x": 0.5, "y": 0.5}},
    ],
}


class Phone:
    """Хост, который помнит пальцы: как настоящий, второго `down` и `move` без `down` не принимает."""

    def __init__(self, layout=LAYOUT, source="bot", fingers=10, size=(1600, 900)):
        self.layout, self.source, self.down, self.log, self.calls, self.limited = layout, source, {}, [], [], 0
        self.device = Device(self.call, lambda: None, lambda s: True, {"width": size[0], "height": size[1], "fingers": fingers})
        self.fingers = fingers

    def call(self, method, params, timeout=None):
        self.calls.append((method, params))
        if method == "app.layout":
            if self.layout is None:
                raise CallError("unsupported", "нет раскладки", method)
            return {"source": self.source, "layout": self.layout}
        if method == "device.touch":
            p, at = params["pointer"], (params["x"], params["y"])
            if p >= self.fingers:
                raise CallError("unsupported", "один палец", method)
            if params["action"] == "move" and self.limited:
                self.limited -= 1
                raise CallError("rate_limited", "часто", method)
            assert (p in self.down) is (params["action"] != "down"), (params, self.down)
            if params["action"] == "up":
                del self.down[p]
            else:
                self.down[p] = at
            self.log.append((params["action"], p, at))
        return {}


def controls(phone, **options):
    made = Controls(phone.call, phone.device, time.sleep, **options)
    return Keys(made), Mouse(made), made


def turned(phone):
    """Сколько всего прошёл палец обзора, без возвратов в начало."""
    x = y = 0.0
    last = {}
    for action, p, at in phone.log:
        if action == "move":
            x, y = x + at[0] - last[p][0], y + at[1] - last[p][1]
        last[p] = at
    return x, y


def test_a_key_is_a_finger_on_its_button():
    phone = Phone()
    keys, _, _ = controls(phone)
    keys.press("q", ms=5)
    assert [(a, at) for a, _, at in phone.log] == [("down", (0.9, 0.8)), ("up", (0.9, 0.8))]
    assert keys.names["Key_Q"] == "Атака" and keys.source == "bot"
    with pytest.raises(ValueError, match="нет в раскладке"):
        keys.press("Z")


def test_the_stick_goes_where_all_held_keys_point():
    phone = Phone()
    keys, _, _ = controls(phone)
    with keys.held("W"):
        assert list(phone.down.values()) == [pytest.approx((0.2, 0.5))]
        with keys.held("D"):
            assert list(phone.down.values()) == [pytest.approx((0.3, 0.5))]
        assert list(phone.down.values()) == [pytest.approx((0.2, 0.5))]
    assert phone.down == {}
    assert phone.log[0][0] == "down" and phone.log[0][2] == pytest.approx((0.2, 0.7)), "джойстик берут за середину"


def test_running_and_looking_at_the_same_time():
    phone = Phone()
    keys, mouse, _ = controls(phone)
    with keys.held("W"):
        mouse.move(100, 0, ms=30)
        assert len(phone.down) == 2, "бег и обзор — два разных пальца"
        keys.press("Q", ms=1)
        assert len(phone.down) == 2
    keys.release()
    assert phone.down == {}


@pytest.mark.parametrize("size", [(1600, 900), (1920, 1080), (2560, 1440), (800, 450)])
def test_the_same_move_is_the_same_turn_on_every_screen(size):
    phone = Phone(size=size)
    _, mouse, made = controls(phone)
    mouse.move(700, -300, ms=40)
    made.end_look()
    x, y = turned(phone)
    assert x == pytest.approx(700 / 2.0 / REFERENCE_WIDTH, abs=1e-6)
    assert y == pytest.approx(-300 / 1.0 / 1080, abs=1e-6)


def test_a_long_turn_puts_the_finger_back_and_loses_nothing():
    phone = Phone()
    _, mouse, made = controls(phone)
    mouse.move(4000, 0, ms=60)
    made.end_look()
    assert sum(a == "down" for a, _, _ in phone.log) >= 3, "палец несколько раз поставлен заново"
    assert turned(phone)[0] == pytest.approx(4000 / 2.0 / REFERENCE_WIDTH, abs=1e-6)
    assert all(0.0 <= at[0] <= 1.0 for _, _, at in phone.log)


def test_the_look_finger_waits_a_moment_and_goes_up():
    phone = Phone()
    _, mouse, made = controls(phone)
    mouse.move(50, 0, ms=10)
    mouse.move(50, 0, ms=10)
    assert sum(a == "down" for a, _, _ in phone.log) == 1, "движения подряд — один палец"
    made.pulse()
    assert len(phone.down) == 1
    made._look_used -= 1.0
    made.pulse()
    assert phone.down == {}


def test_nothing_stays_pressed_after_an_error():
    phone = Phone()
    keys, mouse, _ = controls(phone)
    with pytest.raises(RuntimeError):
        with keys.held("W", "Q"):
            mouse.down("left")
            mouse.up("left")
            raise RuntimeError("ошибка бота")
    assert phone.down == {}


def test_other_buttons_of_a_profile():
    phone = Phone()
    keys, _, _ = controls(phone)
    keys.press("E", ms=1)
    assert [a for a, _, _ in phone.log] == ["down", "up", "down", "up"]
    phone.log.clear()
    keys.press("R", ms=1)
    assert [at for a, _, at in phone.log if a == "down"] == [(0.3, 0.3), (0.4, 0.4)]
    phone.log.clear()
    keys.press("1", ms=1)
    assert phone.log[0][2] == (0.5, 0.5) and phone.log[-1][2] == pytest.approx((0.7, 0.5)) and phone.down == {}


def test_aim_and_macros_go_through_the_app_only_for_the_profile_of_the_user():
    keys, _, _ = controls(Phone())
    with pytest.raises(ValueError, match="KMT_AIM"):
        keys.press("X")
    phone = Phone(source="user")
    keys, _, _ = controls(phone)
    keys.press("X", ms=1)
    assert [p["action"] for m, p in phone.calls if m == "app.press_key"] == ["down", "up"]


def test_one_finger_devices_do_one_thing_at_a_time():
    phone = Phone(fingers=1)
    keys, mouse, _ = controls(phone)
    mouse.move(100, 0, ms=10)
    assert phone.down == {}, "единственный палец сразу свободен"
    keys.press("Q", ms=1)
    with keys.held("W"):
        with pytest.raises(CallError, match="один палец"):
            mouse.move(10, 0)
    assert phone.down == {}


def test_a_busy_host_is_asked_again():
    phone = Phone()
    _, mouse, made = controls(phone)
    phone.limited = 2
    mouse.move(100, 0, ms=20)
    made.end_look()
    assert turned(phone)[0] == pytest.approx(100 / 2.0 / REFERENCE_WIDTH, abs=1e-6)


def test_without_the_permission_or_a_layout_it_says_why():
    phone = Phone(layout=None)
    keys, _, _ = controls(phone)
    with pytest.raises(CallError, match="нет раскладки"):
        keys.press("Q")
    with pytest.raises(ValueError, match="нет обзора мышью"):
        controls(Phone(layout={"keyMapNodes": LAYOUT["keyMapNodes"]}))[1].move(1, 1)


def test_an_older_app_still_gets_the_layout_of_the_bot(tmp_path: Path):
    (tmp_path / "layout.json").write_text(json.dumps(LAYOUT), "utf-8")
    phone = Phone()
    real = phone.call

    def old(method, params, timeout=None):
        if method == "app.layout":
            raise CallError("unknown_method", method, method)
        return real(method, params)

    made = Controls(old, phone.device, time.sleep, own_layout=tmp_path / "layout.json")
    Keys(made).press("Q", ms=1)
    assert phone.log[0][2] == (0.9, 0.8)


def test_a_broken_layout_names_the_button(tmp_path: Path):
    layout = Layout({"keyMapNodes": [{"type": "KMT_CLICK", "key": "Key_Q", "pos": {"x": 5, "y": 0}}, {"key": "Key_W"}, "x"], "mouseMoveMap": {"startPos": {"x": 0.5, "y": 0.5}}})
    assert len(layout.problems) == 4 and layout.keys == {} and layout.look is None
    bad = tmp_path / "x.json"
    bad.write_text("[]", "utf-8")
    with pytest.raises(ValueError, match="keyMapNodes"):
        read_layout(bad)


# ------------------------------------------------------------------ с настоящим процессом бота
EXAMPLE = Path(__file__).resolve().parents[3] / "examples/keys-demo"


def play(make_host, folder: Path, **settings):
    from astra_bot.devhost.demo import DemoBackend
    backend = DemoBackend(folder / "demo/scene.json", size=(1600, 900), package="com.astra.demo.field")
    host = make_host(folder, backend, settings=settings)
    host.start()
    return host, backend, host.wait(60)


def test_the_example_plays_with_keys_and_the_mouse(make_host):
    host, backend, code = play(make_host, EXAMPLE, rounds=2)
    assert (code, host.stopped_reason) == (0, "finished"), [e.text for e in host.logs][-5:]
    assert backend.fingers == {}, "после бота ничего не нажато"
    touches = [c for c in backend.actions if c.get("kind") == "touch"]
    assert {c["pointer"] for c in touches if c["action"] == "down"} >= {8, 9}, "бег и обзор — два пальца"


def test_without_the_permission_the_host_refuses(make_host, tmp_path: Path):
    import shutil
    folder = tmp_path / "bot"
    shutil.copytree(EXAMPLE, folder, ignore=shutil.ignore_patterns("__pycache__", ".data"))
    data = json.loads((folder / "astra-bot.json").read_text("utf-8"))
    data["permissions"] = []
    del data["layout"]
    (folder / "astra-bot.json").write_text(json.dumps(data), "utf-8")
    host, _, code = play(make_host, folder)
    assert code != 0 and host.stopped_reason == "call_failed:not_permitted"


@pytest.mark.parametrize("change, words", [
    ({"layout": "../layout.json"}, "внутри папки"), ({"layout": "no.json"}, "нет файла"), ({"permissions": []}, "app.profile"), ({"layout": 5}, "путь к файлу"),
    ({"layout": "main.py"}, "main.py")])
def test_the_manifest_checks_the_layout(tmp_path: Path, change, words):
    import shutil
    from astra_bot.manifest import read
    folder = tmp_path / "bot"
    shutil.copytree(EXAMPLE, folder, ignore=shutil.ignore_patterns("__pycache__", ".data"))
    data = {**json.loads((folder / "astra-bot.json").read_text("utf-8")), **change}
    (folder / "astra-bot.json").write_text(json.dumps(data), "utf-8")
    _, problems, _ = read(folder)
    assert any(words in p for p in problems), problems


def test_the_layout_goes_into_the_package():
    from astra_bot.manifest import read
    from astra_bot.package import referenced_files
    manifest, problems, warnings = read(EXAMPLE)
    assert problems == [] and warnings == [] and manifest.layout == "layout.json"
    assert "layout.json" in referenced_files(manifest)
