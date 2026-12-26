"""Блок `workspace` манифеста: коллекции, картинки, профили, очередь и действия (docs/WORKSPACE.md, раздел 2).

Разбор вынесен из manifest.py: правил здесь больше, чем во всём остальном манифесте, и они нужны ещё и хосту.
Схема версии 1. Версия больше — ошибка манифеста, неизвестные поля внутри — предупреждение.
"""
from __future__ import annotations

from dataclasses import dataclass, field
import json
from pathlib import Path
import re
import struct
from typing import Any

WORKSPACE_VERSION = 1
MAX_COLLECTIONS = 4
MAX_FIELDS = 24
MAX_OPTIONS = 32
MAX_IMAGES = 200
MAX_PROFILES = 32
MAX_ACTIONS = 16
MAX_ITEMS = 2000
MAX_COLLECTION_BYTES = 4 * 1024 * 1024
MAX_IMAGE_BYTES = 10 * 1024 * 1024
MIN_IMAGE_SIDE = 16
MAX_IMAGE_SIDE = 8192

KEY_RE = re.compile(r"^[a-z][a-z0-9_]{0,39}$")
SLOT_RE = re.compile(r"^[a-z0-9][a-z0-9._-]{0,63}$")
ITEM_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,47}$")

FIELD_TYPES = ("int", "float", "percent", "text", "choice", "bool")
FIELD_ROLES = ("level", "trophies")
IMAGE_KINDS = ("icon", "cover", "portrait", "badge")
ACTION_TABS = ("overview", "heroes", "queue", "history")
GOAL_TYPES = ("matches", "wins", "trophies", "time")
IMAGE_SUFFIXES = (".png", ".jpg", ".jpeg", ".webp")

WORKSPACE_KEYS = {"version", "collections", "images", "profiles", "series", "actions", "demo"}
COLLECTION_KEYS = {"id", "title", "singular", "source", "fields"}
FIELD_KEYS = {"key", "label", "type", "role", "unit", "filter", "options"}
IMAGE_KEYS = {"id", "title", "kind", "file"}
PROFILE_KEYS = {"id", "title", "sub", "image"}
SERIES_KEYS = {"collection", "goals"}
ACTION_KEYS = {"id", "title", "tab", "items", "confirm"}


# --------------------------------------------------------------- dataclasses
@dataclass
class Field:
    """Колонка коллекции: `level` / `trophies` в `role` приложение показывает особо."""
    key: str
    label: str
    type: str = "text"
    role: str = ""
    unit: str = ""
    filter: bool = False
    options: list[dict[str, Any]] = field(default_factory=list)


@dataclass
class Item:
    """Строка файла коллекции. `values` — только то, что бот знает; остального приложение не придумывает."""
    id: str
    name: str
    image: str = ""
    values: dict[str, Any] = field(default_factory=dict)


@dataclass
class Collection:
    id: str
    title: str
    singular: str = ""
    source: str = ""
    fields: list[Field] = field(default_factory=list)
    items: list[Item] = field(default_factory=list)

    def item(self, item_id: str) -> Item | None:
        return next((i for i in self.items if i.id == item_id), None)

    def column(self, key: str) -> Field | None:
        return next((f for f in self.fields if f.key == key), None)


@dataclass
class ImageSlot:
    id: str
    kind: str = "badge"
    title: str = ""
    file: str = ""


@dataclass
class Profile:
    id: str
    title: str
    sub: str = ""
    image: str = ""


@dataclass
class Action:
    """Кнопка на вкладке рабочего места; бот отвечает на неё из `on_action`."""
    id: str
    title: str
    tab: str = "overview"
    items: bool = False
    confirm: bool = False


@dataclass
class SeriesSpec:
    collection: str = ""
    goals: list[str] = field(default_factory=lambda: list(GOAL_TYPES))


@dataclass
class Workspace:
    version: int = WORKSPACE_VERSION
    collections: list[Collection] = field(default_factory=list)
    images: list[ImageSlot] = field(default_factory=list)
    profiles: list[Profile] = field(default_factory=list)
    series: SeriesSpec | None = None
    actions: list[Action] = field(default_factory=list)
    demo: str = ""

    def collection(self, collection_id: str) -> Collection | None:
        return next((c for c in self.collections if c.id == collection_id), None)

    def profile(self, profile_id: str) -> Profile | None:
        return next((p for p in self.profiles if p.id == profile_id), None)

    def action(self, action_id: str) -> Action | None:
        return next((a for a in self.actions if a.id == action_id), None)

    def image(self, slot_id: str) -> str:
        """Файл явно заданной картинки `images[]` (он важнее картинки элемента или профиля)."""
        slot = next((i for i in self.images if i.id == slot_id), None)
        return slot.file if slot is not None else ""


