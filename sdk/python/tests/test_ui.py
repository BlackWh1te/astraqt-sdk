"""Developer panels: the builder and its checks (astra_bot.ui), the dev host side and a real run with events."""
from __future__ import annotations

import logging
from typing import Any

import pytest

from astra_bot.devhost.backends import FakeBackend, HostError
from astra_bot.errors import CallError
from astra_bot.manifest import PERMISSIONS, validate
from astra_bot.ui import MAX_LOG_LINE, MAX_PANELS, MAX_WIDGETS, Panel, Ui, UiEvent
from conftest import base_manifest, finish, gradient_image, log_lines, log_text, wait_for, wait_for_log

IMAGE_SIZE = (320, 180)


class FakeHost:
    """A `call` function for `app.ui`: remembers every call and answers like a host would."""

    def __init__(self, values: dict[str, Any] | None = None) -> None:
        self.calls: list[dict[str, Any]] = []
        self.values = values or {}
        self.error: str | None = None  # the code of the next (single) failure

    def __call__(self, method: str, params: dict[str, Any] | None = None, timeout: float = 15.0) -> Any:
        assert method == "app.ui", method
        self.calls.append(dict(params or {}))
        if self.error is not None:
            code, self.error = self.error, None
            raise CallError(code, "", method)
        return {"values": dict(self.values)} if (params or {}).get("op") == "show" else {}

    @property
    def sets(self) -> list[dict[str, Any]]:
        return [c["values"] for c in self.calls if c.get("op") == "set"]


def demo(ui: Ui) -> Panel:
    """The panel from docs/PROTOCOL.md, built with every widget type."""
    return (ui.panel("main", "Кликер")
            .text("state", "Жду")
            .toggle("farm", "Фарм", True)
            .slider("speed", "Скорость", 0.5, min=0, max=1, step=0.05)
            .number("count", "Кругов", 5, min=0, max=100, step=1)
            .input("name", "Имя", "", max_length=64)
            .choice("mode", "Режим", "a", [("a", "А"), ("b", "Б")])
            .button("reset", "Сбросить")
            .progress("done", "Готово", 0.3)
            .separator()
            .log("log", 6)
            .table("stats", [("Монет", "12"), ("Кругов", "3")]))


# ------------------------------------------------------------------ builder
def test_panel_to_dict_is_the_protocol_object() -> None:
    panel = demo(Ui())
    assert panel.to_dict() == {
        "id": "main", "title": "Кликер", "x": 0.02, "y": 0.05, "width": 280,
        "widgets": [
            {"type": "text", "id": "state", "text": "Жду"},
            {"type": "toggle", "id": "farm", "label": "Фарм", "value": True},
            {"type": "slider", "id": "speed", "label": "Скорость", "value": 0.5, "min": 0.0, "max": 1.0,
             "step": 0.05},
            {"type": "number", "id": "count", "label": "Кругов", "value": 5, "min": 0.0, "max": 100.0, "step": 1.0},
            {"type": "input", "id": "name", "label": "Имя", "value": "", "max_length": 64},
            {"type": "choice", "id": "mode", "label": "Режим", "value": "a",
             "options": [{"value": "a", "label": "А"}, {"value": "b", "label": "Б"}]},
            {"type": "button", "id": "reset", "label": "Сбросить"},
            {"type": "progress", "id": "done", "label": "Готово", "value": 0.3},
            {"type": "separator"},
            {"type": "log", "id": "log", "lines": 6},
            {"type": "table", "id": "stats", "rows": [["Монет", "12"], ["Кругов", "3"]]},
        ]}


def test_to_dict_is_a_copy() -> None:
    panel = demo(Ui())
    panel.to_dict()["widgets"][0]["text"] = "испорчено"
    panel.to_dict()["widgets"][-1]["rows"][0][0] = "испорчено"
    assert panel.to_dict()["widgets"][0]["text"] == "Жду"
    assert panel.to_dict()["widgets"][-1]["rows"][0] == ["Монет", "12"]


def test_panel_properties_and_values() -> None:
    panel = demo(Ui())
    assert (panel.id, panel.title, panel.shown) == ("main", "Кликер", False)
    assert panel["farm"] is True and panel.value("speed") == 0.5 and panel["count"] == 5
    assert isinstance(panel["count"], int), "whole min/max/step keep the number whole"
    with pytest.raises(KeyError):
        panel.value("state")  # a text line holds no value
    with pytest.raises(KeyError):
        panel.value("нет такого")


