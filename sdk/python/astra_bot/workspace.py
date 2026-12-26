"""Рабочее место бота в боте: коллекции, области предпросмотра, профили поведения, действия и записи.

    class ArenaBot(Bot):
        profiles = {"calm": CalmPlay, "rush": RushPlay}      # код профилей лежит в боте

        def loop(self):
            self.behaviour().step()                          # экземпляр для текущего профиля
            self.collections["heroes"].update({"ember": {"level": 9}}, source="screen")
            self.regions([hit], ttl_ms=1500)                 # рамки поверх превью в «Обзоре»

Приложение передаёт боту только `id` профиля и выбранных героев: кода бота в хосте нет (docs/WORKSPACE.md).
"""
from __future__ import annotations

from collections import deque
from dataclasses import dataclass
import inspect
import logging
import time
from types import MappingProxyType
from typing import Any, Callable, Iterator, Mapping, Sequence

from .errors import CallError
from .frame import Match, is_norm_region
from .workspace_schema import Collection, Profile

log = logging.getLogger("astra_bot")

MAX_UPDATE = 500          # элементов за один `collection.update`
MAX_REGIONS = 64
REGIONS_PER_SEC = 15
TTL_MIN, TTL_MAX = 100, 10000
DEFAULT_TTL = 1500
SOURCES = ("screen", "file", "manual")
#: ответы хоста, которые значат «эта возможность тут не работает»: молча ничего не делаем
QUIET = ("unknown_method", "unsupported", "not_permitted")


@dataclass(frozen=True)
class Action:
    """Пользователь нажал кнопку действия (`on_action`). `items` — выбранные герои, если действие их просит."""
    id: str
    items: tuple[str, ...] = ()
    token: str = ""

    @classmethod
    def of(cls, message: Mapping[str, Any]) -> "Action":
        items = message.get("items")
        return cls(id=str(message.get("id") or ""),
                   items=tuple(str(i) for i in items) if isinstance(items, list) else (),
                   token=str(message.get("token") or ""))


@dataclass(frozen=True)
class Clip:
    """Запись видео: `event` — `started`, `saved` или `failed`. `file` приходит только с разрешением app.record."""
    id: str
    event: str
    match: str = ""
    duration_ms: int = 0
    reason: str = ""
    file: str = ""

    @classmethod
    def of(cls, message: Mapping[str, Any]) -> "Clip":
        return cls(id=str(message.get("id") or ""), event=str(message.get("event") or ""),
                   match=str(message.get("match") or ""), duration_ms=int(message.get("duration_ms") or 0),
                   reason=str(message.get("reason") or ""), file=str(message.get("file") or ""))