# -------------------------------------------------------------------- paths
def safe_path(folder: Path | None, value: Any, where: str, problems: list[str]) -> str:
    """Путь из манифеста -> путь внутри папки бота (или "" и запись в problems)."""
    if not isinstance(value, str) or not value.strip():
        problems.append(f"{where}: нужен путь к файлу внутри папки бота")
        return ""
    text = value.strip().replace("\\", "/")
    rel = Path(text)
    if rel.is_absolute() or ".." in rel.parts or text.startswith("/"):
        problems.append(f"{where}: путь должен быть внутри папки бота, без «..» и без диска")
        return ""
    if folder is not None:
        try:
            resolved = (folder / rel).resolve()
        except OSError:
            problems.append(f"{where}: путь не читается")
            return ""
        root = folder.resolve()
        if resolved != root and root not in resolved.parents:
            problems.append(f"{where}: путь ведёт за пределы папки бота (ссылка наружу)")
            return ""
    return rel.as_posix()


# ------------------------------------------------------------------- images
def image_size(data: bytes) -> tuple[int, int] | None:
    """(ширина, высота) из заголовка PNG, JPEG или WebP; None — формат не разобран."""
    try:
        if data[:8] == b"\x89PNG\r\n\x1a\n" and data[12:16] == b"IHDR":
            w, h = struct.unpack_from(">II", data, 16)
            return int(w), int(h)
        if data[:2] == b"\xff\xd8":
            i = 2
            while i + 9 < len(data):
                if data[i] != 0xFF:
                    i += 1
                    continue
                marker, length = data[i + 1], struct.unpack_from(">H", data, i + 2)[0]
                if 0xC0 <= marker <= 0xCF and marker not in (0xC4, 0xC8, 0xCC):
                    h, w = struct.unpack_from(">HH", data, i + 5)
                    return int(w), int(h)
                i += 2 + max(length, 2)
            return None
        if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
            chunk = data[12:16]
            if chunk == b"VP8X":
                w = int.from_bytes(data[24:27], "little") + 1
                h = int.from_bytes(data[27:30], "little") + 1
                return w, h
            if chunk == b"VP8 ":
                w, h = struct.unpack_from("<HH", data, 26)
                return int(w) & 0x3FFF, int(h) & 0x3FFF
            if chunk == b"VP8L":
                bits = int.from_bytes(data[21:25], "little")
                return (bits & 0x3FFF) + 1, ((bits >> 14) & 0x3FFF) + 1
    except (struct.error, IndexError, ValueError):
        return None
    return None


def check_image(folder: Path | None, value: Any, where: str, problems: list[str],
                warnings: list[str]) -> str:
    """Картинка манифеста. Путь наружу — ошибка; нет файла или он битый — только предупреждение и заглушка."""
    rel = safe_path(folder, value, where, problems)
    if not rel or folder is None:
        return rel
    path = folder / rel
    if Path(rel).suffix.lower() not in IMAGE_SUFFIXES:
        warnings.append(f"{where}: {rel} — ожидается PNG, JPEG или WebP, будет заглушка")
        return rel
    try:
        size = path.stat().st_size
    except OSError:
        warnings.append(f"{where}: нет файла {rel}, приложение покажет заглушку")
        return rel
    if size > MAX_IMAGE_BYTES:
        warnings.append(f"{where}: {rel} больше {MAX_IMAGE_BYTES // (1024 * 1024)} МБ, будет заглушка")
        return rel
    try:
        head = path.read_bytes()[:65536]
    except OSError:
        warnings.append(f"{where}: {rel} не читается, будет заглушка")
        return rel
    found = image_size(head)
    if found is None:
        warnings.append(f"{where}: {rel} не похож на PNG, JPEG или WebP, будет заглушка")
    elif not all(MIN_IMAGE_SIDE <= side <= MAX_IMAGE_SIDE for side in found):
        warnings.append(f"{where}: {rel} — {found[0]}×{found[1]}, сторона должна быть "
                        f"{MIN_IMAGE_SIDE}…{MAX_IMAGE_SIDE} точек, будет заглушка")
    return rel


# ------------------------------------------------------------------ helpers
def _known(data: dict[str, Any], keys: set[str], where: str, warnings: list[str]) -> None:
    for key in sorted(set(data) - keys):
        warnings.append(f"{where}: неизвестное поле «{key}» будет проигнорировано")


