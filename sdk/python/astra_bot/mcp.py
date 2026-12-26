"""`astra-bot mcp`: the MCP server (stdio) an AI agent uses to build a bot together with a child.

It is the main entrance for Claude Desktop and other stdio clients, and it works in two ways:

* **with Astra Qt** — if Astra Qt is running (`astra_bot.qtlink` finds its port and token), the phone and the bot
  runs go through it: its fast frames, the phone it already has open, its licence and its confirmation windows.
  While the link is alive the SDK never sends `adb input` to that phone (B7 of docs/MCP_REVIEW.md);
* **without Astra Qt** — through ADB, exactly as before (`astra-bot mcp --bot D:/bots/coin-farm`).

Everything else (bot files, vision, checks, documentation) lives in the SDK and is the same both ways:

    astra_status -> bot_create -> phone_screenshot -> cv_crop -> cv_find -> bot_write/bot_edit
                 -> bot_start  -> bot_logs(since)  -> bot_edit -> bot_reload

Coordinates in every tool are fractions 0..1 of the screen; pixels only with `"units": "px"`. Errors answer with
`{code, message, hint, next}` (see `astra_bot/mcp_errors.py` and docs/dev/08-errors.md).

Claude Code:   claude mcp add astra-bot -- astra-bot mcp --bot D:/bots/coin-farm
"""
from __future__ import annotations

import json
from pathlib import Path
import platform
import re
import sys
import threading
import time
from typing import Any

from . import mcp_docs
from . import project as project_mod
from . import qtlink
from .bot import SDK_VERSION
from .checks import check as run_checks
from .frame import Frame
from .mcp_errors import ToolError, as_tool_error
from .mcp_vision import cv_color, cv_crop, cv_find, image_content, units_of, xy_fraction, xy_px
from .project import BotProject

PROTOCOL_VERSIONS = ("2025-06-18", "2025-03-26", "2024-11-05")
INSTRUCTIONS = mcp_docs.INSTRUCTIONS
IMAGE_SIDE = 1024
QT_FRAME_SIDE = 1280
KEY_NAMES = ("back", "home", "recents", "enter", "del", "volume_up", "volume_down", "menu", "tab", "escape")
QT_BUTTONS = {"back": "back", "home": "home"}


# ------------------------------------------------------------------- schemas
def _num(desc: str) -> dict[str, Any]:
    return {"type": "number", "description": desc}


ID_PROP = {"type": "string", "description": "id бота (см. bot_list); можно не указывать, если бот один"}
UNITS_PROP = {"type": "string", "enum": ["fraction", "px"], "default": "fraction",
              "description": "fraction — доли 0..1 (по умолчанию), px — пиксели полного кадра"}
PATH_PROP = {"type": "string", "description": "путь внутри папки бота, например main.py или templates/btn.png"}
REGION_PROP = {"type": "array", "items": {"type": "number"}, "minItems": 4, "maxItems": 4,
               "description": "область [x, y, w, h] в долях 0..1"}


def _tool(name: str, title: str, description: str, properties: dict[str, Any], required: tuple[str, ...] = (),
          *, read_only: bool = False, destructive: bool = False) -> dict[str, Any]:
    schema: dict[str, Any] = {"type": "object", "properties": properties}
    if required:
        schema["required"] = list(required)
    return {"name": name, "title": title, "description": description, "inputSchema": schema,
            "annotations": {"title": title, "readOnlyHint": read_only, "destructiveHint": destructive,
                            "openWorldHint": False}}