class Roster:
    """Коллекция рабочего места (`self.collections["heroes"]`): элементы манифеста плюс правки этого запуска."""

    def __init__(self, spec: Collection, call: Callable[..., Any] | None = None, *, available: bool = False) -> None:
        self.spec = spec
        self.id = spec.id
        self.title = spec.title
        self._call = call
        self._available = bool(available)
        self._items: dict[str, dict[str, Any]] = {
            item.id: {"id": item.id, "name": item.name, "image": item.image, "values": dict(item.values)}
            for item in spec.items}

    # ------------------------------------------------------------- elements
    @property
    def items(self) -> Mapping[str, dict[str, Any]]:
        """id -> {id, name, image, values} — только чтение."""
        return MappingProxyType(self._items)

    def get(self, item_id: str, default: Any = None) -> Any:
        return self._items.get(str(item_id), default)

    def values(self, item_id: str) -> Mapping[str, Any]:
        """Известные значения элемента (пусто, если бот его ещё не видел)."""
        return MappingProxyType((self._items.get(str(item_id)) or {}).get("values") or {})

    def name(self, item_id: str) -> str:
        return str((self._items.get(str(item_id)) or {}).get("name") or item_id)

    def __getitem__(self, item_id: str) -> dict[str, Any]:
        try:
            return self._items[str(item_id)]
        except KeyError:
            raise KeyError(f"в коллекции «{self.id}» нет элемента «{item_id}»") from None

    def __contains__(self, item_id: object) -> bool:
        return str(item_id) in self._items

    def __iter__(self) -> Iterator[str]:
        return iter(self._items)

    def __len__(self) -> int:
        return len(self._items)

    # -------------------------------------------------------------- updates
    def update(self, items: Mapping[str, Any] | Sequence[Any], source: str = "screen",
               names: Mapping[str, str] | None = None) -> int:
        """Новые значения: `{"ember": {"level": 9}}` или `[{"id": "ember", "values": {...}}]`.

        `null` стирает известное значение, новый `id` добавляется в коллекцию. Больше 500 элементов SDK шлёт
        несколькими вызовами. Возвращает, сколько элементов принял хост.
        """
        if source not in SOURCES:
            raise ValueError(f"«source» — одно из {', '.join(SOURCES)}, а не {source!r}")
        rows = self._rows(items, names or {})
        if not rows:
            return 0
        for row in rows:  # the bot sees its own change at once, even on a host without a workspace
            local = self._items.setdefault(row["id"], {"id": row["id"], "name": row["id"], "image": "",
                                                       "values": {}})
            if row.get("name"):
                local["name"] = row["name"]
            for key, value in (row.get("values") or {}).items():
                if value is None:
                    local["values"].pop(key, None)
                else:
                    local["values"][key] = value
        if not self._available or self._call is None:
            return len(rows)
        updated = 0
        for start in range(0, len(rows), MAX_UPDATE):
            params = {"collection": self.id, "items": rows[start:start + MAX_UPDATE], "source": source}
            try:
                answer = self._call("collection.update", params) or {}
            except CallError as exc:
                if exc.code not in QUIET:
                    raise
                log.debug("collection.update: %s", exc.code)
                return len(rows)
            updated += int(answer.get("updated") or 0)
        return updated

    def _rows(self, items: Mapping[str, Any] | Sequence[Any], names: Mapping[str, str]) -> list[dict[str, Any]]:
        rows: list[dict[str, Any]] = []
        pairs: list[tuple[str, Any]]
        if isinstance(items, Mapping):
            pairs = [(str(k), v) for k, v in items.items()]
        else:
            pairs = []
            for item in items or ():
                if not isinstance(item, Mapping) or not item.get("id"):
                    raise ValueError("элемент коллекции — {\"id\": ..., \"values\": {...}}")
                pairs.append((str(item["id"]), item))
        for item_id, value in pairs:
            if isinstance(value, Mapping) and ("values" in value or "name" in value):
                values = value.get("values") if isinstance(value.get("values"), Mapping) else {}
                name = value.get("name")
            elif isinstance(value, Mapping):
                values, name = value, None
            else:
                raise ValueError(f"«{item_id}»: значения — объект {{колонка: значение}}")
            row: dict[str, Any] = {"id": item_id, "values": dict(values)}
            if name or names.get(item_id):
                row["name"] = str(name or names.get(item_id))[:60]
            rows.append(row)
        return rows

    def __repr__(self) -> str:
        return f"<Roster {self.id} items={len(self._items)}>"