def _line(data: dict[str, Any], key: str, where: str, limit: int, problems: list[str], default: str = "") -> str:
    value = data.get(key, default)
    if value is None:
        return default
    if not isinstance(value, str):
        problems.append(f"{where}: «{key}» — строка")
        return default
    value = value.strip()
    if len(value) > limit:
        problems.append(f"{where}: «{key}» длиннее {limit} символов")
        return value[:limit]
    return value


def _flag(data: dict[str, Any], key: str, where: str, problems: list[str]) -> bool:
    value = data.get(key, False)
    if value is None:
        return False
    if not isinstance(value, bool):
        problems.append(f"{where}: «{key}» — true или false")
        return False
    return value


def _options(raw: Any, where: str, folder: Path | None, problems: list[str], warnings: list[str]
             ) -> list[dict[str, Any]]:
    if not isinstance(raw, list) or not raw:
        problems.append(f"{where}: у «choice» нужен непустой список «options»")
        return []
    options: list[dict[str, Any]] = []
    seen: set[str] = set()
    for i, item in enumerate(raw[:MAX_OPTIONS]):
        if isinstance(item, dict) and "value" in item:
            value, label, image = item["value"], item.get("label", item["value"]), item.get("image")
        elif isinstance(item, (str, int, float)) and not isinstance(item, bool):
            value, label, image = item, str(item), None
        else:
            problems.append(f"{where}.options[{i}]: строка, число или {{value, label}}")
            continue
        if str(value) in seen:
            problems.append(f"{where}.options[{i}]: вариант {value!r} повторяется")
            continue
        seen.add(str(value))
        option: dict[str, Any] = {"value": value, "label": str(label)[:60]}
        if image is not None:
            option["image"] = check_image(folder, image, f"{where}.options[{i}].image", problems, warnings)
        options.append(option)
    if len(raw) > MAX_OPTIONS:
        problems.append(f"{where}: не больше {MAX_OPTIONS} вариантов")
    return options


# ------------------------------------------------------------- collections
def _read_items(folder: Path | None, source: str, where: str, problems: list[str],
                warnings: list[str]) -> list[Item]:
    if folder is None or not source:
        return []
    path = folder / source
    try:
        size = path.stat().st_size
    except OSError:
        problems.append(f"{where}: нет файла {source}")
        return []
    if size > MAX_COLLECTION_BYTES:
        problems.append(f"{where}: {source} больше {MAX_COLLECTION_BYTES // (1024 * 1024)} МБ")
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as exc:
        problems.append(f"{where}: {source} не читается ({exc})")
        return []
    if not isinstance(data, dict) or not isinstance(data.get("items"), list):
        problems.append(f"{where}: {source} — объект {{\"version\": 1, \"items\": [...]}}")
        return []
    version = data.get("version", 1)
    if version != 1:
        problems.append(f"{where}: {source} — «version» должно быть 1")
        return []
    raw = data["items"]
    if len(raw) > MAX_ITEMS:
        problems.append(f"{where}: {source} — не больше {MAX_ITEMS} элементов")
        raw = raw[:MAX_ITEMS]
    items: list[Item] = []
    seen: set[str] = set()
    for i, row in enumerate(raw):
        place = f"{where}: {source}, элемент {i}"
        if not isinstance(row, dict) or not isinstance(row.get("id"), str) or not ITEM_RE.match(row["id"]):
            problems.append(f"{place}: «id» — латиница в нижнем регистре, цифры, _ и -, до 48 символов")
            continue
        if row["id"] in seen:
            problems.append(f"{place}: «{row['id']}» повторяется")
            continue
        seen.add(row["id"])
        values = row.get("values") if isinstance(row.get("values"), dict) else {}
        image = check_image(folder, row["image"], f"{place}.image", problems, warnings) if row.get("image") else ""
        items.append(Item(id=row["id"], name=str(row.get("name") or row["id"])[:60], image=image,
                          values=dict(values)))
    return items