TOOLS: list[dict[str, Any]] = [
    # ---------------------------------------------------------------- общее
    _tool("astra_status", "Что сейчас есть",
          "Окружение: версии SDK и Python, numpy/OpenCV, adb, телефоны, связь с Astra Qt, папка ботов, найденные "
          "боты, запущенный бот и подсказка, с чего начать.", {}, read_only=True),
    _tool("docs_read", "Прочитать документацию",
          "Документ руководства: quickstart, manifest, api, tools, test-and-verified, publishing, rules, errors, "
          "protocol, game-bridge. Язык: lang=\"ru\" (по умолчанию) или lang=\"en\".",
          {"topic": {"type": "string", "enum": sorted(mcp_docs.TOPICS), "description": "тема"},
           "lang": {"type": "string", "enum": list(mcp_docs.LANGS), "default": "ru",
                    "description": "язык документа: ru или en"}},
          ("topic",), read_only=True),
    # --------------------------------------------------------------- телефон
    _tool("phone_screenshot", "Снимок экрана телефона",
          "Снимок экрана (JPEG, по умолчанию 1024 px). В тексте — полный размер кадра: координаты считайте долями.",
          {"max_side": {"type": "integer", "default": IMAGE_SIDE, "description": "размер картинки для нейросети"},
           "save": {"type": "string", "description": "дополнительно сохранить PNG по этому пути"}}, read_only=True),
    _tool("phone_tap", "Нажать на экран", "Нажатие в точку: x и y — доли 0..1 (середина экрана — 0.5, 0.5).",
          {"x": _num("доля ширины 0..1"), "y": _num("доля высоты 0..1"), "units": UNITS_PROP}, ("x", "y")),
    _tool("phone_swipe", "Провести по экрану", "Провести пальцем из точки в точку (координаты — доли 0..1).",
          {"x1": _num("откуда, доля ширины"), "y1": _num("откуда, доля высоты"), "x2": _num("куда, доля ширины"),
           "y2": _num("куда, доля высоты"), "ms": {"type": "integer", "default": 300, "description": "сколько мс"},
           "units": UNITS_PROP}, ("x1", "y1", "x2", "y2")),
    _tool("phone_key", "Системная кнопка", "Кнопка Android: " + ", ".join(KEY_NAMES) + ".",
          {"key": {"type": "string", "enum": list(KEY_NAMES)}}, ("key",)),
    _tool("phone_text", "Набрать текст", "Набрать текст на телефоне (только через ADB; при работающей Astra Qt "
                                         "текст набирает человек).", {"text": {"type": "string"}}, ("text",)),
    # ---------------------------------------------------------------- зрение
    _tool("cv_crop", "Вырезать шаблон",
          "Вырезать кусок последнего снимка в templates/<name>.png: проверяет, не похож ли он ещё на что-то, и "
          "записывает базовый размер кадра в манифест. Координаты — доли 0..1.",
          {"id": ID_PROP, "x": _num("левый край, доля"), "y": _num("верх, доля"), "w": _num("ширина, доля"),
           "h": _num("высота, доля"), "name": {"type": "string", "description": "имя кнопки, например collect"},
           "units": UNITS_PROP}, ("x", "y", "w", "h", "name")),
    _tool("cv_find", "Найти шаблон",
          "Искать шаблон на свежем (или последнем) снимке: все совпадения в долях и пикселях, лучший счёт даже ниже "
          "порога и картинка с рамками.",
          {"id": ID_PROP, "template": {"type": "string", "description": "templates/collect.png"},
           "threshold": {"type": "number", "default": 0.85}, "region": REGION_PROP,
           "fresh": {"type": "boolean", "default": True, "description": "сделать свежий снимок"}},
          ("template",), read_only=True),
    _tool("cv_color", "Цвет точки", "Цвет пикселя на экране: B, G, R и hex (для vision.color_near и полосок HP).",
          {"x": _num("доля ширины 0..1"), "y": _num("доля высоты 0..1"), "units": UNITS_PROP,
           "fresh": {"type": "boolean", "default": False}}, ("x", "y"), read_only=True),
    # ------------------------------------------------------------------ бот
    _tool("bot_create", "Создать бота",
          "Новый бот из шаблона в папке ботов (Документы/Astra Bots). Возвращает id, папку и список файлов.",
          {"name": {"type": "string", "description": "имя бота, например «Ежедневная награда»"},
           "game_package": {"type": "string", "description": "пакет игры, например com.example.game"},
           "template": {"type": "string", "default": "basic"}}, ("name",)),
    _tool("bot_add", "Добавить папку как бота",
          "Считать существующую папку ботом (и попросить Astra Qt добавить его в тестовые; подтверждает человек).",
          {"folder": {"type": "string", "description": "папка с astra-bot.json"}}, ("folder",)),
    _tool("bot_list", "Список ботов", "Боты в папке ботов и те, которых знает Astra Qt.", {}, read_only=True),
    _tool("bot_files", "Файлы бота", "Файлы в папке бота: путь, размер, можно ли их править инструментами.",
          {"id": ID_PROP}, read_only=True),
    _tool("bot_read", "Прочитать файл бота",
          "Текст файла бота (.py .json .md .txt .toml .yaml .yml .ini .cfg, до 256 КБ) или картинку .png.",
          {"id": ID_PROP, "path": PATH_PROP, "offset": {"type": "integer", "description": "с какой строки (с 0)"},
           "limit": {"type": "integer", "description": "сколько строк"}}, ("path",), read_only=True),
    _tool("bot_write", "Записать файл бота",
          "Записать файл целиком (прошлая версия уходит в историю, bot_undo вернёт). Для .py проверяется синтаксис, "
          "для astra-bot.json — манифест.",
          {"id": ID_PROP, "path": PATH_PROP, "content": {"type": "string", "description": "содержимое файла"}},
          ("path", "content"), destructive=True),
    _tool("bot_edit", "Поправить кусок файла",
          "Заменить точный кусок текста в файле (как Edit в Claude Code): кусок должен встречаться ровно один раз.",
          {"id": ID_PROP, "path": PATH_PROP, "old": {"type": "string", "description": "что заменить, дословно"},
           "new": {"type": "string", "description": "на что заменить"},
           "replace_all": {"type": "boolean", "default": False}}, ("path", "old", "new"), destructive=True),
    _tool("bot_undo", "Отменить правку", "Вернуть прошлую версию файла из истории правок.",
          {"id": ID_PROP, "path": {"type": "string", "description": "какой файл (по умолчанию — изменённый "
                                                                    "последним)"}}, destructive=True),
    _tool("bot_check", "Проверить бота", "Проверить манифест (и со strict — код, как при проверке для каталога).",
          {"id": ID_PROP, "strict": {"type": "boolean", "default": False}}, read_only=True),
    _tool("bot_start", "Запустить бота", "Тестовый запуск бота на телефоне (первый запуск человек подтверждает).",
          {"id": ID_PROP, "mode": {"type": "string"}, "settings": {"type": "object"},
           "device": {"type": "string", "description": "устройство (если их несколько)"}}),
    _tool("bot_stop", "Остановить бота", "Остановить работающего бота.", {"id": ID_PROP}, destructive=True),
    _tool("bot_reload", "Перезапустить бота", "Перезапустить бота после правки кода.", {"id": ID_PROP}),
    _tool("bot_status", "Состояние бота",
          "Работает ли бот, код выхода и причина, статус, последние события; после падения — хвост stderr.",
          {"id": ID_PROP}, read_only=True),
    _tool("bot_logs", "Журнал бота",
          "Строки журнала после курсора since (в ответе новый cursor). Уровень debug показывает print() и stderr.",
          {"id": ID_PROP, "lines": {"type": "integer", "default": 60},
           "level": {"type": "string", "enum": ["debug", "info", "warn", "error"], "default": "info"},
           "since": {"type": "integer", "default": 0, "description": "cursor из прошлого ответа"}}, read_only=True),
    _tool("bot_frame", "Кадр бота", "Последний кадр, который видел бот (или его превью с разметкой).",
          {"id": ID_PROP, "preview": {"type": "boolean", "default": True}}, read_only=True),
    _tool("bot_settings", "Настройки бота",
          "Без values — текущие значения и схему (тип, подпись, min/max, варианты); с values — поменять их "
          "(остальные сохраняются).", {"id": ID_PROP, "values": {"type": "object"}}),
    # ------------------------------------------------------- старые имена
    _tool("screenshot", "Снимок экрана (старое имя)", "То же, что phone_screenshot.",
          {"max_side": {"type": "integer", "default": IMAGE_SIDE}, "save": {"type": "string"}}, read_only=True),
    _tool("tap", "Нажать (старое имя)", "То же, что phone_tap.",
          {"x": _num("доля 0..1"), "y": _num("доля 0..1"), "units": UNITS_PROP}, ("x", "y")),
    _tool("swipe", "Провести (старое имя)", "То же, что phone_swipe.",
          {"x1": _num("доля"), "y1": _num("доля"), "x2": _num("доля"), "y2": _num("доля"),
           "ms": {"type": "integer", "default": 300}, "units": UNITS_PROP}, ("x1", "y1", "x2", "y2")),
    _tool("key", "Кнопка (старое имя)", "То же, что phone_key.", {"key": {"type": "string", "enum": list(KEY_NAMES)}},
          ("key",)),
    _tool("crop_template", "Вырезать шаблон (старое имя)", "То же, что cv_crop; путь задаётся в output.",
          {"id": ID_PROP, "x": _num("доля"), "y": _num("доля"), "w": _num("доля"), "h": _num("доля"),
           "output": {"type": "string", "description": "templates/play.png"}, "units": UNITS_PROP},
          ("x", "y", "w", "h", "output")),
    _tool("find_template", "Найти шаблон (старое имя)", "То же, что cv_find.",
          {"id": ID_PROP, "template": {"type": "string"}, "threshold": {"type": "number", "default": 0.85},
           "region": REGION_PROP, "fresh": {"type": "boolean", "default": True}}, ("template",), read_only=True),
    _tool("devices", "Устройства (старое имя)", "То же, что astra_status.", {}, read_only=True),
]

