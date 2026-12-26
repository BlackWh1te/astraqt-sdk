"""Developer panels of a bot inside Astra Qt (`self.ui`) — see docs/dev/09-ui.md.

The bot describes a small control panel; the host draws it (Dear ImGui) and sends back what the user touched.
No bot code runs inside the host: a panel is a fixed set of widgets and a few values.

    class MyBot(Bot):
        def on_start(self):
            self.panel = (self.ui.panel("main", "Кликер")
                          .text("state", "Жду")
                          .toggle("farm", "Фарм", True)
                          .slider("speed", "Пауза, с", 1.0, min=0.2, max=5.0, step=0.1)
                          .button("reset", "Сбросить")
                          .log("log", 6))
            self.panel.show()

        def loop(self):
            if self.panel["farm"]:
                self.panel.append("log", "шаг")
            self.sleep(self.panel["speed"])

        def on_ui(self, event):
            self.log.info("панель %s: %s %s = %r", event.panel, event.id, event.event, event.value)

Needs the `app.ui` permission. A host that cannot draw panels (an older Astra Qt) answers `unknown_method`,
`unsupported` or `not_permitted`: `show()` warns once, returns False and the panel goes on working inside the
bot, so the same code runs everywhere.
"""
from __future__ import annotations

from dataclasses import dataclass
import logging
import re
from types import MappingProxyType
from typing import Any, Callable, Mapping, Sequence

from .errors import CallError

_log = logging.getLogger("astra_bot")

MAX_PANELS = 4
MAX_WIDGETS = 64
MAX_TEXT = 200
MIN_WIDTH = 120
MAX_WIDTH = 600
DEFAULT_WIDTH = 280
MAX_LOG_LINES = 20
MAX_LOG_LINE = 300
MAX_LOG_BATCH = 200  # the host refuses more lines than that in one call
MAX_OPTIONS = 32
MAX_ROWS = 32
MAX_INPUT_LENGTH = 200
ID_RE = re.compile(r"^[A-Za-z0-9_.-]{1,32}$")
#: widget types that hold a value the user can change (`panel.value(id)`)
VALUE_TYPES = ("toggle", "slider", "number", "input", "choice", "progress")
#: answers that mean «this host draws no panels»: the panel then lives only inside the bot
NO_PANELS = ("unknown_method", "unsupported", "not_permitted")


@dataclass(frozen=True)
class UiEvent:
    """The user touched a widget: `event` is "change" (value widgets) or "click" (a button, `value` is None)."""

    panel: str
    id: str
    event: str
    value: Any = None


# --------------------------------------------------------------------- checks
def _bad(ru: str, en: str) -> ValueError:
    """Every panel error is bilingual: «русский текст / English text»."""
    return ValueError(f"{ru} / {en}")


def _ident(value: Any, ru: str, en: str) -> str:
    text = str(value)
    if not ID_RE.match(text):
        raise _bad(f"{ru} «{text}»: латиница, цифры, точка, дефис и _, от 1 до 32 символов",
                   f"{en} \"{text}\": letters, digits, dot, dash and _, 1 to 32 characters")
    return text


def _text(value: Any, ru: str, en: str) -> str:
    text = "" if value is None else str(value)
    if len(text) > MAX_TEXT:
        raise _bad(f"{ru}: не длиннее {MAX_TEXT} символов", f"{en}: no longer than {MAX_TEXT} characters")
    return text