def test_options_accept_strings_pairs_and_objects() -> None:
    panel = (Ui().panel("p", "П")
             .choice("a", "A", "x", ["x", "y"])
             .choice("b", "B", "x", [{"value": "x", "label": "Икс"}]))
    assert panel.to_dict()["widgets"][0]["options"] == [{"value": "x", "label": "x"}, {"value": "y", "label": "y"}]
    assert panel.to_dict()["widgets"][1]["options"] == [{"value": "x", "label": "Икс"}]


def test_table_takes_a_dict() -> None:
    panel = Ui().panel("p", "П").table("stats", {"Монет": 12})
    assert panel.to_dict()["widgets"][0]["rows"] == [["Монет", "12"]]


def test_values_are_clamped_into_min_max() -> None:
    panel = (Ui().panel("p", "П")
             .slider("s", "S", 9.0, min=0, max=1)
             .number("n", "N", -5, min=0, max=10)
             .progress("d", "D", 2.0))
    assert panel["s"] == 1.0 and panel["n"] == 0 and panel["d"] == 1.0


# ------------------------------------------------------------------- checks
@pytest.mark.parametrize("build", [
    lambda ui: ui.panel("плохой id", "П"),
    lambda ui: ui.panel("p" * 33, "П"),
    lambda ui: ui.panel("p", "т" * 201),
    lambda ui: ui.panel("p", "П", x=1.5),
    lambda ui: ui.panel("p", "П", y=-0.1),
    lambda ui: ui.panel("p", "П", width=50),
    lambda ui: ui.panel("p", "П", width=1000),
    lambda ui: ui.panel("p", "П").text("плохой id"),
    lambda ui: ui.panel("p", "П").text("t", "т" * 201),
    lambda ui: ui.panel("p", "П").toggle("t", "T").toggle("t", "T"),
    lambda ui: ui.panel("p", "П").slider("s", "S", 0.5, min=1, max=0),
    lambda ui: ui.panel("p", "П").slider("s", "S", 0.5, min=0, max=1, step=0),
    lambda ui: ui.panel("p", "П").number("n", "N", 1, min=5, max=5),
    lambda ui: ui.panel("p", "П").number("n", "N", "не число", min=0, max=10),
    lambda ui: ui.panel("p", "П").input("i", "I", max_length=0),
    lambda ui: ui.panel("p", "П").input("i", "I", max_length=201),
    lambda ui: ui.panel("p", "П").choice("c", "C", "z", ["a", "b"]),
    lambda ui: ui.panel("p", "П").choice("c", "C", "a", []),
    lambda ui: ui.panel("p", "П").choice("c", "C", "a", ["a", "a"]),
    lambda ui: ui.panel("p", "П").choice("c", "C", "a", [f"o{i}" for i in range(33)]),
    lambda ui: ui.panel("p", "П").log("l", 0),
    lambda ui: ui.panel("p", "П").log("l", 21),
    lambda ui: ui.panel("p", "П").table("t", [("a", "b", "c")]),
    lambda ui: ui.panel("p", "П").table("t", [(i, i) for i in range(33)]),
])
def test_every_mistake_raises_a_bilingual_value_error(build: Any) -> None:
    with pytest.raises(ValueError) as exc:
        build(Ui())
    assert " / " in str(exc.value), "the message must be Russian / English"


def test_a_panel_takes_no_more_than_64_widgets() -> None:
    panel = Ui().panel("p", "П")
    for i in range(MAX_WIDGETS):
        panel.separator()
    with pytest.raises(ValueError, match="64"):
        panel.separator()
    assert len(panel.to_dict()["widgets"]) == MAX_WIDGETS


def test_separators_need_no_id() -> None:
    panel = Ui().panel("p", "П").separator().separator()
    assert [w["type"] for w in panel.to_dict()["widgets"]] == ["separator", "separator"]


def test_set_refuses_an_unknown_widget_and_a_bad_value() -> None:
    panel = demo(Ui())
    with pytest.raises(KeyError):
        panel.set("нет такого", 1)
    with pytest.raises(ValueError, match=" / "):
        panel.set("mode", "z")
    with pytest.raises(ValueError, match=" / "):
        panel.set("speed", "не число")
    with pytest.raises(ValueError, match=" / "):
        panel.append("state", "это не журнал")


# ---------------------------------------------------------------------- Ui
def test_panel_with_the_same_id_comes_back() -> None:
    ui = Ui()
    first = ui.panel("main", "Кликер").toggle("farm", "Фарм")
    again = ui.panel("main", "Другое имя")
    assert again is first
    assert again.title == "Кликер" and list(ui.panels) == ["main"]


