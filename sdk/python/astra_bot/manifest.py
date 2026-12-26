"""astra-bot.json: the bot manifest (docs/dev/02-manifest.md).

One file in the bot folder describes the bot for Astra Qt: id, name, version, entry point, game packages,
permissions, settings (Astra Qt draws the settings form from it), start modes, status labels and the version
history (`changelog`: what changed, the player sees it before he updates).
The `workspace` block (heroes, queue, images, actions — docs/WORKSPACE.md) is read by workspace_schema.py.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
import json
from pathlib import Path
import re
from typing import Any

from .errors import ManifestError
from .hours import Limits, read_limits
from .workspace_schema import Workspace, check_image, parse as parse_workspace

MANIFEST_NAME = "astra-bot.json"
FORMAT = "astra-bot"
FORMAT_VERSION = 1

ID_RE = re.compile(r"^[a-z0-9][a-z0-9._-]{2,63}$")
VERSION_RE = re.compile(r"^\d+\.\d+\.\d+(?:[-+][0-9A-Za-z.-]+)?$")
KEY_RE = re.compile(r"^[a-z][a-z0-9_]{0,39}$")
PACKAGE_RE = re.compile(r"^[A-Za-z][A-Za-z0-9_]*(?:\.[A-Za-z][A-Za-z0-9_]*)+$")

# Permission -> what the user is told before the first run.
PERMISSIONS: dict[str, str] = {
    "adb": "прямой доступ к ADB устройства (бот сам управляет телефоном или эмулятором)",
    "files": "отправка файлов из папки бота на телефон",
    "bridge": "подключение к мосту в игре разработчика (Astra Game Bridge)",
    "network": "бот сообщает, что сам выходит в интернет; Astra Qt этого не ограничивает и не проверяет",
    "app.profile": "управление игрой клавишами и мышью: бот нажимает кнопки и поворачивает камеру по раскладке кнопок, своей или вашей",
    "app.macros": "запуск ваших макросов",
    "app.record": "запись видео с телефона",
    "app.ai": "вопросы вашему ИИ (платит ваш счёт у провайдера)",
    "app.ui": "свои панели и отладочные фигуры в окне Astra Qt",
}
SETTING_TYPES = ("bool", "int", "float", "choice", "text")
ORIENTATIONS = ("landscape", "portrait", "any")
SCREEN_SCALES = ("short", "width", "height", "auto")
#: кому доступен бот в каталоге: «paid» — тарифам Astra Qt, «all» — всем, без часов (docs/dev/10-plan-and-hours.md)
ACCESS = ("paid", "all")
SETTING_SCOPES = ("hero", "device")
LANGUAGES = ("en", "de", "es", "pt_BR")
#: языки записи «changelog»: русский — исходный, остальные как в i18n
CHANGELOG_LANGUAGES = ("ru", *LANGUAGES)
KNOWN_TOP_LEVEL = {
    "format", "format_version", "id", "name", "version", "author", "description", "game", "entry", "sdk",
    "permissions", "settings", "modes", "status_fields", "screen", "limits", "i18n", "homepage", "min_host",
    "icon", "cover", "workspace", "layout", "changelog", "access", "$schema",
}
MAX_SETTINGS = 120
#: hosts before WORKSPACE_HOST accept only this many settings and no `workspace` block
OLD_MAX_SETTINGS = 40
WORKSPACE_HOST = (1, 5, 0)
MAX_FPS = 30
DEFAULT_MAX_FPS = 4
MAX_CHANGELOG = 100
MAX_CHANGE_LINES = 20
MAX_CHANGE_LINE = 300


@dataclass
class Setting:
    key: str
    type: str
    label: str
    default: Any
    help: str = ""
    min: float | None = None
    max: float | None = None
    step: float | None = None
    options: list[dict[str, Any]] = field(default_factory=list)
    max_length: int = 200
    group: str = ""                                   # heading of a group in the form
    unit: str = ""                                    # unit after a number ("с", "%")
    depends_on: dict[str, Any] = field(default_factory=dict)
    scopes: list[str] = field(default_factory=list)   # "hero", "device": a value of its own
    restart: bool = False
    secret: bool = False

    def coerce(self, value: Any) -> Any:
        """Value from the host or the command line -> typed, clamped value (falls back to the default)."""
        try:
            if self.type == "bool":
                if isinstance(value, str):
                    return value.strip().lower() in ("1", "true", "yes", "on", "да")
                return bool(value)
            if self.type in ("int", "float"):
                if isinstance(value, bool):
                    raise ValueError
                number: float = float(value)
                if self.min is not None:
                    number = max(number, float(self.min))
                if self.max is not None:
                    number = min(number, float(self.max))
                return int(round(number)) if self.type == "int" else number
            if self.type == "choice":
                values = [o["value"] for o in self.options]
                if value in values:
                    return value
                text = str(value)
                for v in values:
                    if str(v) == text:
                        return v
                return self.default
            return str(value)[: self.max_length]
        except (TypeError, ValueError):
            return self.default


@dataclass
class Mode:
    id: str
    title: str
    sub: str = ""
    image: str = ""


@dataclass
class Change:
    """Одна запись «changelog»: что изменилось в этой версии бота (docs/dev/06-publishing.md)."""
    version: str
    date: str = ""                                               # YYYY-MM-DD, может не быть
    texts: dict[str, list[str]] = field(default_factory=dict)    # язык -> строки «что изменилось»


@dataclass
class Manifest:
    folder: Path
    raw: dict[str, Any]
    id: str
    name: str
    version: str
    author: str
    description: str
    entry_kind: str                 # "python" or "exe"
    entry: str                      # path relative to the folder
    game_title: str = ""
    game_packages: list[str] = field(default_factory=list)
    require_foreground: bool = False
    sdk: str = ""
    permissions: list[str] = field(default_factory=list)
    settings: list[Setting] = field(default_factory=list)
    modes: list[Mode] = field(default_factory=list)
    status_fields: list[dict[str, str]] = field(default_factory=list)
    base_width: int = 0
    base_height: int = 0
    orientation: str = "any"
    screen_scale: str | float = "short"                         # self.screen: как растёт интерфейс игры
    aspect: tuple[float, float] | None = None                  # какие экраны бот умеет, длинная сторона к короткой
    max_fps: int = DEFAULT_MAX_FPS
    limits: Limits | None = None
    access: str = "paid"             # «paid» или «all»: бесплатно для всех
    icon: str = ""
    cover: str = ""
    min_host: str = ""
    layout: str = ""                 # файл раскладки кнопок для self.keys и self.mouse
    workspace: Workspace | None = None
    i18n: dict[str, dict[str, str]] = field(default_factory=dict)
    changelog: list[Change] = field(default_factory=list)   # что изменилось, новая версия первой

    @property
    def entry_path(self) -> Path:
        return self.folder / self.entry

    def translate(self, text: str, language: str) -> str:
        """Строку манифеста — на язык приложения (docs/WORKSPACE.md, раздел 2).

        Нет перевода — английский, нет и его — сама строка. Для русского запасного языка нет: исходники русские.
        """
        for code in (language,) if language == "ru" else (language, "en"):
            word = (self.i18n.get(code) or {}).get(text)
            if word is not None:
                return str(word)
        return text

    def setting(self, key: str) -> Setting | None:
        return next((s for s in self.settings if s.key == key), None)

    def defaults(self) -> dict[str, Any]:
        return {s.key: s.default for s in self.settings}

    def coerce_settings(self, values: dict[str, Any] | None) -> dict[str, Any]:
        """Full settings dict: defaults overlaid with known keys from `values` (unknown keys are dropped)."""
        result = self.defaults()
        for key, value in (values or {}).items():
            s = self.setting(key)
            if s is not None:
                result[key] = s.coerce(value)
        return result

    def default_mode(self) -> str:
        return self.modes[0].id if self.modes else ""


def _text(data: dict[str, Any], key: str, problems: list[str], *, required: bool, limit: int) -> str:
    value = data.get(key, "")
    if value is None:
        value = ""
    if not isinstance(value, str):
        problems.append(f"«{key}» должно быть строкой")
        return ""
    value = value.strip()
    if required and not value:
        problems.append(f"нет поля «{key}»")
    if len(value) > limit:
        problems.append(f"«{key}» длиннее {limit} символов")
    return value


def _read_layout(folder: Path, value: Any, permissions: Any, problems: list[str], warnings: list[str]) -> str:
    """Поле `layout`: файл внутри папки бота, который разберёт controls.Layout."""
    if value is None:
        return ""
    if not isinstance(value, str) or not value.strip():
        problems.append("«layout» — путь к файлу раскладки внутри папки бота")
        return ""
    path = (folder / value).resolve()
    if ":" in value or folder.resolve() not in path.parents:
        problems.append("«layout»: файл должен лежать внутри папки бота")
        return ""
    if "app.profile" not in (permissions if isinstance(permissions, list) else []):
        problems.append("«layout» требует разрешение app.profile")
    from .controls import SUPPORTED, Layout, read_layout
    try:
        layout = Layout(read_layout(path))
    except ValueError as exc:
        problems.append(f"«layout»: {exc}")
        return ""
    problems.extend(f"«layout»: {text}" for text in layout.problems)
    foreign = sorted({kind for kind, _ in layout.keys.values()} - set(SUPPORTED))
    if foreign:
        warnings.append(f"«layout»: кнопки {', '.join(foreign)} из бота не нажимаются (прицел и макросы есть только в профиле пользователя)")
    return value.replace("\\", "/")


def _numbers(version: str) -> tuple[int, int, int]:
    """Три числа версии для сравнения: «1.2.0-beta.1» — это 1.2.0."""
    head = re.split(r"[-+]", version, maxsplit=1)[0]
    parts = [int(p) for p in head.split(".")[:3]]
    return parts[0], parts[1], parts[2]


def _change_lines(value: Any, where: str, language: str, problems: list[str]) -> list[str]:
    """Строки «что изменилось» одного языка: от 1 до MAX_CHANGE_LINES непустых строк."""
    if not isinstance(value, list) or not 1 <= len(value) <= MAX_CHANGE_LINES:
        problems.append(f"{where}: «{language}» — список из 1–{MAX_CHANGE_LINES} строк, по строке на изменение")
        return []
    lines: list[str] = []
    for text in value:
        if not isinstance(text, str) or not text.strip():
            problems.append(f"{where}: «{language}» — строки без пустых")
            return []
        if len(text.strip()) > MAX_CHANGE_LINE:
            problems.append(f"{where}: «{language}» — строка длиннее {MAX_CHANGE_LINE} символов")
            return []
        lines.append(text.strip())
    return lines


def _read_changelog(value: Any, version: str, problems: list[str], warnings: list[str]) -> list[Change]:
    """Поле `changelog`: что изменилось в каждой версии бота, новая версия первой."""
    if value is None:
        return []
    if not isinstance(value, list):
        problems.append("«changelog» — список записей, новая версия первой")
        return []
    if len(value) > MAX_CHANGELOG:
        problems.append(f"«changelog»: не больше {MAX_CHANGELOG} записей")
        value = value[:MAX_CHANGELOG]
    changes: list[Change] = []
    for i, item in enumerate(value):
        if not isinstance(item, dict):
            problems.append(f"«changelog»[{i}]: должно быть объектом")
            continue
        raw_version = item.get("version")
        if not isinstance(raw_version, str) or not VERSION_RE.match(raw_version):
            problems.append(f"«changelog»[{i}]: «version» — формат 1.0.0")
            continue
        where = f"«changelog»[{i}] ({raw_version})"
        for key in sorted(set(item) - {"version", "date"} - set(CHANGELOG_LANGUAGES)):
            warnings.append(f"{where}: неизвестное поле «{key}» будет проигнорировано")
        change = Change(version=raw_version)
        raw_date = item.get("date")
        if raw_date is not None:
            text = raw_date.strip() if isinstance(raw_date, str) else ""
            if re.fullmatch(r"\d{4}-\d{2}-\d{2}", text):
                try:
                    change.date = date.fromisoformat(text).isoformat()
                except ValueError:
                    change.date = ""
            if not change.date:
                problems.append(f"{where}: «date» — настоящая дата в формате 2026-12-26")
        for language in CHANGELOG_LANGUAGES:
            if item.get(language) is not None:
                lines = _change_lines(item[language], where, language, problems)
                if lines:
                    change.texts[language] = lines
        if all(item.get(language) is None for language in ("ru", "en")):
            problems.append(f"{where}: нужен текст на русском («ru») или английском («en»)")
        if _numbers(raw_version) > _numbers(version):
            warnings.append(f"«changelog»: версия {raw_version} больше версии бота {version}")
        changes.append(change)
    for older, newer in zip(changes, changes[1:]):      # новая версия первой, строго по убыванию
        if _numbers(older.version) == _numbers(newer.version):
            problems.append(f"«changelog»: версия {newer.version} повторяется")
        elif _numbers(older.version) < _numbers(newer.version):
            problems.append(f"«changelog»: записи идут от новой версии к старой, "
                            f"а {older.version} стоит выше {newer.version}")
    return changes


def changelog_gap(version: str, changelog: list[Change]) -> str:
    """Совет автору, который ведёт «changelog»: чего нет для текущей версии бота; "" — советовать нечего.

    Поле по желанию: без него ни `check --strict`, ни `pack()` ничего не говорят, а совет никогда не мешает.
    """
    if not changelog:
        return ""
    entry = next((c for c in changelog if c.version == version), None)
    if entry is None:
        return f"в «changelog» нет записи для версии {version}: игрок не увидит, что в ней изменилось"
    names = {"ru": "русском («ru»)", "en": "английском («en»)"}
    missing = [names[language] for language in ("ru", "en") if not entry.texts.get(language)]
    if missing:
        return (f"в записи «changelog» для версии {version} нет текста на {' и '.join(missing)}: "
                "эти игроки увидят её на другом языке")
    return ""


def _host_before(min_host: str, version: tuple[int, int, int]) -> bool:
    """True, пока `min_host` пуст или меньше этой версии хоста."""
    if not min_host:
        return True
    parts = tuple(int(p) for p in min_host.split(".")[:3])
    return parts < version


def _setting_extras(s: Setting, where: str, item: dict[str, Any], problems: list[str],
                    warnings: list[str]) -> None:
    """Поля формы из SDK 1.3.0: group, unit, depends_on, scopes, restart, secret (docs/WORKSPACE.md)."""
    group = item.get("group")
    if group is not None:
        if not isinstance(group, str) or len(group) > 40:
            problems.append(f"{where} ({s.key}): «group» — строка до 40 символов")
        else:
            s.group = group.strip()
    unit = item.get("unit")
    if unit is not None:
        if not isinstance(unit, str) or len(unit) > 10:
            problems.append(f"{where} ({s.key}): «unit» — строка до 10 символов")
        else:
            s.unit = unit.strip()
    depends = item.get("depends_on")
    if depends is not None:
        if not isinstance(depends, dict) or not depends:
            problems.append(f"{where} ({s.key}): «depends_on» — {{\"ключ\": значение}} или {{\"ключ\": [значения]}}")
        else:
            s.depends_on = {str(k): v for k, v in depends.items()}
    scopes = item.get("scopes")
    if scopes is not None:
        if not isinstance(scopes, list):
            problems.append(f"{where} ({s.key}): «scopes» — список из {', '.join(SETTING_SCOPES)}")
        else:
            for scope in scopes:
                if scope not in SETTING_SCOPES:
                    problems.append(f"{where} ({s.key}): «scopes» — {', '.join(SETTING_SCOPES)}, а не {scope!r}")
                elif scope not in s.scopes:
                    s.scopes.append(str(scope))
    for flag in ("restart", "secret"):
        value = item.get(flag)
        if value is None:
            continue
        if not isinstance(value, bool):
            problems.append(f"{where} ({s.key}): «{flag}» — true или false")
        else:
            setattr(s, flag, value)
    if s.secret and s.type != "text":
        problems.append(f"{where} ({s.key}): «secret» бывает только у настройки типа «text»")
        s.secret = False
    if s.unit and s.type not in ("int", "float"):
        warnings.append(f"{where} ({s.key}): «unit» показывается только у чисел")


def _setting(index: int, item: Any, problems: list[str], warnings: list[str],
             folder: Path | None = None) -> Setting | None:
    where = f"settings[{index}]"
    if not isinstance(item, dict):
        problems.append(f"{where}: должно быть объектом")
        return None
    key = item.get("key")
    if not isinstance(key, str) or not KEY_RE.match(key):
        problems.append(f"{where}: «key» — латиница в нижнем регистре, цифры и _, до 40 символов")
        return None
    kind = item.get("type")
    if kind not in SETTING_TYPES:
        problems.append(f"{where} ({key}): «type» — одно из {', '.join(SETTING_TYPES)}")
        return None
    label = item.get("label") or key
    if not isinstance(label, str) or len(label) > 60:
        problems.append(f"{where} ({key}): «label» — строка до 60 символов")
        label = key
    help_text = item.get("help") or ""
    if not isinstance(help_text, str) or len(help_text) > 300:
        problems.append(f"{where} ({key}): «help» — строка до 300 символов")
        help_text = ""
    s = Setting(key=key, type=kind, label=label, default=None, help=help_text)
    _setting_extras(s, where, item, problems, warnings)
    if kind in ("int", "float"):
        for bound in ("min", "max", "step"):
            if bound in item and item[bound] is not None:
                if isinstance(item[bound], bool) or not isinstance(item[bound], (int, float)):
                    problems.append(f"{where} ({key}): «{bound}» должно быть числом")
                else:
                    setattr(s, bound, item[bound])
        if s.min is not None and s.max is not None and s.min > s.max:
            problems.append(f"{where} ({key}): min больше max")
        if s.step is not None and s.step <= 0:
            problems.append(f"{where} ({key}): «step» больше нуля")
            s.step = None
    if kind == "choice":
        options = item.get("options")
        if not isinstance(options, list) or not options:
            problems.append(f"{where} ({key}): у выбора нужен непустой список «options»")
            return None
        seen = set()
        for o in options:
            image = None
            if isinstance(o, dict) and "value" in o:
                value, olabel = o["value"], o.get("label", str(o["value"]))
                image = o.get("image")
            elif isinstance(o, (str, int, float)) and not isinstance(o, bool):
                value, olabel = o, str(o)
            else:
                problems.append(f"{where} ({key}): вариант {o!r} — строка, число или {{value, label}}")
                continue
            if not isinstance(value, (str, int, float, bool)):
                problems.append(f"{where} ({key}): «value» варианта — строка, число или true/false, "
                                f"а не {type(value).__name__}")
                continue
            if value in seen:
                problems.append(f"{where} ({key}): вариант {value!r} повторяется")
                continue
            seen.add(value)
            option: dict[str, Any] = {"value": value, "label": str(olabel)[:60]}
            if image is not None:
                option["image"] = check_image(folder, image, f"{where} ({key}): «image» варианта {value!r}",
                                              problems, warnings)
            s.options.append(option)
        if not s.options:
            return None
    if kind == "text":
        limit = item.get("max_length", 200)
        if not isinstance(limit, int) or isinstance(limit, bool) or not 1 <= limit <= 2000:
            problems.append(f"{where} ({key}): «max_length» — число от 1 до 2000")
        else:
            s.max_length = limit
    if "default" not in item:
        problems.append(f"{where} ({key}): нет «default»")
        s.default = {"bool": False, "int": 0, "float": 0.0, "choice": s.options[0]["value"] if s.options else "",
                     "text": ""}[kind]
        return s
    default = item["default"]
    ok = {
        "bool": isinstance(default, bool),
        "int": isinstance(default, int) and not isinstance(default, bool),
        "float": isinstance(default, (int, float)) and not isinstance(default, bool),
        "choice": any(o["value"] == default for o in s.options),
        "text": isinstance(default, str),
    }[kind]
    if not ok:
        problems.append(f"{where} ({key}): «default» не подходит к типу {kind}")
        s.default = {"bool": False, "int": 0, "float": 0.0, "choice": s.options[0]["value"] if s.options else "",
                     "text": ""}[kind]
        s.default = s.coerce(default)
    else:
        s.default = float(default) if kind == "float" else default
        if kind in ("int", "float") and s.coerce(default) != s.default:
            problems.append(f"{where} ({key}): «default» вне min..max")
    return s


def validate(data: Any, folder: Path | None = None) -> tuple[Manifest | None, list[str], list[str]]:
    """Check a parsed manifest. Returns (manifest or None, problems, warnings). Problems block a run, warnings don't."""
    problems: list[str] = []
    warnings: list[str] = []
    if not isinstance(data, dict):
        return None, ["манифест должен быть JSON-объектом"], warnings
    if data.get("format") != FORMAT:
        problems.append(f"«format» должно быть \"{FORMAT}\"")
    if data.get("format_version") != FORMAT_VERSION:
        problems.append(f"«format_version» должно быть {FORMAT_VERSION}")
    for key in sorted(set(data) - KNOWN_TOP_LEVEL):
        warnings.append(f"неизвестное поле «{key}» будет проигнорировано")

    bot_id = data.get("id")
    if not isinstance(bot_id, str) or not ID_RE.match(bot_id):
        problems.append("«id»: 3–64 символа, a-z 0-9 . - _ (например, \"nick.coin-farm\")")
        bot_id = ""
    name = _text(data, "name", problems, required=True, limit=60)
    version = data.get("version")
    if not isinstance(version, str) or not VERSION_RE.match(version):
        problems.append("«version»: формат 1.0.0")
        version = "0.0.0"
    author_raw = data.get("author")
    if isinstance(author_raw, dict):
        author = _text(author_raw, "name", problems, required=True, limit=60)
        _text(author_raw, "contact", problems, required=False, limit=120)
    elif isinstance(author_raw, str) and author_raw.strip():
        author = author_raw.strip()[:60]
    else:
        problems.append("нет поля «author» ({\"name\": \"...\"})")
        author = ""
    description = _text(data, "description", problems, required=False, limit=500)

    entry_kind, entry = "", ""
    entry_raw = data.get("entry")
    if isinstance(entry_raw, dict) and len(entry_raw) == 1:
        entry_kind, entry = next(iter(entry_raw.items()))
    if entry_kind not in ("python", "exe") or not isinstance(entry, str) or not entry:
        problems.append("«entry»: {\"python\": \"main.py\"} или {\"exe\": \"bot.exe\"}")
        entry_kind, entry = "", ""
    else:
        rel = Path(entry)
        if rel.is_absolute() or ".." in rel.parts:
            problems.append("«entry»: путь внутри папки бота")
        elif entry_kind == "python" and rel.suffix != ".py":
            problems.append("«entry.python»: файл .py")
        elif entry_kind == "exe" and rel.suffix.lower() != ".exe":
            problems.append("«entry.exe»: файл .exe")
        elif folder is not None and not (folder / rel).is_file():
            problems.append(f"нет файла {entry}")

    game_title, packages, require_foreground = "", [], False
    game = data.get("game")
    if game is not None:
        if not isinstance(game, dict):
            problems.append("«game» должно быть объектом")
        else:
            game_title = _text(game, "title", problems, required=False, limit=60)
            raw_packages = game.get("packages", [])
            if isinstance(raw_packages, str):
                raw_packages = [raw_packages]
            if not isinstance(raw_packages, list):
                problems.append("«game.packages» — список пакетов Android")
                raw_packages = []
            for p in raw_packages:
                if isinstance(p, str) and PACKAGE_RE.match(p):
                    packages.append(p)
                else:
                    problems.append(f"«game.packages»: {p!r} не похож на пакет Android (com.example.game)")
            require_foreground = bool(game.get("require_foreground", bool(packages)))
            if require_foreground and not packages:
                problems.append("«game.require_foreground» требует «game.packages»")

    permissions: list[str] = []
    raw_permissions = data.get("permissions", [])
    if not isinstance(raw_permissions, list):
        problems.append("«permissions» — список")
        raw_permissions = []
    for p in raw_permissions:
        if p not in PERMISSIONS:
            problems.append(f"неизвестное разрешение {p!r}; есть: {', '.join(PERMISSIONS)}")
        elif p not in permissions:
            permissions.append(p)

    settings: list[Setting] = []
    raw_settings = data.get("settings", [])
    if not isinstance(raw_settings, list):
        problems.append("«settings» — список")
        raw_settings = []
    if len(raw_settings) > MAX_SETTINGS:
        problems.append(f"не больше {MAX_SETTINGS} настроек")
    for i, item in enumerate(raw_settings[:MAX_SETTINGS]):
        s = _setting(i, item, problems, warnings, folder)
        if s is None:
            continue
        if any(x.key == s.key for x in settings):
            problems.append(f"настройка «{s.key}» повторяется")
            continue
        settings.append(s)
    for s in settings:
        for key in s.depends_on:
            if not any(x.key == key for x in settings):
                problems.append(f"настройка «{s.key}»: «depends_on» ссылается на несуществующую настройку «{key}»")

    modes: list[Mode] = []
    raw_modes = data.get("modes", [])
    if not isinstance(raw_modes, list):
        problems.append("«modes» — список")
        raw_modes = []
    for i, m in enumerate(raw_modes):
        if not isinstance(m, dict) or not isinstance(m.get("id"), str) or not KEY_RE.match(m["id"]):
            problems.append(f"modes[{i}]: нужен «id» (латиница, цифры, _) и «title»")
            continue
        if any(x.id == m["id"] for x in modes):
            problems.append(f"режим «{m['id']}» повторяется")
            continue
        image = check_image(folder, m["image"], f"modes[{i}].image", problems, warnings) if m.get("image") else ""
        modes.append(Mode(id=m["id"], title=str(m.get("title") or m["id"])[:60], sub=str(m.get("sub") or "")[:200],
                          image=image))

    status_fields: list[dict[str, str]] = []
    for i, f in enumerate(data.get("status_fields", []) if isinstance(data.get("status_fields", []), list) else []):
        if isinstance(f, dict) and isinstance(f.get("key"), str) and f["key"]:
            if any(x["key"] == f["key"] for x in status_fields):
                # Только предупреждение: такие боты уже ходят, и Astra Qt их принимает.
                warnings.append(f"status_fields[{i}]: поле «{f['key']}» повторяется, второе не показывается")
                continue
            status_fields.append({"key": f["key"], "label": str(f.get("label") or f["key"])[:40],
                                  "unit": str(f.get("unit") or "")[:10]})
        else:
            problems.append(f"status_fields[{i}]: нужен «key»")

    base_width = base_height = 0
    orientation = "any"
    max_fps = DEFAULT_MAX_FPS
    screen_scale: str | float = "short"
    aspect: tuple[float, float] | None = None
    screen = data.get("screen")
    if screen is not None:
        if not isinstance(screen, dict):
            problems.append("«screen» должно быть объектом")
        else:
            base_width = screen.get("base_width", 0)
            base_height = screen.get("base_height", 0)
            if not all(isinstance(v, int) and not isinstance(v, bool) and 0 <= v <= 10000
                       for v in (base_width, base_height)):
                problems.append("«screen.base_width/base_height» — целые числа в пикселях")
                base_width = base_height = 0
            elif (base_width > 0) != (base_height > 0):
                problems.append("«screen.base_width» и «screen.base_height» задают вместе: или оба, или ни одного")
                base_width = base_height = 0
            orientation = screen.get("orientation", "any")
            if orientation not in ORIENTATIONS:
                problems.append(f"«screen.orientation» — одно из {', '.join(ORIENTATIONS)}")
                orientation = "any"
            if orientation in ("landscape", "portrait") and base_width != base_height and (base_width > base_height) != (orientation == "landscape"):
                warnings.append(f"«screen»: orientation — {orientation}, а снимок {base_width}x{base_height} повёрнут иначе; "
                                "проверьте, не перепутаны ли base_width и base_height")
            if screen.get("max_fps") is not None:
                max_fps = screen["max_fps"]
                if isinstance(max_fps, bool) or not isinstance(max_fps, int) or not 1 <= max_fps <= MAX_FPS:
                    problems.append(f"«screen.max_fps» — целое число от 1 до {MAX_FPS}")
                    max_fps = DEFAULT_MAX_FPS
            if screen.get("scale") is not None:
                value = screen["scale"]
                number = isinstance(value, (int, float)) and not isinstance(value, bool) and 0 <= value <= 1
                if value in SCREEN_SCALES or number:
                    screen_scale = value
                else:
                    problems.append(f"«screen.scale» — {', '.join(SCREEN_SCALES)} или число от 0 (по ширине) до 1 (по высоте)")
            if screen.get("aspect") is not None:
                value = screen["aspect"]
                if (isinstance(value, list) and len(value) == 2 and all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in value)
                        and 1 <= value[0] <= value[1] <= 5):
                    aspect = (float(value[0]), float(value[1]))
                else:
                    problems.append("«screen.aspect» — от и до, длинная сторона к короткой, например [1.77, 2.4]")

    limits = read_limits(data.get("limits"), problems, warnings)
    access = data.get("access", "paid")
    if access not in ACCESS:
        problems.append("«access» — «paid» (по тарифам) или «all» (бесплатно для всех)")
        access = "paid"
    if access == "all" and limits is not None:
        warnings.append("«access»: «all» — бот бесплатный для всех, часы из «limits» в каталоге считаться не будут")
    icon = check_image(folder, data["icon"], "«icon»", problems, warnings) if data.get("icon") else ""
    cover = check_image(folder, data["cover"], "«cover»", problems, warnings) if data.get("cover") else ""

    layout = _read_layout(folder, data.get("layout"), data.get("permissions"), problems, warnings)

    before_changelog = len(problems)
    changelog = _read_changelog(data.get("changelog"), version, problems, warnings)
    gap = changelog_gap(version, changelog)
    if gap and len(problems) == before_changelog:
        # Только совет: журнал изменений автор ведёт по желанию.
        # Про запись, которую не разобрали, уже сказано выше: второй раз о том же не пишем.
        warnings.append(gap)

    min_host = ""
    if data.get("min_host") is not None:
        raw_min_host = data["min_host"]
        if not isinstance(raw_min_host, str) or not re.match(r"^\d+\.\d+\.\d+$", raw_min_host.strip()):
            problems.append("«min_host»: формат 1.5.0")
        else:
            min_host = raw_min_host.strip()

    workspace: Workspace | None = None
    if data.get("workspace") is not None:
        workspace = parse_workspace(data["workspace"], Path(folder) if folder is not None else None,
                                    problems, warnings)
    if len(settings) > OLD_MAX_SETTINGS and _host_before(min_host, WORKSPACE_HOST):
        need = ".".join(str(v) for v in WORKSPACE_HOST)
        warnings.append(f"настроек больше {OLD_MAX_SETTINGS}: Astra Qt до {need} примет только первые "
                        f"{OLD_MAX_SETTINGS}; впишите \"min_host\": \"{need}\"")

    i18n: dict[str, dict[str, str]] = {}
    raw_i18n = data.get("i18n")
    if raw_i18n is not None:
        if not isinstance(raw_i18n, dict):
            problems.append("«i18n» — объект «язык → словарь переводов»")
        else:
            for language, words in raw_i18n.items():
                if language not in LANGUAGES:
                    problems.append(f"«i18n»: язык {language!r} не поддерживается; есть: {', '.join(LANGUAGES)}")
                elif not isinstance(words, dict):
                    problems.append(f"«i18n.{language}» — словарь «строка манифеста → перевод»")
                else:
                    i18n[language] = {str(k): str(v) for k, v in words.items()}

    if "adb" in permissions:
        warnings.append("разрешение «adb»: пользователь увидит предупреждение перед первым запуском")
    if "network" in permissions:
        warnings.append("разрешение «network»: при проверке для каталога нужно объяснить, куда и зачем бот ходит")

    if problems:
        return None, problems, warnings
    return Manifest(
        folder=Path(folder) if folder is not None else Path("."), raw=data, id=bot_id, name=name, version=version,
        author=author, description=description, entry_kind=entry_kind, entry=entry, game_title=game_title,
        game_packages=packages, require_foreground=require_foreground, sdk=str(data.get("sdk") or ""),
        permissions=permissions, settings=settings, modes=modes, status_fields=status_fields,
        base_width=base_width, base_height=base_height, orientation=orientation, max_fps=max_fps, limits=limits,
        screen_scale=screen_scale, aspect=aspect,
        access=access,
        icon=icon, cover=cover, min_host=min_host, layout=layout, workspace=workspace, i18n=i18n,
        changelog=changelog,
    ), problems, warnings


def read(folder: str | Path) -> tuple[Manifest | None, list[str], list[str]]:
    """Read and check `<folder>/astra-bot.json`."""
    folder = Path(folder).resolve()
    path = folder / MANIFEST_NAME
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except FileNotFoundError:
        return None, [f"нет файла {MANIFEST_NAME} в {folder}"], []
    except (OSError, ValueError) as exc:
        return None, [f"{MANIFEST_NAME}: {exc}"], []
    return validate(data, folder)


def load(folder: str | Path) -> Manifest:
    """Read the manifest or raise ManifestError with every problem."""
    manifest, problems, _ = read(folder)
    if manifest is None:
        raise ManifestError(problems)
    return manifest