def _number(value: Any, ru: str, en: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise _bad(f"{ru}: нужно число", f"{en}: a number is required")
    return float(value)


def _clamp(value: float, low: float, high: float) -> float:
    return low if value < low else high if value > high else value


def _options(options: Any) -> list[dict[str, str]]:
    """[(value, label)] / ["a", "b"] / [{"value": .., "label": ..}] -> the protocol list of options."""
    if isinstance(options, (str, bytes)) or not isinstance(options, (list, tuple)):
        raise _bad("«options»: список вариантов", "\"options\": a list of choices")
    items: list[dict[str, str]] = []
    seen: set[str] = set()
    for option in options:
        if isinstance(option, Mapping) and "value" in option:
            value, label = option["value"], option.get("label", option["value"])
        elif isinstance(option, (list, tuple)) and len(option) == 2:
            value, label = option
        elif isinstance(option, str):
            value = label = option
        else:
            raise _bad(f"вариант {option!r}: строка, пара (значение, подпись) или {{\"value\", \"label\"}}",
                       f"option {option!r}: a string, a (value, label) pair or {{\"value\", \"label\"}}")
        text = str(value)
        if text in seen:
            raise _bad(f"вариант «{text}» повторяется", f"option \"{text}\" is listed twice")
        seen.add(text)
        items.append({"value": text, "label": _text(label, "подпись варианта", "the label of an option")})
    if not items:
        raise _bad("«options»: нужен хотя бы один вариант", "\"options\": at least one choice is required")
    if len(items) > MAX_OPTIONS:
        raise _bad(f"не больше {MAX_OPTIONS} вариантов", f"no more than {MAX_OPTIONS} options")
    return items


def _rows(rows: Any) -> list[list[str]]:
    """{"Монет": 12} or [("Монет", 12)] -> [["Монет", "12"]] (the protocol table)."""
    pairs = list(rows.items()) if isinstance(rows, Mapping) else list(rows or ())
    if len(pairs) > MAX_ROWS:
        raise _bad(f"в таблице не больше {MAX_ROWS} строк", f"a table takes no more than {MAX_ROWS} rows")
    out: list[list[str]] = []
    for row in pairs:
        if not isinstance(row, (list, tuple)) or len(row) != 2:
            raise _bad(f"строка таблицы {row!r}: пара (ключ, значение)",
                       f"table row {row!r}: a (key, value) pair")
        out.append([_text(row[0], "ключ строки таблицы", "the key of a table row"),
                    _text(row[1], "значение строки таблицы", "the value of a table row")])
    return out


class Panel:
    """One panel of the bot: build it with `Ui.panel(...)` and the builder methods, then call `show()`."""

    def __init__(self, ui: "Ui", panel_id: str, title: str, *, x: float, y: float, width: int) -> None:
        self._ui = ui
        self._id = panel_id
        self._title = title
        self._x = x
        self._y = y
        self._width = width
        self._widgets: list[dict[str, Any]] = []
        self._index: dict[str, dict[str, Any]] = {}
        self._values: dict[str, Any] = {}
        self._pending: dict[str, Any] = {}
        self._shown = False
        self._local = False

    # ------------------------------------------------------------ properties
    @property
    def id(self) -> str:
        return self._id

    @property
    def title(self) -> str:
        return self._title

    @property
    def shown(self) -> bool:
        """True when the host drew this panel (False on a host without panels — the panel still works)."""
        return self._shown

    # --------------------------------------------------------------- builder
    def _add(self, widget: dict[str, Any]) -> "Panel":
        if len(self._widgets) >= MAX_WIDGETS:
            raise _bad(f"в панели «{self._id}» не больше {MAX_WIDGETS} элементов",
                       f"panel \"{self._id}\" takes no more than {MAX_WIDGETS} widgets")
        widget_id = widget.get("id")
        if widget_id is not None:
            if widget_id in self._index:
                raise _bad(f"элемент «{widget_id}» в панели «{self._id}» уже есть",
                           f"widget \"{widget_id}\" is already in panel \"{self._id}\"")
            self._index[widget_id] = widget
            if widget["type"] in VALUE_TYPES:
                self._values[widget_id] = widget["value"]
        self._widgets.append(widget)
        return self

    def text(self, id: str, text: str = "") -> "Panel":
        """A line of text the bot updates with `set(id, "...")`."""
        return self._add({"type": "text", "id": _ident(id, "id элемента", "widget id"),
                          "text": _text(text, "«text»", "\"text\"")})

    def toggle(self, id: str, label: str, value: bool = False) -> "Panel":
        """A switch: `panel["farm"]` gives True or False."""
        return self._add({"type": "toggle", "id": _ident(id, "id элемента", "widget id"),
                          "label": _text(label, "«label»", "\"label\""), "value": bool(value)})

    def slider(self, id: str, label: str, value: float, *, min: float, max: float,
               step: float | None = None) -> "Panel":
        """A slider between `min` and `max` (the value is clamped into that range)."""
        low, high = _number(min, "«min»", "\"min\""), _number(max, "«max»", "\"max\"")
        if low >= high:
            raise _bad("«min» должно быть меньше «max»", "\"min\" must be less than \"max\"")
        widget: dict[str, Any] = {"type": "slider", "id": _ident(id, "id элемента", "widget id"),
                                  "label": _text(label, "«label»", "\"label\""),
                                  "value": _clamp(_number(value, "«value»", "\"value\""), low, high),
                                  "min": low, "max": high}
        if step is not None:
            size = _number(step, "«step»", "\"step\"")
            if size <= 0:
                raise _bad("«step» должно быть больше нуля", "\"step\" must be greater than zero")
            widget["step"] = size
        return self._add(widget)

    def number(self, id: str, label: str, value: float, *, min: float, max: float, step: float = 1) -> "Panel":
        """A number box: whole `min`, `max` and `step` keep the value whole as well."""
        low, high = _number(min, "«min»", "\"min\""), _number(max, "«max»", "\"max\"")
        if low >= high:
            raise _bad("«min» должно быть меньше «max»", "\"min\" must be less than \"max\"")
        size = _number(step, "«step»", "\"step\"")
        if size <= 0:
            raise _bad("«step» должно быть больше нуля", "\"step\" must be greater than zero")
        number = _clamp(_number(value, "«value»", "\"value\""), low, high)
        whole = low.is_integer() and high.is_integer() and size.is_integer()
        return self._add({"type": "number", "id": _ident(id, "id элемента", "widget id"),
                          "label": _text(label, "«label»", "\"label\""),
                          "value": int(round(number)) if whole else number,
                          "min": low, "max": high, "step": size})

    def input(self, id: str, label: str, value: str = "", *, max_length: int = 64) -> "Panel":
        """A one-line text field; `max_length` is 1..200 characters."""
        if isinstance(max_length, bool) or not isinstance(max_length, int) \
                or not 1 <= max_length <= MAX_INPUT_LENGTH:
            raise _bad(f"«max_length»: целое число от 1 до {MAX_INPUT_LENGTH}",
                       f"\"max_length\": a whole number from 1 to {MAX_INPUT_LENGTH}")
        return self._add({"type": "input", "id": _ident(id, "id элемента", "widget id"),
                          "label": _text(label, "«label»", "\"label\""), "value": str(value)[:max_length],
                          "max_length": max_length})

    def choice(self, id: str, label: str, value: Any, options: Sequence[Any]) -> "Panel":
        """A drop-down list: options are strings, (value, label) pairs or {"value", "label"} objects."""
        items = _options(options)
        text = str(value)
        if text not in {o["value"] for o in items}:
            raise _bad(f"значение «{text}» не из списка вариантов", f"value \"{text}\" is not one of the options")
        return self._add({"type": "choice", "id": _ident(id, "id элемента", "widget id"),
                          "label": _text(label, "«label»", "\"label\""), "value": text, "options": items})

    def button(self, id: str, label: str) -> "Panel":
        """A button: a press arrives in `on_ui` as an event with `event == "click"`."""
        return self._add({"type": "button", "id": _ident(id, "id элемента", "widget id"),
                          "label": _text(label, "«label»", "\"label\"")})

    def progress(self, id: str, label: str = "", value: float = 0.0) -> "Panel":
        """A progress bar, `value` from 0 to 1."""
        return self._add({"type": "progress", "id": _ident(id, "id элемента", "widget id"),
                          "label": _text(label, "«label»", "\"label\""),
                          "value": _clamp(_number(value, "«value»", "\"value\""), 0.0, 1.0)})

    def separator(self) -> "Panel":
        """A dividing line (it has no id)."""
        return self._add({"type": "separator"})

    def log(self, id: str, lines: int = 6) -> "Panel":
        """A small log: `lines` visible rows (1..20), new rows come from `append(id, "...")`."""
        if isinstance(lines, bool) or not isinstance(lines, int) or not 1 <= lines <= MAX_LOG_LINES:
            raise _bad(f"«lines»: целое число от 1 до {MAX_LOG_LINES}",
                       f"\"lines\": a whole number from 1 to {MAX_LOG_LINES}")
        return self._add({"type": "log", "id": _ident(id, "id элемента", "widget id"), "lines": lines})

    def table(self, id: str, rows: Any = ()) -> "Panel":
        """A table of «key — value» rows (up to 32); `set(id, rows)` replaces all of them."""
        return self._add({"type": "table", "id": _ident(id, "id элемента", "widget id"), "rows": _rows(rows)})

    def to_dict(self) -> dict[str, Any]:
        """The panel object exactly as docs/PROTOCOL.md describes it (a copy: changing it changes nothing)."""
        widgets: list[dict[str, Any]] = []
        for widget in self._widgets:
            item = dict(widget)
            if "options" in item:
                item["options"] = [dict(o) for o in item["options"]]
            if "rows" in item:
                item["rows"] = [list(r) for r in item["rows"]]
            widgets.append(item)
        return {"id": self._id, "title": self._title, "x": self._x, "y": self._y, "width": self._width,
                "widgets": widgets}

    # ------------------------------------------------------------- the host
    def show(self) -> bool:
        """Draw the panel in the host. False means this host has no panels: the panel keeps working locally."""
        if self._local:
            return False
        try:
            result = self._ui._op("show", {"panel": self.to_dict()})
        except CallError as exc:
            if exc.code not in NO_PANELS:
                raise
            self._local = True
            _log.warning("Хост не показывает панели (%s): панель «%s» работает только внутри бота. / "
                         "This host draws no panels (%s): panel \"%s\" works inside the bot only.",
                         exc.code, self._id, exc.code, self._id)
            return False
        self._shown = True
        self._pending.clear()  # the panel has just been sent with all its current values
        for widget_id, value in ((result or {}).get("values") or {}).items():
            widget = self._index.get(str(widget_id))
            if widget is not None and widget["type"] in VALUE_TYPES:
                self._store(widget, self._coerce(widget, value, strict=False))
        return True

    def set(self, id: str, value: Any) -> None:
        """New value for one widget (text, toggle, slider, number, input, choice, progress, log line, table rows)."""
        self._set_many({str(id): value})

    def update(self, **values: Any) -> None:
        """Several values in one call to the host: `panel.update(state="Жду", speed=0.4)`."""
        self._set_many(values)

    def append(self, id: str, line: Any) -> None:
        """Add one line to a `log` widget (longer lines are cut to 300 characters)."""
        widget = self._widget(id)
        if widget["type"] != "log":
            raise _bad(f"элемент «{id}» — не журнал (log)", f"widget \"{id}\" is not a log")
        self._send({widget["id"]: self._coerce(widget, line, strict=True)})

    def flush(self) -> None:
        """Send the values a `rate_limited` answer left behind (`set` and `append` do it by themselves)."""
        if self._pending:
            self._send({})

    def value(self, id: str) -> Any:
        """Current value of a toggle, slider, number, input, choice or progress widget."""
        try:
            return self._values[str(id)]
        except KeyError:
            raise KeyError(f"в панели «{self._id}» нет значения «{id}» / "
                           f"panel \"{self._id}\" has no value \"{id}\"") from None

    def __getitem__(self, id: str) -> Any:
        return self.value(id)

    def close(self) -> None:
        """Close the panel in the host. The object stays: `show()` draws it again."""
        was_shown = self._shown
        self._shown = False
        self._pending.clear()
        if self._local or not was_shown:
            return
        try:
            self._ui._op("close", {"panel": self._id})
        except CallError as exc:
            if exc.code not in NO_PANELS and exc.code != "rate_limited":
                raise

    # -------------------------------------------------------------- internal
    def _widget(self, widget_id: Any) -> dict[str, Any]:
        widget = self._index.get(str(widget_id))
        if widget is None:
            raise KeyError(f"в панели «{self._id}» нет элемента «{widget_id}» / "
                           f"panel \"{self._id}\" has no widget \"{widget_id}\"")
        return widget

    def _set_many(self, values: Mapping[str, Any]) -> None:
        payload: dict[str, Any] = {}
        for widget_id, value in values.items():
            widget = self._widget(widget_id)
            if widget["type"] in ("button", "separator"):
                continue  # nothing to set: a press is an event, a separator has no value
            payload[widget["id"]] = self._store(widget, self._coerce(widget, value, strict=True))
        if payload or self._pending:
            self._send(payload)

    def _store(self, widget: dict[str, Any], value: Any) -> Any:
        """Keep the new value in the local copy of the panel; returns what goes to the host."""
        kind = widget["type"]
        if kind in VALUE_TYPES:
            widget["value"] = value
            self._values[widget["id"]] = value
        elif kind == "text":
            widget["text"] = value
        elif kind == "table":
            widget["rows"] = value
        return value

    def _send(self, values: Mapping[str, Any]) -> None:
        """`app.ui` set with the pending values merged in; `rate_limited` keeps them for the next call."""
        if self._local or not self._shown:
            self._pending.clear()
            return
        payload = dict(self._pending)
        for widget_id, value in values.items():
            payload[widget_id] = self._merge(widget_id, payload.get(widget_id), value)
        if not payload:
            return
        try:
            self._ui._op("set", {"panel": self._id, "values": payload})
        except CallError as exc:
            if exc.code != "rate_limited":
                self._pending.clear()
                raise
            self._pending = payload
            return
        self._pending.clear()

    def _merge(self, widget_id: str, waiting: Any, value: Any) -> Any:
        """Log lines pile up while the host rate-limits us; every other widget keeps only the newest value."""
        if waiting is None or self._index[widget_id]["type"] != "log":
            return value
        lines = list(waiting) if isinstance(waiting, list) else [waiting]
        lines += list(value) if isinstance(value, list) else [value]
        return lines[-MAX_LOG_LINES:]

    def _coerce(self, widget: dict[str, Any], value: Any, *, strict: bool) -> Any:
        """A value from bot code (strict: bad values raise) or from the host (strict=False: bad values are ignored)."""
        kind = widget["type"]
        if kind == "toggle":
            return bool(value)
        if kind in ("slider", "number", "progress"):
            try:
                number = float(value)
            except (TypeError, ValueError):
                if strict:
                    raise _bad(f"«{widget['id']}»: нужно число", f"\"{widget['id']}\": a number is required") from None
                return widget["value"]
            low, high = (0.0, 1.0) if kind == "progress" else (float(widget["min"]), float(widget["max"]))
            number = _clamp(number, low, high)
            return int(round(number)) if kind == "number" and isinstance(widget["value"], int) else number
        if kind == "input":
            return str(value)[:int(widget["max_length"])]
        if kind == "choice":
            text = str(value)
            if text not in {o["value"] for o in widget["options"]}:
                if strict:
                    raise _bad(f"«{widget['id']}»: значение «{text}» не из списка вариантов",
                               f"\"{widget['id']}\": value \"{text}\" is not one of the options")
                return widget["value"]
            return text
        if kind == "text":
            return _text(value, f"«{widget['id']}»", f"\"{widget['id']}\"")
        if kind == "table":
            return _rows(value)
        if kind == "log":
            if isinstance(value, (list, tuple)):
                return [str(line)[:MAX_LOG_LINE] for line in value[-MAX_LOG_BATCH:]]  # older ones would scroll away anyway
            return str(value)[:MAX_LOG_LINE]
        return value


class Ui:
    """Panels of this bot (`self.ui`): up to four, each with its own id."""

    def __init__(self, call: Callable[..., Any] | None = None) -> None:
        self._call = call
        self._panels: dict[str, Panel] = {}

    @property
    def panels(self) -> Mapping[str, Panel]:
        """id -> Panel, read only."""
        return MappingProxyType(self._panels)

    def panel(self, id: str, title: str, *, x: float = 0.02, y: float = 0.05, width: int = DEFAULT_WIDTH) -> Panel:
        """Make a panel or return the one with this id (so calling it again inside loop() is harmless).

        `x`, `y` are fractions 0..1 of the phone picture for the first position of the top-left corner (the user
        may drag the panel); `width` is 120..600 logical pixels.
        """
        panel_id = _ident(id, "id панели", "panel id")
        existing = self._panels.get(panel_id)
        if existing is not None:
            return existing
        if len(self._panels) >= MAX_PANELS:
            raise _bad(f"у бота не больше {MAX_PANELS} панелей (уже есть: {', '.join(self._panels)})",
                       f"a bot has no more than {MAX_PANELS} panels (already here: {', '.join(self._panels)})")
        left = _number(x, "«x»", "\"x\"")
        top = _number(y, "«y»", "\"y\"")
        if not 0.0 <= left <= 1.0 or not 0.0 <= top <= 1.0:
            raise _bad("«x» и «y» — доли экрана от 0 до 1", "\"x\" and \"y\" are fractions of the screen, 0 to 1")
        if isinstance(width, bool) or not isinstance(width, (int, float)) or not MIN_WIDTH <= width <= MAX_WIDTH:
            raise _bad(f"«width»: ширина от {MIN_WIDTH} до {MAX_WIDTH} точек",
                       f"\"width\": from {MIN_WIDTH} to {MAX_WIDTH} pixels")
        panel = Panel(self, panel_id, _text(title, "«title»", "\"title\""), x=left, y=top, width=int(width))
        self._panels[panel_id] = panel
        return panel

    def value(self, panel_id: str, widget_id: str) -> Any:
        """Current value of a widget in a panel."""
        panel = self._panels.get(str(panel_id))
        if panel is None:
            raise KeyError(f"нет панели «{panel_id}» / no panel \"{panel_id}\"")
        return panel.value(widget_id)

    def close_all(self) -> None:
        """Close every panel of the bot (one call to the host)."""
        shown = [panel for panel in self._panels.values() if panel.shown and not panel._local]
        for panel in self._panels.values():
            panel._shown = False
            panel._pending.clear()
        if not shown:
            return
        try:
            self._op("close", {})
        except CallError as exc:
            if exc.code not in NO_PANELS and exc.code != "rate_limited":
                raise

    # -------------------------------------------------------------- internal
    def _op(self, op: str, params: dict[str, Any]) -> Any:
        if self._call is None:
            raise CallError("unsupported", "this host has no panels", "app.ui")
        return self._call("app.ui", {"op": op, **params}) or {}

    def _dispatch(self, message: Mapping[str, Any]) -> UiEvent | None:
        """A `ui` message from the host -> the local value is updated and the event is returned (None if unknown)."""
        panel = self._panels.get(str(message.get("panel") or ""))
        if panel is None:
            return None
        widget_id = str(message.get("id") or "")
        widget = panel._index.get(widget_id)
        if widget is None:
            return None
        event = str(message.get("event") or "change")
        if event == "click":
            return UiEvent(panel=panel.id, id=widget_id, event=event, value=None)
        value = panel._store(widget, panel._coerce(widget, message.get("value"), strict=False))
        return UiEvent(panel=panel.id, id=widget_id, event=event, value=value)