class Regions:
    """Рамки поверх превью («Обзор»): `self.regions([...])`. Больше 15 раз в секунду хост не ждёт."""

    def __init__(self, send: Callable[[dict[str, Any]], Any], frame_size: Callable[[], tuple[int, int]], *,
                 available: bool = False) -> None:
        self._send = send
        self._frame_size = frame_size
        self.available = bool(available)
        self._sent: deque[float] = deque(maxlen=REGIONS_PER_SEC)

    def show(self, items: Sequence[Any], ttl_ms: int = DEFAULT_TTL) -> bool:
        """True — отправлено; False — хост областей не знает или их слишком много в секунду."""
        if not self.available:
            return False
        now = time.monotonic()
        while self._sent and now - self._sent[0] > 1.0:
            self._sent.popleft()
        if len(self._sent) >= REGIONS_PER_SEC:
            return False
        payload = [self._region(item) for item in list(items)[:MAX_REGIONS]]
        if not payload:
            return False
        self._sent.append(now)
        self._send({"type": "regions", "items": payload,
                    "ttl_ms": int(min(max(int(ttl_ms or DEFAULT_TTL), TTL_MIN), TTL_MAX))})
        return True

    def _region(self, item: Any) -> dict[str, Any]:
        label, rect, score, color = "", None, None, None
        if isinstance(item, Match):
            label, rect, score = item.name, item.rect, item.score
        elif isinstance(item, Mapping):
            label = str(item.get("label") or "")
            score, color = item.get("score"), item.get("color")
            rect = item.get("rect") if item.get("rect") is not None else (
                item.get("x"), item.get("y"), item.get("w"), item.get("h"))
        elif isinstance(item, (tuple, list)) and len(item) == 2 and isinstance(item[0], str):
            label, rect = item[0], item[1]
            if isinstance(rect, Match):
                score, rect = rect.score, rect.rect
        elif isinstance(item, (tuple, list)) and len(item) == 4:
            rect = item
        raw = tuple(rect) if rect is not None else ()
        if len(raw) != 4 or any(v is None for v in raw):
            raise ValueError("область — Match, (label, rect) или {\"label\", \"x\", \"y\", \"w\", \"h\"}")
        x, y, w, h = (float(v) for v in raw)
        if not is_norm_region(raw):                                          # pixels, like Frame.rect
            width, height = self._frame_size()
            if width <= 0 or height <= 0:
                raise ValueError("пиксели областей нужно переводить в доли кадра: сначала возьмите кадр")
            x, w = x / width, w / width
            y, h = y / height, h / height
        region: dict[str, Any] = {"label": str(label)[:60], "x": round(x, 5), "y": round(y, 5),
                                  "w": round(w, 5), "h": round(h, 5)}
        if score is not None:
            region["score"] = round(float(score), 4)
        if color:
            region["color"] = str(color)[:9]
        return region


class Behaviours:
    """Профили поведения: `profiles` класса бота -> по одному экземпляру на профиль, с запоминанием."""

    def __init__(self, registry: Mapping[str, Any], owner: Any) -> None:
        self._registry = dict(registry or {})
        self._owner = owner
        self._made: dict[str, Any] = {}

    def __contains__(self, profile_id: object) -> bool:
        return str(profile_id) in self._registry

    def get(self, profile_id: str) -> Any:
        key = str(profile_id or "")
        if not key and self._registry and key not in self._registry:
            key = next(iter(self._registry))   # хост профиля не назвал: берём первый зарегистрированный
            log.debug("профиль не выбран: беру «%s»", key)
        if key in self._made:
            return self._made[key]
        factory = self._registry.get(key)
        if factory is None:
            known = ", ".join(sorted(self._registry)) or "ни одного"
            raise KeyError(f"поведение профиля «{key or '—'}» не зарегистрировано: впишите его в "
                           f"profiles класса бота (сейчас там: {known})")
        self._made[key] = _instantiate(factory, self._owner)
        return self._made[key]

    def check(self, profiles: Sequence[Profile]) -> list[str]:
        """Профили манифеста, которых нет в реестре (при пустом реестре — ничего: бот их не использует)."""
        if not self._registry:
            return []
        return [p.id for p in profiles if p.id not in self._registry]


def _instantiate(factory: Any, owner: Any) -> Any:
    """`profiles` хранит класс или функцию: с обязательным аргументом получает бота, иначе вызывается пустым."""
    if not callable(factory):
        return factory
    try:
        params = inspect.signature(factory).parameters
    except (TypeError, ValueError):
        params = {}  # type: ignore[assignment]
    needs = any(p.default is p.empty and p.kind in (p.POSITIONAL_ONLY, p.POSITIONAL_OR_KEYWORD)
                for p in params.values())
    return factory(owner) if needs else factory()


__all__ = ["Action", "Behaviours", "Clip", "Regions", "Roster", "MAX_UPDATE", "MAX_REGIONS"]