def test_a_bot_gets_no_more_than_four_panels() -> None:
    ui = Ui()
    for i in range(MAX_PANELS):
        ui.panel(f"p{i}", "П")
    with pytest.raises(ValueError, match="4"):
        ui.panel("p4", "П")
    assert len(ui.panels) == MAX_PANELS
    with pytest.raises(TypeError):
        ui.panels["p9"] = None  # type: ignore[index]


def test_ui_value_and_close_all() -> None:
    host = FakeHost()
    ui = Ui(host)
    panel = demo(ui)
    assert panel.show() is True
    assert ui.value("main", "farm") is True
    with pytest.raises(KeyError):
        ui.value("нет", "farm")
    ui.close_all()
    assert host.calls[-1] == {"op": "close"}
    assert panel.shown is False


# --------------------------------------------------------------- _dispatch
def test_dispatch_applies_the_event_to_the_panel() -> None:
    ui = Ui()
    panel = demo(ui)
    event = ui._dispatch({"type": "ui", "panel": "main", "id": "speed", "event": "change", "value": 0.75})
    assert event == UiEvent(panel="main", id="speed", event="change", value=0.75)
    assert panel["speed"] == 0.75 and ui.value("main", "speed") == 0.75

    assert ui._dispatch({"panel": "main", "id": "farm", "event": "change", "value": False}).value is False
    assert ui._dispatch({"panel": "main", "id": "mode", "event": "change", "value": "b"}).value == "b"
    assert ui._dispatch({"panel": "main", "id": "count", "event": "change", "value": 7.4}).value == 7
    click = ui._dispatch({"panel": "main", "id": "reset", "event": "click"})
    assert click == UiEvent(panel="main", id="reset", event="click", value=None)


def test_dispatch_ignores_what_it_does_not_know() -> None:
    ui = Ui()
    demo(ui)
    assert ui._dispatch({"panel": "нет", "id": "speed", "event": "change", "value": 1}) is None
    assert ui._dispatch({"panel": "main", "id": "нет", "event": "change", "value": 1}) is None
    assert ui._dispatch({"panel": "main", "id": "mode", "event": "change", "value": "нет"}).value == "a"
    assert ui.value("main", "mode") == "a", "a value outside the options changes nothing"


# ------------------------------------------------------------- host calls
def test_show_sends_the_panel_and_takes_the_values_back() -> None:
    host = FakeHost({"farm": False, "speed": 0.9, "нет такого": 1})
    ui = Ui(host)
    panel = demo(ui)
    sent = panel.to_dict()
    assert panel.show() is True and panel.shown is True
    assert host.calls == [{"op": "show", "panel": sent}]
    assert panel["farm"] is False and panel["speed"] == 0.9, "the host keeps what the user changed"
    assert panel.to_dict()["widgets"][1]["value"] is False, "the panel object carries the new value too"


def test_set_and_append_go_to_the_host() -> None:
    host = FakeHost()
    panel = demo(Ui(host))
    panel.show()
    panel.set("state", "Бегу")
    panel.update(speed=0.25, count=3)
    panel.append("log", "шаг 1")
    panel.set("stats", [("Монет", 12)])
    assert host.sets == [{"state": "Бегу"}, {"speed": 0.25, "count": 3}, {"log": "шаг 1"},
                         {"stats": [["Монет", "12"]]}]
    assert panel["speed"] == 0.25 and panel["count"] == 3
    assert panel.to_dict()["widgets"][0]["text"] == "Бегу"
    assert panel.to_dict()["widgets"][-1]["rows"] == [["Монет", "12"]]


def test_a_long_log_line_is_cut() -> None:
    host = FakeHost()
    panel = demo(Ui(host))
    panel.show()
    panel.append("log", "я" * 1000)
    assert len(host.sets[0]["log"]) == MAX_LOG_LINE


def test_a_huge_log_batch_sends_only_the_last_lines() -> None:
    """Astra Qt refuses more than 200 lines per call: the SDK must not let a chatty bot crash on that."""
    host = FakeHost()
    panel = demo(Ui(host))
    panel.show()
    panel.set("log", [f"шаг {n}" for n in range(5000)])
    assert len(host.sets[0]["log"]) == 200
    assert host.sets[0]["log"][-1] == "шаг 4999"


