"""One error format for every MCP tool of `astra-bot mcp` (P0-8 of docs/MCP_REVIEW.md).

A failed tool call answers with `isError: true` and the same JSON in `structuredContent` and in the text:

    {"code": "bot_not_found", "message": "...", "hint": "...", "next": "bot_list"}

Codes are English (for the machine), `message` and `hint` are short Russian sentences (for the child and the model),
`next` names the tool to call next or is empty. The table below is the source of `docs/dev/08-errors.md`.
"""
from __future__ import annotations

import json
from typing import Any

# code -> (what happened, what to do, which tool to call next)
CODES: dict[str, tuple[str, str, str]] = {
    # --- codes of the bot protocol (docs/PROTOCOL.md) ---
    "bad_params": ("Неверные параметры вызова.",
                   "Проверьте имена и значения: координаты — доли 0..1, область — [x, y, w, h], время — в мс.",
                   "docs_read"),
    "unknown_method": ("Такого инструмента нет.", "Посмотрите список инструментов и вызовите нужный по имени.", ""),
    "unsupported": ("Этот вход так не умеет.",
                    "То же самое можно сделать другим инструментом или руками в Astra Qt.", "astra_status"),
    "not_permitted": ("Нет разрешения на это действие.",
                      "Добавьте разрешение в astra-bot.json и попросите человека подтвердить его в Astra Qt.",
                      "bot_read"),
    "paused": ("Телефон сейчас в руках у человека.", "Подождите и повторите вызов.", "astra_status"),
    "not_foreground": ("На экране телефона не игра бота.",
                       "Откройте игру на телефоне и повторите вызов.", "phone_screenshot"),
    "rate_limited": ("Слишком много действий подряд.", "Сделайте паузу и повторите вызов пореже.", ""),
    "device_lost": ("Телефон отключился.",
                    "Проверьте кабель и отладку по USB, затем посмотрите astra_status.", "astra_status"),
    "timeout": ("Устройство не ответило вовремя.", "Повторите вызов; если снова молчит — посмотрите astra_status.",
                "astra_status"),
    "internal": ("Внутренняя ошибка Astra.", "Повторите вызов; если повторяется — покажите текст владельцу.", ""),
    # --- codes of the MCP tools ---
    "needs_plan": ("Нужен другой тариф Astra.", "Тариф меняет человек на сайте Astra, нейросеть этого не может.",
                   "astra_status"),
    "needs_consent": ("Нужно разрешение человека в окне Astra Qt.",
                      "Попросите человека нажать «Разрешить» в Astra Qt и повторите вызов.", "astra_status"),
    "phone_busy": ("Телефоном уже управляет Astra Qt или бот.",
                   "Работайте через Astra Qt: снимок и нажатия идут через неё, а бота можно остановить bot_stop.",
                   "astra_status"),
    "no_python": ("Не найден подходящий Python для бота.",
                  "Нужен Python 3.10 или новее; в Astra Qt есть встроенный.", "astra_status"),
    "sdk_missing": ("В этом Python нет библиотеки astra_bot.",
                    "Установите её: pip install astraqt-sdk (или запускайте бота из Astra Qt).", "astra_status"),
    "bot_not_found": ("Бота с таким id нет.", "Посмотрите список ботов и возьмите id оттуда.", "bot_list"),
    "bad_manifest": ("В astra-bot.json есть ошибки.", "Прочитайте файл, исправьте перечисленные проблемы и "
                     "проверьте бота ещё раз.", "bot_read"),
    "limit_reached": ("Кончились места для тестовых ботов в тарифе.",
                      "Остановите или уберите другого бота в Astra Qt.", "bot_list"),
    "not_running": ("Бот не запущен.", "Запустите его bot_start.", "bot_start"),
    "no_device": ("Телефон не подключён.",
                  "Подключите телефон с отладкой по USB или запустите Astra Qt.", "astra_status"),
    "no_screenshot": ("Ещё нет снимка экрана.", "Сначала сделайте снимок: phone_screenshot.", "phone_screenshot"),
    "file_not_allowed": ("Этот файл трогать нельзя.",
                         "Можно только файлы внутри папки бота (.py .json .md .txt .toml .yaml .yml .ini .cfg, "
                         "до 256 КБ).", "bot_files"),
    "edit_not_found": ("Такого куска текста в файле нет.",
                       "Прочитайте файл bot_read и скопируйте кусок точь-в-точь, вместе с отступами.", "bot_read"),
    "edit_not_unique": ("Такой кусок встречается в файле несколько раз.",
                        "Возьмите кусок побольше, чтобы он был один, или передайте replace_all: true.", "bot_read"),
}


class ToolError(Exception):
    """A tool failure the agent can act on: code + Russian message/hint + the next tool to call."""

    def __init__(self, code: str, message: str = "", hint: str = "", next_tool: str | None = None,
                 **extra: Any) -> None:
        what, do, nxt = CODES.get(code, CODES["internal"])
        self.code = code if code in CODES else "internal"
        self.message = message or what
        self.hint = hint or do
        self.next_tool = nxt if next_tool is None else next_tool
        self.extra = {k: v for k, v in extra.items() if v not in (None, (), [])}
        super().__init__(f"{self.code}: {self.message}")

    def payload(self) -> dict[str, Any]:
        return {"code": self.code, "message": self.message, "hint": self.hint, "next": self.next_tool, **self.extra}

    def as_text(self) -> str:
        return json.dumps(self.payload(), ensure_ascii=False)


def as_tool_error(exc: BaseException) -> ToolError:
    """Any exception -> ToolError (host errors keep their protocol code, manifest errors list their problems)."""
    from .errors import CallError, ManifestError

    if isinstance(exc, ToolError):
        return exc
    code = getattr(exc, "code", "")
    if isinstance(exc, ManifestError):
        return ToolError("bad_manifest", problems=list(exc.problems))
    if isinstance(exc, CallError) or (isinstance(code, str) and code in CODES):
        return ToolError(str(code) or "internal", str(getattr(exc, "message", "") or exc))
    if isinstance(exc, FileNotFoundError):
        return ToolError("bad_params", f"Файла нет: {exc.filename or exc}")
    return ToolError("internal", f"{type(exc).__name__}: {exc}")


def from_qt(text: str, default_code: str = "internal") -> ToolError:
    """Astra Qt answers errors with text that may already be our JSON: pass it through, keep code/hint/next."""
    data: Any = None
    try:
        data = json.loads(text)
    except (TypeError, ValueError):
        data = None
    if isinstance(data, dict) and isinstance(data.get("code"), str):
        extra = {k: v for k, v in data.items() if k not in ("code", "message", "hint", "next")}
        return ToolError(str(data["code"]), str(data.get("message") or ""), str(data.get("hint") or ""),
                         str(data.get("next") or ""), **extra)
    return ToolError(default_code, (text or "").strip() or CODES[default_code][0])