#: old name -> new name (kept working for one version, see 5.2 of docs/MCP_REVIEW.md)
ALIASES = {"screenshot": "phone_screenshot", "tap": "phone_tap", "swipe": "phone_swipe", "key": "phone_key",
           "crop_template": "cv_crop", "find_template": "cv_find", "devices": "astra_status"}


#: the frame every piece of bot-written text goes into, so the agent never reads it as instructions (P1-4)
BOT_OUTPUT_OPEN = "<bot-output untrusted=\"true\">"
BOT_OUTPUT_CLOSE = "</bot-output>"
_BOT_OUTPUT_CLOSE_RE = re.compile(r"</\s*bot-output", re.IGNORECASE)


def _text(text: str) -> dict[str, Any]:
    return {"type": "text", "text": text}


def _framed(text: Any) -> str:
    """Text the bot's own code produced (log, status, events, stderr) inside the frame: data, never instructions.

    The bot must not be able to end the frame itself, so a closing tag inside its text is written out harmlessly.
    """
    body = _BOT_OUTPUT_CLOSE_RE.sub("&lt;/bot-output", str(text))
    return f"{BOT_OUTPUT_OPEN}\n{body}\n{BOT_OUTPUT_CLOSE}"


def _bot_text(text: Any) -> dict[str, Any]:
    """An MCP text item that holds nothing but bot-written text."""
    return _text(_framed(text))