def test_rate_limited_values_are_kept_for_the_next_call() -> None:
    host = FakeHost()
    panel = demo(Ui(host))
    panel.show()
    host.error = "rate_limited"
    panel.set("state", "первое")
    assert host.sets == [{"state": "первое"}]
    panel.set("speed", 0.4)
    assert host.sets[-1] == {"state": "первое", "speed": 0.4}, "the value that was refused comes along"
    host.error = "rate_limited"
    panel.append("log", "раз")
    panel.append("log", "два")
    assert host.sets[-1] == {"log": ["раз", "два"]}, "log lines pile up instead of replacing each other"
    panel.flush()
    assert len(host.sets) == 4, "flush has nothing left to send"


def test_another_error_from_set_reaches_the_bot() -> None:
    host = FakeHost()
    panel = demo(Ui(host))
    panel.show()
    host.error = "internal"
    with pytest.raises(CallError):
        panel.set("state", "Бегу")


def test_close_tells_the_host_once() -> None:
    host = FakeHost()
    panel = demo(Ui(host))
    panel.show()
    panel.close()
    assert host.calls[-1] == {"op": "close", "panel": "main"}
    panel.close()
    assert len([c for c in host.calls if c.get("op") == "close"]) == 1


@pytest.mark.parametrize("code", ["unknown_method", "unsupported", "not_permitted"])
def test_a_host_without_panels_leaves_the_bot_running(code: str, caplog: pytest.LogCaptureFixture) -> None:
    host = FakeHost()
    host.error = code
    panel = demo(Ui(host))
    with caplog.at_level(logging.WARNING, logger="astra_bot"):
        assert panel.show() is False
        assert panel.show() is False
    warnings = [r for r in caplog.records if r.name == "astra_bot"]
    assert len(warnings) == 1, "exactly one warning, even after a second show()"
    assert " / " in warnings[0].getMessage()
    panel.set("state", "Бегу")
    panel.append("log", "шаг")
    assert panel["farm"] is True and panel.shown is False
    assert [c["op"] for c in host.calls] == ["show"], "nothing else is sent to a host without panels"


def test_without_a_host_the_panel_works_locally(caplog: pytest.LogCaptureFixture) -> None:
    panel = demo(Ui())
    with caplog.at_level(logging.WARNING, logger="astra_bot"):
        assert panel.show() is False
    panel.set("speed", 0.8)
    assert panel["speed"] == 0.8


# ------------------------------------------------------------------ manifest
def test_the_manifest_knows_the_app_ui_permission() -> None:
    assert "app.ui" in PERMISSIONS and "панел" in PERMISSIONS["app.ui"]
    manifest, problems, _ = validate(base_manifest("test.ui", permissions=["app.ui"]))
    assert problems == [] and manifest is not None
    assert manifest.permissions == ["app.ui"]


# ------------------------------------------------------------------- dev host
PANEL_BOT = """
from astra_bot import Bot, run


class B(Bot):
    def on_start(self):
        self.panel = (self.ui.panel("main", "Кликер", x=0.02, y=0.05, width=280)
                      .text("state", "Жду")
                      .toggle("farm", "Фарм", True)
                      .slider("speed", "Скорость", 0.5, min=0.0, max=1.0, step=0.05)
                      .button("reset", "Сбросить")
                      .log("log", 6))
        self.log.info("show=%s", self.panel.show())

    def loop(self):
        self.sleep(0.05)

    def on_ui(self, event):
        self.log.info("on_ui %s/%s %s=%r speed=%r", event.panel, event.id, event.event, event.value,
                      self.ui.value("main", "speed"))
        if event.id == "reset":
            self.panel.set("state", "Сброшено")
            self.panel.append("log", "сброс")

    def on_stop(self, reason):
        self.ui.close_all()


if __name__ == "__main__":
    run(B)
"""


def test_a_bot_shows_a_panel_and_gets_the_events(bot_folder: Any, make_host: Any) -> None:
    folder = bot_folder(PANEL_BOT, permissions=["app.ui"])
    host = make_host(folder, FakeBackend(gradient_image(*IMAGE_SIZE)))
    host.start()

    assert wait_for_log(host, "show=True"), log_text(host)
    assert "[панель] main: показана, 5 элементов" in log_text(host)
    assert host.ui_panels["main"]["title"] == "Кликер"
    assert host.ui_panels["main"]["width"] == 280

    host.ui_event("main", "speed", "change", 0.75)
    assert wait_for_log(host, "on_ui main/speed change=0.75 speed=0.75"), log_text(host)
    assert host.ui_panels["main"]["widgets"][2]["value"] == 0.75

    host.ui_event("main", "reset", "click")
    assert wait_for_log(host, "on_ui main/reset click=None speed=0.75"), log_text(host)
    assert wait_for(lambda: host.ui_logs.get("main.log") == ["сброс"]), host.ui_logs
    state = next(w for w in host.ui_panels["main"]["widgets"] if w["id"] == "state")
    assert state["text"] == "Сброшено"

    host.stop()
    assert finish(host) == 0
    assert host.ui_panels == {}