def _collection(i: int, raw: Any, folder: Path | None, problems: list[str],
                warnings: list[str]) -> Collection | None:
    where = f"workspace.collections[{i}]"
    if not isinstance(raw, dict):
        problems.append(f"{where}: должно быть объектом")
        return None
    _known(raw, COLLECTION_KEYS, where, warnings)
    collection_id = raw.get("id")
    if not isinstance(collection_id, str) or not KEY_RE.match(collection_id):
        problems.append(f"{where}: «id» — латиница в нижнем регистре, цифры и _, до 40 символов")
        return None
    where = f"workspace.collections[{collection_id}]"
    title = _line(raw, "title", where, 40, problems, collection_id)
    singular = _line(raw, "singular", where, 40, problems)
    source = safe_path(folder, raw.get("source"), f"{where}.source", problems)
    fields: list[Field] = []
    raw_fields = raw.get("fields", [])
    if not isinstance(raw_fields, list):
        problems.append(f"{where}.fields: список колонок")
        raw_fields = []
    if len(raw_fields) > MAX_FIELDS:
        problems.append(f"{where}.fields: не больше {MAX_FIELDS} колонок")
    for j, item in enumerate(raw_fields[:MAX_FIELDS]):
        place = f"{where}.fields[{j}]"
        if not isinstance(item, dict):
            problems.append(f"{place}: должно быть объектом")
            continue
        _known(item, FIELD_KEYS, place, warnings)
        key = item.get("key")
        if not isinstance(key, str) or not KEY_RE.match(key):
            problems.append(f"{place}: «key» — латиница в нижнем регистре, цифры и _, до 40 символов")
            continue
        if any(f.key == key for f in fields):
            problems.append(f"{place}: колонка «{key}» повторяется")
            continue
        kind = item.get("type", "text")
        if kind not in FIELD_TYPES:
            problems.append(f"{place} ({key}): «type» — одно из {', '.join(FIELD_TYPES)}")
            continue
        role = item.get("role") or ""
        if role and role not in FIELD_ROLES:
            problems.append(f"{place} ({key}): «role» — {' или '.join(FIELD_ROLES)}")
            role = ""
        column = Field(key=key, label=_line(item, "label", place, 40, problems, key), type=kind, role=role,
                       unit=_line(item, "unit", place, 10, problems), filter=_flag(item, "filter", place, problems))
        if kind == "choice":
            column.options = _options(item.get("options"), f"{place} ({key})", folder, problems, warnings)
            if not column.options:
                continue
        if column.filter and kind not in ("choice", "bool"):
            warnings.append(f"{place} ({key}): «filter» работает у «choice» и «bool»")
            column.filter = False
        fields.append(column)
    items = _read_items(folder, source, where, problems, warnings)
    return Collection(id=collection_id, title=title, singular=singular, source=source, fields=fields, items=items)