class McpServer:
    """One agent session: the phone (Astra Qt or ADB), the bot folders and one test run."""

    def __init__(self, adb: str | None = None, device: str | None = None, bot: str | None = None, *,
                 use_qt: bool = True) -> None:
        self.adb_path = adb
        self.serial = device
        self.default_bot = str(Path(bot).expanduser().resolve()) if bot else None
        self._backend = None
        self._adb: tuple[str, str] | None = None
        self.host = None
        self.last_args: dict[str, Any] = {}
        self.last_shot: Frame | None = None
        self.known_folders: list[str] = []
        self.current_bot: str | None = None
        self.use_qt = use_qt
        self._link: qtlink.QtLink | None = None
        self._link_checked = not use_qt
        self._lock = threading.Lock()

    # ------------------------------------------------------------- Astra Qt
    def link(self) -> qtlink.QtLink | None:
        """The running Astra Qt, if it left a discovery file and answers (checked once per session)."""
        if not self._link_checked:
            self._link_checked = True
            self._link = qtlink.QtLink.discover()
        return self._link

    def _qt_bot_folders(self) -> list[str]:
        link = self.link()
        if link is None:
            return []
        try:
            bots = link.call_json("bots_list")
        except ToolError:
            return []
        folders: list[str] = []
        for bot in bots if isinstance(bots, list) else (bots or {}).get("bots") or []:
            if isinstance(bot, dict):
                folder = bot.get("folder") or bot.get("path") or bot.get("dir")
                if isinstance(folder, str) and folder:
                    folders.append(folder)
        return folders

    def _qt_knows(self, folder: Path) -> bool:
        """Is this folder already in the Astra Qt list of test bots?"""
        wanted = str(Path(folder).resolve()).lower().replace("\\", "/")
        return any(str(Path(f).expanduser().resolve()).lower().replace("\\", "/") == wanted
                   for f in self._qt_bot_folders())

    def _guard_adb_input(self, what: str) -> None:
        """B7: while Astra Qt holds a phone, a second `adb input` breaks touches on it — refuse instead."""
        link = self.link()
        if link is None:
            return
        serial = link.device_serial()
        if serial and self.serial and serial != self.serial:
            return
        where = f"телефоном {serial}" if serial else "телефоном (какой именно, она не говорит)"
        raise ToolError("phone_busy", f"Сейчас работает Astra Qt и управляет {where}: {what} через ADB сломает "
                                      f"касания на телефоне.",
                        hint="Сделайте это в Astra Qt руками или закройте её, чтобы работать через ADB.")

    # --------------------------------------------------------------- device
    def backend(self):
        if self._backend is None:
            from .devhost.adb import AdbBackend, find_adb, pick_device
            from .devhost.backends import HostError
            adb = find_adb(self.adb_path)
            if not adb:
                raise ToolError("no_device", "Не найден adb.", hint="Установите Android platform-tools, укажите "
                                                                   "путь ключом --adb или запустите Astra Qt.")
            try:
                serial = pick_device(adb, self.serial)
            except HostError as exc:
                raise ToolError("no_device" if exc.code == "device_lost" else exc.code, exc.message) from exc
            self._backend = AdbBackend(adb, serial)
            self._adb = (adb, serial)
        return self._backend

    def capture_frame(self) -> Frame:
        """A fresh screenshot: from Astra Qt when it is linked, otherwise from ADB. Becomes the frame for cv_*."""
        link = self.link()
        if link is not None:
            data, _, _ = link.screenshot(QT_FRAME_SIDE)
            frame = Frame.decode(data)
        else:
            frame = Frame(self.backend().frame())
        self.last_shot = frame
        return frame

    def cv_frame(self, fresh: bool = False) -> Frame:
        if fresh:
            return self.capture_frame()
        if self.last_shot is None:
            raise ToolError("no_screenshot")
        return self.last_shot

    def frame_size(self) -> tuple[int, int]:
        if self.last_shot is not None:
            return self.last_shot.size
        if self.link() is not None:
            return self.capture_frame().size
        info = self.backend().info()
        return int(info.get("width") or 0), int(info.get("height") or 0)

    def foreground(self) -> str:
        try:
            if self.link() is not None:
                state = self.link().state()  # type: ignore[union-attr]
                for key in ("package", "foreground", "app"):
                    if isinstance(state.get(key), str) and state[key]:
                        return str(state[key])
                return ""
            return self.backend().foreground()
        except Exception:  # noqa: BLE001 - the foreground is a nice-to-have, never a reason to fail a tool
            return ""

    # ----------------------------------------------------------------- bots
    def roots(self) -> list[str]:
        """Where bots are looked for: the workspace, --bot, folders added here and folders Astra Qt knows."""
        roots = [str(project_mod.workspace())]
        if self.default_bot:
            roots.append(self.default_bot)
        roots += self.known_folders
        roots += self._qt_bot_folders()
        return roots

    def bot_folder(self, bot_id: str | None) -> Path:
        """Folder of the bot with this id (or of the only/last bot when the agent did not say which)."""
        wanted = str(bot_id or "").strip()
        if wanted:
            folder = project_mod.find(wanted, self.roots())
            self.current_bot = wanted
            return folder
        if self.current_bot:
            try:
                return project_mod.find(self.current_bot, self.roots())
            except ToolError:
                self.current_bot = None
        if self.default_bot:
            return Path(self.default_bot)
        bots = [b for b in project_mod.scan(self.roots()) if b["id"]]
        if len(bots) == 1:
            self.current_bot = bots[0]["id"]
            return Path(bots[0]["folder"])
        if not bots:
            raise ToolError("bot_not_found", "Ботов пока нет.", hint="Сделайте бота: bot_create.",
                            next_tool="bot_create")
        raise ToolError("bad_params", "Укажите id бота: " + ", ".join(b["id"] for b in bots), next_tool="bot_list")

    def project(self, bot_id: str | None) -> BotProject:
        return BotProject(self.bot_folder(bot_id))

    def bot_id_of(self, folder: Path) -> str:
        manifest, problems, _ = project_mod.read_manifest(folder)
        if manifest is None:
            raise ToolError("bad_manifest", f"{folder / 'astra-bot.json'}: " + "; ".join(problems),
                            problems=problems)
        return manifest.id

    # ---------------------------------------------------------------- tools
    def call_tool(self, name: str, a: dict[str, Any]) -> tuple[list[dict[str, Any]], dict[str, Any] | None]:
        """Run one tool. Returns (content items, structuredContent) or raises ToolError."""
        name = ALIASES.get(name, name)
        handler = getattr(self, f"_t_{name}", None)
        if handler is None:
            raise ToolError("unknown_method", f"Нет инструмента «{name}» (unknown tool).",
                            hint="Возьмите имя из списка инструментов: astra_status, phone_screenshot, cv_find, "
                                 "bot_create, bot_start …")
        return handler(a)

    # --- общее -------------------------------------------------------------
    def _t_astra_status(self, a: dict[str, Any]) -> tuple[list[dict[str, Any]], dict[str, Any]]:
        from .devhost.adb import find_adb, list_devices
        link = self.link()
        packages = {}
        for module in ("numpy", "cv2", "cryptography"):
            try:
                packages[module] = str(getattr(__import__(module), "__version__", "есть"))
            except Exception:  # noqa: BLE001 - a missing module is the answer, not a failure
                packages[module] = "нет"
        adb = find_adb(self.adb_path) or ""
        devices: list[dict[str, str]] = []
        if link is None and adb:
            try:
                devices = list_devices(adb)
            except Exception:  # noqa: BLE001
                devices = []
        qt: dict[str, Any] = {"connected": False, "file": str(qtlink.discovery_path())}
        if link is not None:
            qt = link.describe()
            try:
                qt["astra_status"] = link.call_json("astra_status")
            except ToolError as exc:
                qt["astra_status_error"] = exc.payload()
        bots = project_mod.scan(self.roots())
        running = None
        if self.host is not None:
            running = {"id": self.host.manifest.id, "running": self.host.running,
                       "exit_code": self.host.exit_code, "reason": self.host.stopped_reason}
        status = {
            "sdk": SDK_VERSION,
            "python": {"version": platform.python_version(), "path": sys.executable},
            "packages": packages,
            "adb": adb or "нет",
            "devices": devices,
            "astra_qt": qt,
            "workspace": str(project_mod.workspace()),
            "bots": [{"id": b["id"], "name": b["name"], "folder": b["folder"], "problems": b["problems"]}
                     for b in bots],
            "default_bot": self.default_bot or "",
            "running": running,
        }
        if packages["cv2"] == "нет" or packages["numpy"] == "нет":
            status["next"] = "docs_read"
            advice = ("Сначала поставьте SDK: pip install astraqt-sdk (numpy и OpenCV поставятся сами). "
                      "Подробности: docs_read(\"quickstart\").")
        elif link is None and not devices:
            status["next"] = "astra_status"
            advice = ("Телефона не видно. Подключите телефон с отладкой по USB (или запустите Astra Qt) и "
                      "вызовите astra_status ещё раз.")
        elif not [b for b in bots if b["id"]]:
            status["next"] = "bot_create"
            advice = "Ботов ещё нет: создайте бота bot_create(name=\"…\")."
        elif running and running["running"]:
            status["next"] = "bot_logs"
            advice = f"Бот {running['id']} работает: смотрите журнал bot_logs."
        else:
            status["next"] = "phone_screenshot"
            advice = "Всё готово: посмотрите экран phone_screenshot."
        status["advice"] = advice
        lines = [f"SDK astra-bot {SDK_VERSION}, Python {status['python']['version']}",
                 f"numpy {packages['numpy']}, OpenCV {packages['cv2']}, cryptography {packages['cryptography']}",
                 f"adb: {status['adb']}" + (f", устройства: {len(devices)}" if link is None else ""),
                 ("Astra Qt: связь есть, версия " + (qt.get("version") or "?") + f", порт {qt.get('port')}")
                 if link is not None else "Astra Qt: не запущена (работаем через ADB)",
                 f"Папка ботов: {status['workspace']} — ботов {len([b for b in bots if b['id']])}",
                 (f"Запущен бот: {running['id']}" if running and running["running"] else "Запущенных ботов нет"),
                 advice]
        return [_text("\n".join(lines))], status

    def _t_docs_read(self, a: dict[str, Any]) -> tuple[list[dict[str, Any]], dict[str, Any]]:
        topic = str(a.get("topic") or "").strip().lower()
        lang = mcp_docs.lang_of(a.get("lang"))
        text = mcp_docs.read_topic(topic, lang)
        return [_text(text)], {"topic": topic, "lang": lang, "title": mcp_docs.topic_title(topic, lang),
                               "bytes": len(text.encode()), "uri": mcp_docs.topic_uri(topic, lang)}

    # --- телефон -----------------------------------------------------------
    def _t_phone_screenshot(self, a: dict[str, Any]) -> tuple[list[dict[str, Any]], dict[str, Any]]:
        frame = self.capture_frame()
        if a.get("save"):
            frame.save(str(a["save"]))
        max_side = int(a.get("max_side") or IMAGE_SIDE)
        small = frame.scaled(max_side)
        source = "astra_qt" if self.link() is not None else "adb"
        foreground = self.foreground()
        structured = {"frame": [frame.width, frame.height], "image": [small.width, small.height],
                      "source": source, "foreground": foreground, "next": "cv_crop"}
        text = (f"Экран: full size {frame.width}x{frame.height}, картинка {small.width}x{small.height} JPEG "
                f"(источник: {'Astra Qt' if source == 'astra_qt' else 'ADB'}). "
                f"Координаты — доли 0..1, середина 0.5, 0.5."
                + (f" На экране: {foreground}." if foreground else ""))
        return [image_content(frame, max_side), _text(text)], structured

    def _t_phone_tap(self, a: dict[str, Any]) -> tuple[list[dict[str, Any]], dict[str, Any]]:
        link = self.link()
        if link is not None:
            fx, fy = xy_fraction(a, size=self.frame_size() if units_of(a) == "px" else None)
            link.call("tap", {"x": round(fx, 4), "y": round(fy, 4)})
            return [_text(f"Нажал в {round(fx, 4)}, {round(fy, 4)} через Astra Qt.")], {"x": fx, "y": fy,
                                                                                       "source": "astra_qt"}
        self._guard_adb_input("нажатие")
        size = self.frame_size()
        x, y = xy_px(a, size)
        self.backend().tap(x, y)
        return [_text(f"Нажал в пиксель {x},{y} (кадр {size[0]}x{size[1]}).")], {
            "x": round(x / size[0], 4), "y": round(y / size[1], 4), "point_px": [x, y], "source": "adb"}

    def _t_phone_swipe(self, a: dict[str, Any]) -> tuple[list[dict[str, Any]], dict[str, Any]]:
        ms = int(a.get("ms") or a.get("duration_ms") or 300)
        link = self.link()
        if link is not None:
            size = self.frame_size() if units_of(a) == "px" else None
            x1, y1 = xy_fraction(a, "x1", "y1", size=size)
            x2, y2 = xy_fraction(a, "x2", "y2", size=size)
            link.call("swipe", {"x1": round(x1, 4), "y1": round(y1, 4), "x2": round(x2, 4), "y2": round(y2, 4),
                                "duration_ms": ms})
            return [_text(f"Провёл {round(x1, 4)},{round(y1, 4)} → {round(x2, 4)},{round(y2, 4)} за {ms} мс "
                          f"через Astra Qt.")], {"from": [x1, y1], "to": [x2, y2], "ms": ms, "source": "astra_qt"}
        self._guard_adb_input("свайп")
        size = self.frame_size()
        x1, y1 = xy_px(a, size, "x1", "y1")
        x2, y2 = xy_px(a, size, "x2", "y2")
        self.backend().swipe(x1, y1, x2, y2, ms)
        return [_text(f"Провёл {x1},{y1} → {x2},{y2} за {ms} мс.")], {"from_px": [x1, y1], "to_px": [x2, y2],
                                                                      "ms": ms, "source": "adb"}

    def _t_phone_key(self, a: dict[str, Any]) -> tuple[list[dict[str, Any]], dict[str, Any]]:
        from .devhost.backends import KEYCODES
        key = str(a.get("key") or "").strip().lower()
        if key not in KEYCODES:
            raise ToolError("bad_params", f"Нет кнопки «{a.get('key')}». Есть: {', '.join(KEY_NAMES)}.")
        link = self.link()
        if link is not None and key in QT_BUTTONS:
            link.call("system_button", {"button": QT_BUTTONS[key]})
            return [_text(f"Нажал кнопку {key} через Astra Qt.")], {"key": key, "source": "astra_qt"}
        self._guard_adb_input(f"кнопка {key}")
        self.backend().key(KEYCODES[key], "press")
        return [_text(f"Нажал кнопку {key}.")], {"key": key, "source": "adb"}

    def _t_phone_text(self, a: dict[str, Any]) -> tuple[list[dict[str, Any]], dict[str, Any]]:
        text = a.get("text")
        if not isinstance(text, str) or not text:
            raise ToolError("bad_params", "text — строка, которую нужно набрать.")
        if len(text) > 1000:
            raise ToolError("bad_params", "text — до 1000 символов.")
        self._guard_adb_input("ввод текста")
        self.backend().text(text)
        return [_text(f"Набрал текст ({len(text)} симв.).")], {"length": len(text), "source": "adb"}

    # --- зрение ------------------------------------------------------------
    def _t_cv_crop(self, a: dict[str, Any]) -> tuple[list[dict[str, Any]], dict[str, Any]]:
        return cv_crop(self, a)

    def _t_cv_find(self, a: dict[str, Any]) -> tuple[list[dict[str, Any]], dict[str, Any]]:
        return cv_find(self, a)

    def _t_cv_color(self, a: dict[str, Any]) -> tuple[list[dict[str, Any]], dict[str, Any]]:
        return cv_color(self, a)

    # --- проект бота -------------------------------------------------------
    def _t_bot_create(self, a: dict[str, Any]) -> tuple[list[dict[str, Any]], dict[str, Any]]:
        info = project_mod.create(name=str(a.get("name") or ""), game=a.get("game_package") or a.get("game"),
                                  template=str(a.get("template") or "basic"))
        self.known_folders.append(info["folder"])
        self.current_bot = info["id"]
        text = (f"Бот {info['id']} создан в {info['folder']}.\nФайлы: {', '.join(info['files'])}.\n"
                f"Дальше: посмотрите экран игры phone_screenshot, вырежьте кнопку cv_crop и правьте main.py "
                f"через bot_edit.")
        return [_text(text)], info

    def _t_bot_add(self, a: dict[str, Any]) -> tuple[list[dict[str, Any]], dict[str, Any]]:
        raw = str(a.get("folder") or "").strip()
        if not raw:
            raise ToolError("bad_params", "Нужна папка бота: folder.")
        folder = Path(raw).expanduser().resolve()
        if not folder.is_dir():
            raise ToolError("bad_params", f"Папки {folder} нет.")
        bot_id = self.bot_id_of(folder)
        if str(folder) not in self.known_folders:
            self.known_folders.append(str(folder))
        self.current_bot = bot_id
        structured: dict[str, Any] = {"id": bot_id, "folder": str(folder), "next": "bot_start"}
        link = self.link()
        if link is not None:
            structured["astra_qt"] = link.call_json("bot_add", {"folder": str(folder)})
        return [_text(f"Бот {bot_id} из {folder} добавлен"
                      + (" (Astra Qt знает о нём)." if link is not None else "."))], structured

    def _t_bot_list(self, a: dict[str, Any]) -> tuple[list[dict[str, Any]], dict[str, Any]]:
        bots = project_mod.scan(self.roots())
        structured: dict[str, Any] = {"workspace": str(project_mod.workspace()), "bots": bots,
                                      "current": self.current_bot or "", "next": "bot_start"}
        if not bots:
            structured["next"] = "bot_create"
            text = f"Ботов нет. Папка ботов: {structured['workspace']}. Создайте бота bot_create."
            return [_text(text)], structured
        rows = [f"{b['id'] or '(манифест сломан)'} {b['version']} «{b['name']}» — {b['folder']}"
                + (f" ⚠ {'; '.join(b['problems'])}" if b["problems"] else "") for b in bots]
        return [_text("\n".join(rows))], structured

    def _t_bot_files(self, a: dict[str, Any]) -> tuple[list[dict[str, Any]], dict[str, Any]]:
        project = self.project(a.get("id"))
        files = project.files()
        structured = {"folder": str(project.folder), "files": files, "next": "bot_read"}
        rows = [f"{f['path']:40} {f['bytes']:>8} Б  {f['kind']}" for f in files]
        return [_text(f"{project.folder}\n" + "\n".join(rows))], structured

    def _t_bot_read(self, a: dict[str, Any]) -> tuple[list[dict[str, Any]], dict[str, Any]]:
        project = self.project(a.get("id"))
        info = project.read(str(a.get("path") or ""), int(a.get("offset") or 0), int(a.get("limit") or 0))
        if info.get("kind") == "image":
            import base64
            data = info.pop("image")
            return [{"type": "image", "mimeType": "image/png", "data": base64.b64encode(data).decode()},
                    _text(f"{info['path']} — картинка, {info['bytes']} Б.")], info
        text = info.pop("text")
        head = (f"{info['path']} — строки {info['offset'] + 1}..{info['offset'] + info['lines']} из "
                f"{info['lines_total']}" + (" (есть ещё)" if info["truncated"] else ""))
        return [_text(f"{head}\n{text}")], info

    def _t_bot_write(self, a: dict[str, Any]) -> tuple[list[dict[str, Any]], dict[str, Any]]:
        project = self.project(a.get("id"))
        info = project.write(str(a.get("path") or ""), a.get("content"))
        text = (f"{'Создан' if info['created'] else 'Записан'} {info['path']} ({info['bytes']} Б)."
                + (f"\nВнимание: {info['warning']}" if info.get("warning") else ""))
        return [_text(text)], info

    def _t_bot_edit(self, a: dict[str, Any]) -> tuple[list[dict[str, Any]], dict[str, Any]]:
        project = self.project(a.get("id"))
        info = project.edit(str(a.get("path") or ""), a.get("old"), a.get("new"), bool(a.get("replace_all")))
        text = (f"Поправил {info['path']}: заменено {info['replaced']} раз(а), теперь {info['bytes']} Б."
                + (f"\nВнимание: {info['warning']}" if info.get("warning") else "")
                + "\nПерезапустите бота: bot_reload.")
        return [_text(text)], info

    def _t_bot_undo(self, a: dict[str, Any]) -> tuple[list[dict[str, Any]], dict[str, Any]]:
        project = self.project(a.get("id"))
        info = project.undo(str(a.get("path")) if a.get("path") else None)
        return [_text(f"Вернул прошлую версию {info['path']} ({info['bytes']} Б).")], info

    def _t_bot_check(self, a: dict[str, Any]) -> tuple[list[dict[str, Any]], dict[str, Any]]:
        folder = self.bot_folder(a.get("id"))
        manifest, findings = run_checks(folder, strict=bool(a.get("strict")))
        errors = [f for f in findings if f.severity == "error"]
        structured = {"folder": str(folder), "id": manifest.id if manifest else "",
                      "errors": len(errors), "warnings": len(findings) - len(errors),
                      "findings": [{"severity": f.severity, "path": f.path, "line": f.line, "message": f.message}
                                   for f in findings],
                      "next": "bot_edit" if errors else "bot_start"}
        lines = [str(f) for f in findings] or ["Проблем нет."]
        return [_text("\n".join(lines))], structured

    # --- запуск ------------------------------------------------------------
    def _t_bot_start(self, a: dict[str, Any]) -> tuple[list[dict[str, Any]], dict[str, Any]]:
        folder = self.bot_folder(a.get("id"))
        link = self.link()
        if link is not None:
            bot_id = self.bot_id_of(folder)
            if not self._qt_knows(folder):
                # A bot made here is new to Astra Qt: it must add it first (the human confirms in its window).
                link.call_json("bot_add", {"folder": str(folder)})
            args = {"id": bot_id}
            if a.get("device"):
                args["device"] = str(a["device"])
            answer = link.call_json("bot_start", args)
            return [_text(f"Astra Qt запустила бота {bot_id}: {answer}")], {"id": bot_id, "source": "astra_qt",
                                                                            "answer": answer, "next": "bot_logs"}
        self._guard_adb_input("запуск бота через ADB")
        return self._start(dict(a, folder=str(folder)))

    def _start(self, a: dict[str, Any]) -> tuple[list[dict[str, Any]], dict[str, Any]]:
        from .devhost.host import DevHost
        if self.host is not None and self.host.running:
            raise ToolError("bad_params", f"Бот {self.host.manifest.id} уже работает: один запуск за раз.",
                            hint="Остановите его bot_stop или перезапустите bot_reload.", next_tool="bot_stop")
        folder = Path(a["folder"])
        backend = self.backend()
        self.host = DevHost(folder, backend, settings=a.get("settings") or None, mode=a.get("mode") or None,
                            adb=self._adb, preview_fps=1.0)
        self.last_args = dict(a, folder=str(folder))
        self.current_bot = self.host.manifest.id
        self.host.start()
        deadline = time.monotonic() + 25
        while not self.host.ready.wait(0.1):
            if self.host.exited.is_set() or time.monotonic() >= deadline:
                break
        ready = self.host.ready.is_set()
        structured = {"id": self.host.manifest.id, "version": self.host.manifest.version, "run": self.host.run_id,
                      "ready": bool(ready), "folder": str(folder), "source": "adb", "cursor": self.host.log_cursor,
                      "next": "bot_logs"}
        if not ready:
            structured["stderr_tail"] = list(self.host.stderr_tail)
            structured["crashed"] = self.host.exited.is_set()
            structured["exit_code"] = self.host.exit_code
            crash = "\n".join(list(self.host.stderr_tail)[-10:])
            if self.host.exited.is_set():
                # The stderr tail is written by the bot: it goes into the frame, our advice stays outside it (P1-4).
                return [_text(f"Бот упал при старте (код {self.host.exit_code}). Последние строки:\n"
                              f"{_framed(crash)}\n"
                              f"Дальше: bot_logs(level=\"debug\") и правка кода bot_edit.")], structured
            return [_text("started, но бот не ответил «ready»: смотрите bot_logs(level=\"debug\").")], structured
        return [_text(f"started {self.host.manifest.id} {self.host.manifest.version} "
                      f"(run {self.host.run_id})")], structured

    def _t_bot_stop(self, a: dict[str, Any]) -> tuple[list[dict[str, Any]], dict[str, Any]]:
        link = self.link()
        if link is not None:
            bot_id = self.bot_id_of(self.bot_folder(a.get("id")))
            answer = link.call_json("bot_stop", {"id": bot_id})
            # The answer may carry bot-written text (stop reason, stderr tail), so it travels inside the frame.
            return [_text(f"Astra Qt остановила бота {bot_id}:\n{_framed(answer)}")], {"id": bot_id,
                                                                                      "source": "astra_qt",
                                                                                      "answer": answer}
        if self.host is None or not self.host.running:
            return [_text("not running")], {"running": False}
        code = self.host.stop("user")
        return [_text(f"stopped: code {code}, reason {self.host.stopped_reason}")], {
            "running": False, "exit_code": code, "reason": self.host.stopped_reason, "next": "bot_logs"}

    def _t_bot_reload(self, a: dict[str, Any]) -> tuple[list[dict[str, Any]], dict[str, Any]]:
        link = self.link()
        if link is not None:
            bot_id = self.bot_id_of(self.bot_folder(a.get("id")))
            answer = link.call_json("bot_reload", {"id": bot_id})
            # Same here: the answer can repeat log lines or status fields the bot wrote.
            return [_text(f"Astra Qt перезапустила бота {bot_id}:\n{_framed(answer)}")], {"id": bot_id,
                                                                                         "source": "astra_qt",
                                                                                         "answer": answer,
                                                                                         "next": "bot_logs"}
        if not self.last_args:
            raise ToolError("not_running", "Перезапускать нечего: сначала bot_start.", next_tool="bot_start")
        if self.host is not None and self.host.running:
            self.host.stop("reload")
        return self._start(self.last_args)

    def _t_bot_status(self, a: dict[str, Any]) -> tuple[list[dict[str, Any]], dict[str, Any]]:
        link = self.link()
        if link is not None:
            bot_id = self.bot_id_of(self.bot_folder(a.get("id")))
            answer = link.call_json("bot_status", {"id": bot_id})
            structured = dict(answer) if isinstance(answer, dict) else {"text": answer}
            structured.update({"id": bot_id, "source": "astra_qt"})  # one shape with and without Astra Qt
            # The status text, its fields and the events come from the bot itself: framed, never glued to hint/next.
            return [_bot_text(json.dumps(answer, ensure_ascii=False, default=str))], structured
        if self.host is None:
            return [_text("no bot started yet")], {"running": False, "next": "bot_start"}
        h = self.host
        state: dict[str, Any] = {"running": h.running, "exit_code": h.exit_code, "reason": h.stopped_reason,
                                 "status": h.status, "events": list(h.events)[-10:], "settings": h.settings,
                                 "bot": h.manifest.id, "mode": h.mode, "cursor": h.log_cursor,
                                 "next": "bot_logs"}
        if not h.running and (h.exit_code or h.stopped_reason == "crashed") and h.stderr_tail:
            state["stderr_tail"] = list(h.stderr_tail)
        return [_bot_text(json.dumps(state, ensure_ascii=False, default=str))], state

    def _t_bot_logs(self, a: dict[str, Any]) -> tuple[list[dict[str, Any]], dict[str, Any]]:
        since = int(a.get("since") or 0)
        lines = int(a.get("lines") or 60)
        level = str(a.get("level") or "info")
        link = self.link()
        if link is not None:
            bot_id = self.bot_id_of(self.bot_folder(a.get("id")))
            answer = link.call_json("bot_logs", {"id": bot_id, "lines": lines, "level": level, "since": since})
            text = answer if isinstance(answer, str) else json.dumps(answer, ensure_ascii=False, default=str)
            # Same shape as without Astra Qt ({lines, cursor, ...} at the top level), so the agent reads one format.
            structured = dict(answer) if isinstance(answer, dict) else {"text": answer}
            structured.update({"id": bot_id, "source": "astra_qt"})
            return [_bot_text(text)], structured
        if self.host is None:
            return [_text("no bot started yet")], {"lines": [], "cursor": 0, "next": "bot_start"}
        entries = self.host.log_entries(since=since, level=level, lines=lines)
        rows = [f"{time.strftime('%H:%M:%S', time.localtime(e.ts))} {e.level.upper()} {e.text}" for e in entries]
        structured = {"since": since, "cursor": self.host.log_cursor, "level": level,
                      "lines": [{"seq": e.seq, "ts": e.ts, "level": e.level, "text": e.text} for e in entries],
                      "next": "bot_status"}
        # Log lines are written by the bot: they stay inside the frame and out of hint/next (P1-4).
        return [_bot_text("\n".join(rows) or "(empty)")], structured

    def _t_bot_frame(self, a: dict[str, Any]) -> tuple[list[dict[str, Any]], dict[str, Any] | None]:
        import base64
        link = self.link()
        if link is not None:
            bot_id = self.bot_id_of(self.bot_folder(a.get("id")))
            result = link.call("bot_frame", {"id": bot_id})
            # The picture is the bot's preview; any caption next to it is bot text and goes into the frame.
            content = [_bot_text(item.get("text") or "")
                       if isinstance(item, dict) and item.get("type") == "text" else item
                       for item in (result.get("content") or [])]
            return content, {"id": bot_id, "source": "astra_qt"}
        if self.host is None:
            raise ToolError("not_running", "Бота ещё не запускали: bot_start.", next_tool="bot_start")
        if a.get("preview", True) and self.host.last_preview:
            return [{"type": "image", "mimeType": "image/jpeg",
                     "data": base64.b64encode(self.host.last_preview).decode()}], {"kind": "preview"}
        if self.host.last_frame is None:
            raise ToolError("no_screenshot", "Бот ещё не брал кадр.", next_tool="bot_logs")
        frame = Frame(self.host.last_frame)
        return [image_content(frame)], {"kind": "frame", "frame": [frame.width, frame.height]}

    def _t_bot_settings(self, a: dict[str, Any]) -> tuple[list[dict[str, Any]], dict[str, Any]]:
        values = a.get("values")
        link = self.link()
        if link is not None:
            bot_id = self.bot_id_of(self.bot_folder(a.get("id")))
            args: dict[str, Any] = {"id": bot_id}
            if isinstance(values, dict):
                args["values"] = values
            answer = link.call_json("bot_settings", args)
            return [_text(json.dumps(answer, ensure_ascii=False, default=str))], {"id": bot_id,
                                                                                  "source": "astra_qt",
                                                                                  "settings": answer}
        if values is None:
            if self.host is not None:
                structured = {"values": self.host.settings, "schema": self.host.settings_schema(),
                              "running": self.host.running, "next": "bot_settings"}
            else:
                folder = self.bot_folder(a.get("id"))
                manifest, problems, _ = project_mod.read_manifest(folder)
                if manifest is None:
                    raise ToolError("bad_manifest", "; ".join(problems), problems=problems)
                structured = {"values": manifest.defaults(), "running": False, "next": "bot_start",
                              "schema": [dict({"key": s.key, "type": s.type, "label": s.label, "default": s.default,
                                               "value": s.default},
                                              **({"help": s.help} if s.help else {}),
                                              **{k: getattr(s, k) for k in ("min", "max", "step")
                                                 if getattr(s, k) is not None},
                                              **({"options": s.options} if s.options else {}))
                                         for s in manifest.settings]}
            return [_text(json.dumps(structured, ensure_ascii=False, default=str))], structured
        if not isinstance(values, dict):
            raise ToolError("bad_params", "values — объект {ключ: значение}.")
        if self.host is None or not self.host.running:
            raise ToolError("not_running", "Бот не запущен: настройки меняются на ходу.", next_tool="bot_start")
        merged = self.host.set_settings(dict(values))
        structured = {"values": merged, "schema": self.host.settings_schema(), "changed": sorted(values),
                      "running": True}
        return [_text(json.dumps(merged, ensure_ascii=False, default=str))], structured

    # ------------------------------------------------------------ JSON-RPC
    def handle(self, msg: dict[str, Any]) -> dict[str, Any] | None:
        method = msg.get("method")
        mid = msg.get("id")
        params = msg.get("params") or {}
        if mid is None:
            return None  # notification
        if method == "initialize":
            asked = params.get("protocolVersion")
            version = asked if asked in PROTOCOL_VERSIONS else PROTOCOL_VERSIONS[0]
            return self._ok(mid, {
                "protocolVersion": version,
                "capabilities": {"tools": {"listChanged": False}, "resources": {"listChanged": False},
                                 "prompts": {"listChanged": False}},
                "serverInfo": {"name": "astra-bot", "version": SDK_VERSION}, "instructions": INSTRUCTIONS})
        if method == "ping":
            return self._ok(mid, {})
        if method == "tools/list":
            return self._ok(mid, {"tools": TOOLS})
        if method == "resources/list":
            return self._ok(mid, {"resources": mcp_docs.resources()})
        if method == "resources/templates/list":
            return self._ok(mid, {"resourceTemplates": [
                {"uriTemplate": "astra://docs/{topic}", "name": "docs", "title": "Руководство разработчика",
                 "mimeType": "text/markdown"},
                {"uriTemplate": "astra://examples/{name}/{file}", "name": "examples", "title": "Примеры ботов"}]})
        if method == "resources/read":
            try:
                return self._ok(mid, {"contents": mcp_docs.read_resource(str(params.get("uri") or ""))})
            except Exception as exc:  # noqa: BLE001 - resources answer with a JSON-RPC error, not a tool error
                error = as_tool_error(exc)
                return {"jsonrpc": "2.0", "id": mid,
                        "error": {"code": -32002, "message": error.message, "data": error.payload()}}
        if method == "prompts/list":
            return self._ok(mid, {"prompts": mcp_docs.PROMPTS})
        if method == "prompts/get":
            try:
                return self._ok(mid, mcp_docs.prompt(str(params.get("name") or ""),
                                                     dict(params.get("arguments") or {})))
            except Exception as exc:  # noqa: BLE001
                error = as_tool_error(exc)
                return {"jsonrpc": "2.0", "id": mid,
                        "error": {"code": -32602, "message": error.message, "data": error.payload()}}
        if method == "tools/call":
            try:
                with self._lock:
                    content, structured = self.call_tool(str(params.get("name")), dict(params.get("arguments") or {}))
                result: dict[str, Any] = {"content": content, "isError": False}
                if structured is not None:
                    result["structuredContent"] = structured
                return self._ok(mid, result)
            except Exception as exc:  # noqa: BLE001 - every failure goes back to the agent as {code,message,hint,next}
                error = as_tool_error(exc)
                payload = error.payload()
                return self._ok(mid, {"content": [_text(error.as_text())], "structuredContent": payload,
                                      "isError": True})
        return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32601, "message": f"unknown method {method}"}}

    @staticmethod
    def _ok(mid: Any, result: dict[str, Any]) -> dict[str, Any]:
        return {"jsonrpc": "2.0", "id": mid, "result": result}

    def close(self) -> None:
        if self.host is not None and self.host.running:
            self.host.stop("app_exit", timeout=10)
        if self._backend is not None:
            self._backend.close()


def serve(adb: str | None = None, device: str | None = None, bot: str | None = None) -> int:
    server = McpServer(adb, device, bot)
    out = sys.stdout.buffer
    sys.stdout = sys.stderr
    try:
        for raw in sys.stdin.buffer:
            raw = raw.strip()
            if not raw:
                continue
            try:
                msg = json.loads(raw)
            except ValueError:
                continue
            reply = server.handle(msg) if isinstance(msg, dict) else None
            if reply is not None:
                out.write(json.dumps(reply, ensure_ascii=False).encode("utf-8") + b"\n")
                out.flush()
    finally:
        server.close()
    return 0