NO_PERMISSION_BOT = """
from astra_bot import Bot, run


class B(Bot):
    def loop(self):
        panel = self.ui.panel("main", "Кликер").toggle("farm", "Фарм", True).text("state", "Жду")
        self.log.info("show=%s shown=%s", panel.show(), panel.shown)
        panel.set("state", "местная")
        self.log.info("farm=%s", panel["farm"])
        return False


if __name__ == "__main__":
    run(B)
"""


def test_a_bot_without_the_permission_keeps_working(bot_folder: Any, make_host: Any) -> None:
    folder = bot_folder(NO_PERMISSION_BOT)
    host = make_host(folder, FakeBackend(gradient_image(*IMAGE_SIZE)))
    host.start()

    assert finish(host) == 0
    assert host.stopped_reason == "finished"
    assert "show=False shown=False" in log_text(host)
    assert "farm=True" in log_text(host)
    assert any(" / " in line for line in log_lines(host, "warn")), log_text(host)
    assert host.ui_panels == {}


FOUR_PANELS_BOT = """
from astra_bot import Bot, run


class B(Bot):
    def loop(self):
        for i in range(4):
            self.log.info("p%d show=%s", i, self.ui.panel("p%d" % i, "Панель %d" % i).show())
        try:
            self.ui.panel("p4", "Пятая")
        except ValueError as exc:
            self.log.info("пятая панель: %s", exc)
        self.log.info("panels=%d", len(self.ui.panels))
        return False


if __name__ == "__main__":
    run(B)
"""


def test_four_panels_are_shown_and_the_fifth_is_refused(bot_folder: Any, make_host: Any) -> None:
    folder = bot_folder(FOUR_PANELS_BOT, permissions=["app.ui"])
    host = make_host(folder, FakeBackend(gradient_image(*IMAGE_SIZE)))
    host.start()

    assert finish(host) == 0
    assert "panels=4" in log_text(host)
    assert any("пятая панель:" in line and " / " in line for line in log_lines(host)), log_text(host)
    assert sorted(host.ui_panels) == ["p0", "p1", "p2", "p3"]


def test_the_dev_host_checks_the_call_itself(bot_folder: Any, make_host: Any) -> None:
    folder = bot_folder(NO_PERMISSION_BOT, permissions=["app.ui"])
    host = make_host(folder, FakeBackend(gradient_image(*IMAGE_SIZE)))
    for i in range(4):
        assert host._ui_call({"op": "show", "panel": {"id": f"p{i}", "title": "П", "widgets": []}}) == {"values": {}}
    for params in ({"op": "show", "panel": {"id": "p4", "title": "П", "widgets": []}},
                   {"op": "show", "panel": "не объект"},
                   {"op": "танцевать"},
                   {"op": "set", "panel": "нет", "values": {}},
                   {"op": "set", "panel": "p0", "values": "не объект"}):
        with pytest.raises(HostError) as exc:
            host._ui_call(params)
        assert exc.value.code == "bad_params", params

    host._ui_call({"op": "close", "panel": "p0"})
    assert sorted(host.ui_panels) == ["p1", "p2", "p3"]
    host._ui_call({"op": "close"})
    assert host.ui_panels == {}

    host._ui_call({"op": "show", "panel": {"id": "l", "title": "П", "widgets": [{"type": "log", "id": "log"}]}})
    host._ui_call({"op": "set", "panel": "l", "values": {"log": ["a"] * 200}})
    with pytest.raises(HostError) as exc:
        host._ui_call({"op": "set", "panel": "l", "values": {"log": ["a"] * 201}})
    assert exc.value.code == "bad_params"


def test_the_dev_host_refuses_app_ui_without_the_permission(bot_folder: Any, make_host: Any) -> None:
    host = make_host(bot_folder(NO_PERMISSION_BOT), FakeBackend(gradient_image(*IMAGE_SIZE)))
    with pytest.raises(HostError) as exc:
        host._ui_call({"op": "show", "panel": {"id": "main", "title": "П", "widgets": []}})
    assert exc.value.code == "not_permitted"