# ------------------------------------------------------------------- parse
def parse(raw: Any, folder: Path | None, problems: list[str], warnings: list[str]) -> Workspace | None:
    """Проверить блок `workspace`. Возвращает Workspace (даже с предупреждениями) или None, если он сломан."""
    if not isinstance(raw, dict):
        problems.append("«workspace» должно быть объектом")
        return None
    _known(raw, WORKSPACE_KEYS, "workspace", warnings)
    version = raw.get("version", WORKSPACE_VERSION)
    if not isinstance(version, int) or isinstance(version, bool) or version < 1:
        problems.append("«workspace.version» — целое число, сейчас 1")
        return None
    if version > WORKSPACE_VERSION:
        problems.append(f"«workspace.version» {version}: этот SDK знает рабочее место версии {WORKSPACE_VERSION}")
        return None
    space = Workspace(version=version)

    raw_collections = raw.get("collections", [])
    if not isinstance(raw_collections, list):
        problems.append("«workspace.collections» — список")
        raw_collections = []
    if len(raw_collections) > MAX_COLLECTIONS:
        problems.append(f"«workspace.collections»: не больше {MAX_COLLECTIONS}")
    for i, item in enumerate(raw_collections[:MAX_COLLECTIONS]):
        collection = _collection(i, item, folder, problems, warnings)
        if collection is None:
            continue
        if space.collection(collection.id) is not None:
            problems.append(f"коллекция «{collection.id}» повторяется")
            continue
        space.collections.append(collection)

    raw_images = raw.get("images", [])
    if not isinstance(raw_images, list):
        problems.append("«workspace.images» — список")
        raw_images = []
    if len(raw_images) > MAX_IMAGES:
        problems.append(f"«workspace.images»: не больше {MAX_IMAGES} картинок")
    for i, item in enumerate(raw_images[:MAX_IMAGES]):
        where = f"workspace.images[{i}]"
        if not isinstance(item, dict):
            problems.append(f"{where}: должно быть объектом")
            continue
        _known(item, IMAGE_KEYS, where, warnings)
        slot_id = item.get("id")
        if not isinstance(slot_id, str) or not SLOT_RE.match(slot_id):
            problems.append(f"{where}: «id» — латиница в нижнем регистре, цифры, точка, _ и -, до 64 символов")
            continue
        if any(s.id == slot_id for s in space.images):
            problems.append(f"{where}: картинка «{slot_id}» повторяется")
            continue
        kind = item.get("kind", "badge")
        if kind not in IMAGE_KINDS:
            problems.append(f"{where} ({slot_id}): «kind» — одно из {', '.join(IMAGE_KINDS)}")
            continue
        space.images.append(ImageSlot(id=slot_id, kind=kind,
                                      title=_line(item, "title", where, 40, problems),
                                      file=check_image(folder, item.get("file"), f"{where}.file",
                                                       problems, warnings)))

    raw_profiles = raw.get("profiles", [])
    if not isinstance(raw_profiles, list):
        problems.append("«workspace.profiles» — список")
        raw_profiles = []
    if len(raw_profiles) > MAX_PROFILES:
        problems.append(f"«workspace.profiles»: не больше {MAX_PROFILES} профилей")
    for i, item in enumerate(raw_profiles[:MAX_PROFILES]):
        where = f"workspace.profiles[{i}]"
        if not isinstance(item, dict):
            problems.append(f"{where}: должно быть объектом")
            continue
        _known(item, PROFILE_KEYS, where, warnings)
        profile_id = item.get("id")
        if not isinstance(profile_id, str) or not KEY_RE.match(profile_id):
            problems.append(f"{where}: «id» — латиница в нижнем регистре, цифры и _, до 40 символов")
            continue
        if space.profile(profile_id) is not None:
            problems.append(f"{where}: профиль «{profile_id}» повторяется")
            continue
        space.profiles.append(Profile(
            id=profile_id, title=_line(item, "title", where, 40, problems, profile_id),
            sub=_line(item, "sub", where, 200, problems),
            image=check_image(folder, item["image"], f"{where}.image", problems, warnings)
            if item.get("image") else ""))

    raw_series = raw.get("series")
    if raw_series is not None:
        if not isinstance(raw_series, dict):
            problems.append("«workspace.series» должно быть объектом")
        else:
            _known(raw_series, SERIES_KEYS, "workspace.series", warnings)
            collection = raw_series.get("collection") or ""
            if collection and space.collection(str(collection)) is None:
                problems.append(f"«workspace.series.collection»: нет коллекции «{collection}»")
                collection = ""
            goals: list[str] = []
            raw_goals = raw_series.get("goals", list(GOAL_TYPES))
            if not isinstance(raw_goals, list) or not raw_goals:
                problems.append(f"«workspace.series.goals» — непустой список из {', '.join(GOAL_TYPES)}")
                raw_goals = list(GOAL_TYPES)
            for goal in raw_goals:
                if goal not in GOAL_TYPES:
                    problems.append(f"«workspace.series.goals»: {goal!r} — не цель "
                                    f"({', '.join(GOAL_TYPES)})")
                elif goal not in goals:
                    goals.append(str(goal))
            space.series = SeriesSpec(collection=str(collection), goals=goals or list(GOAL_TYPES))

    raw_actions = raw.get("actions", [])
    if not isinstance(raw_actions, list):
        problems.append("«workspace.actions» — список")
        raw_actions = []
    if len(raw_actions) > MAX_ACTIONS:
        problems.append(f"«workspace.actions»: не больше {MAX_ACTIONS} кнопок")
    for i, item in enumerate(raw_actions[:MAX_ACTIONS]):
        where = f"workspace.actions[{i}]"
        if not isinstance(item, dict):
            problems.append(f"{where}: должно быть объектом")
            continue
        _known(item, ACTION_KEYS, where, warnings)
        action_id = item.get("id")
        if not isinstance(action_id, str) or not KEY_RE.match(action_id):
            problems.append(f"{where}: «id» — латиница в нижнем регистре, цифры и _, до 40 символов")
            continue
        if space.action(action_id) is not None:
            problems.append(f"{where}: действие «{action_id}» повторяется")
            continue
        tab = item.get("tab", "overview")
        if tab not in ACTION_TABS:
            problems.append(f"{where} ({action_id}): «tab» — одно из {', '.join(ACTION_TABS)}")
            continue
        space.actions.append(Action(id=action_id, title=_line(item, "title", where, 40, problems, action_id),
                                    tab=tab, items=_flag(item, "items", where, problems),
                                    confirm=_flag(item, "confirm", where, problems)))

    if raw.get("demo") is not None:
        space.demo = safe_path(folder, raw.get("demo"), "workspace.demo", problems)
        if space.demo and folder is not None:
            try:
                scene = json.loads((folder / space.demo).read_text(encoding="utf-8-sig"))
            except (OSError, ValueError) as exc:
                problems.append(f"«workspace.demo»: {space.demo} не читается ({exc})")
            else:
                if not isinstance(scene, dict) or scene.get("version", 1) != 1:
                    problems.append(f"«workspace.demo»: {space.demo} — сценарий версии 1")
    return space
