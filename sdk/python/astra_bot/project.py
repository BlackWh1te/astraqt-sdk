"""Bot projects on disk: the workspace folder, bots found by id and safe file edits (P0-4 of docs/MCP_REVIEW.md).

`astra-bot new` and the MCP tools `bot_create`, `bot_files`, `bot_read`, `bot_write`, `bot_edit`, `bot_undo` all go
through this module, so Astra Qt and the agent see the same rules:

* bots live in the workspace folder (`ASTRA_BOT_WORKSPACE`, by default `~/Documents/Astra Bots`);
* a bot is addressed by the `id` from its astra-bot.json, a `folder` only when it is created or added;
* files may be read and written only inside the bot folder, only with known text extensions, up to 256 KB;
* every write first copies the old file into `<bot>/.astra-history/`, so `bot_undo` can put it back.
"""
from __future__ import annotations

import ast
import json
import os
from pathlib import Path
import re
import shutil
import time
from typing import Any, Iterable

from .manifest import ID_RE, MANIFEST_NAME, PACKAGE_RE, read as read_manifest, validate as validate_manifest
from .mcp_errors import ToolError

TEXT_SUFFIXES = (".py", ".json", ".md", ".txt", ".toml", ".yaml", ".yml", ".ini", ".cfg")
IMAGE_SUFFIXES = (".png",)
MAX_BYTES = 256 * 1024
HISTORY_DIR = ".astra-history"
HISTORY_KEEP = 50
SKIP_DIRS = {HISTORY_DIR, ".venv", "venv", "__pycache__", "node_modules", "dist", ".git", ".idea", ".vscode"}
MAX_FILES_LISTED = 500
TEMPLATES = Path(__file__).resolve().parent / "templates"

_TRANSLIT = {"а": "a", "б": "b", "в": "v", "г": "g", "д": "d", "е": "e", "ё": "e", "ж": "zh", "з": "z", "и": "i",
             "й": "y", "к": "k", "л": "l", "м": "m", "н": "n", "о": "o", "п": "p", "р": "r", "с": "s", "т": "t",
             "у": "u", "ф": "f", "х": "h", "ц": "c", "ч": "ch", "ш": "sh", "щ": "sch", "ъ": "", "ы": "y", "ь": "",
             "э": "e", "ю": "yu", "я": "ya"}


# ---------------------------------------------------------------------- workspace
def workspace() -> Path:
    """Where bots made through MCP live: $ASTRA_BOT_WORKSPACE or ~/Documents/Astra Bots."""
    env = os.environ.get("ASTRA_BOT_WORKSPACE")
    if env:
        return Path(env).expanduser()
    return Path.home() / "Documents" / "Astra Bots"


def author_id() -> str:
    """Author part of a new bot id: the Windows/Linux user name in latin letters, or `me`."""
    return slugify(os.environ.get("USERNAME") or os.environ.get("USER") or "") or "me"


def slugify(name: str) -> str:
    """«Ежедневная награда» -> `ezhednevnaya-nagrada` (latin letters, digits and dashes only)."""
    text = "".join(_TRANSLIT.get(ch, ch) for ch in (name or "").strip().lower())
    slug = re.sub(r"[^a-z0-9]+", "-", text).strip("-")
    return slug[:40].strip("-")


def unique_folder(root: Path, slug: str) -> Path:
    """`root/slug`, or `root/slug-2`, `root/slug-3`, … if that name is taken."""
    target = root / slug
    n = 2
    while target.exists() and any(target.iterdir()):
        target = root / f"{slug}-{n}"
        n += 1
    return target


# ---------------------------------------------------------------------- lookup
def _bot_dirs(root: Path) -> list[Path]:
    """The folder itself if it holds a manifest, plus its direct subfolders that hold one."""
    found: list[Path] = []
    try:
        if (root / MANIFEST_NAME).is_file():
            found.append(root)
        for child in sorted(root.iterdir()):
            if child.is_dir() and child.name not in SKIP_DIRS and not child.name.startswith("."):
                if (child / MANIFEST_NAME).is_file():
                    found.append(child)
    except OSError:
        pass
    return found


def scan(roots: Iterable[str | Path | None]) -> list[dict[str, Any]]:
    """Bots found in `roots` (workspace, --bot folder, folders Astra Qt knows): id, name, folder, problems."""
    bots: list[dict[str, Any]] = []
    seen: set[str] = set()
    for root in roots:
        if not root:
            continue
        for folder in _bot_dirs(Path(root).expanduser()):
            key = str(folder.resolve()).lower()
            if key in seen:
                continue
            seen.add(key)
            manifest, problems, _ = read_manifest(folder)
            bots.append({"id": manifest.id if manifest else "", "name": manifest.name if manifest else folder.name,
                         "version": manifest.version if manifest else "", "folder": str(folder),
                         "problems": problems})
    return bots


def find(bot_id: str, roots: Iterable[str | Path | None]) -> Path:
    """Folder of the bot with this id. Raises `bot_not_found` with the ids that do exist."""
    bots = scan(roots)
    wanted = (bot_id or "").strip().lower()
    for bot in bots:
        if bot["id"].lower() == wanted:
            return Path(bot["folder"])
    known = ", ".join(b["id"] for b in bots if b["id"]) or "ни одного"
    raise ToolError("bot_not_found", f"Бота «{bot_id}» нет. Известные боты: {known}.")


# ---------------------------------------------------------------------- create
def create(*, name: str | None = None, bot_id: str | None = None, author: str | None = None,
           game: str | None = None, template: str = "basic", folder: str | Path | None = None,
           root: str | Path | None = None) -> dict[str, Any]:
    """Make a bot folder from a template. Returns id, folder, files and the tool to call next."""
    if bot_id:
        bot_id = bot_id.strip().lower()
        if not ID_RE.match(bot_id):
            raise ToolError("bad_params", "id: 3–64 символа, a-z 0-9 . - _ (например, nick.coin-farm).")
        slug = bot_id.split(".")[-1]
        author = author or bot_id.split(".")[0]
        name = name or slug.replace("-", " ").replace("_", " ").title()
    else:
        if not (name or "").strip():
            raise ToolError("bad_params", "Нужно имя бота: name.")
        if len(name) > 60:
            raise ToolError("bad_params", "Имя бота — до 60 символов.")
        slug = slugify(name) or "bot"
        author = author or author_id()
        bot_id = f"{author}.{slug}"
        if not ID_RE.match(bot_id):
            raise ToolError("bad_params", f"Из имени «{name}» получился неподходящий id «{bot_id}».")
    if game and not PACKAGE_RE.match(game):
        raise ToolError("bad_params", "game_package — пакет Android, например com.example.game.")
    source = TEMPLATES / template
    if not source.is_dir():
        known = ", ".join(sorted(d.name for d in TEMPLATES.iterdir() if d.is_dir())) if TEMPLATES.is_dir() else ""
        raise ToolError("bad_params", f"Нет шаблона «{template}». Есть: {known}.")

    if folder:
        target = Path(folder).expanduser().resolve()
    else:
        base = Path(root).expanduser() if root else workspace()
        base.mkdir(parents=True, exist_ok=True)
        target = unique_folder(base, slug).resolve()
    if target.exists() and any(target.iterdir()):
        raise ToolError("bad_params", f"Папка {target} не пуста.")

    shutil.copytree(source, target, dirs_exist_ok=True)
    for path in target.rglob("*"):
        if path.is_file() and path.suffix in (".json", ".md", ".py", ".txt"):
            text = path.read_text(encoding="utf-8")
            text = (text.replace("__BOT_ID__", bot_id).replace("__BOT_NAME__", name or bot_id)
                    .replace("__AUTHOR__", author or "me")
                    .replace("__GAME_PACKAGE__", game or "com.example.game"))
            path.write_text(text, encoding="utf-8", newline="\n")
    if not game:
        manifest_path = target / MANIFEST_NAME
        data = json.loads(manifest_path.read_text(encoding="utf-8"))
        data.pop("game", None)
        manifest_path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8",
                                 newline="\n")
    project = BotProject(target)
    return {"id": bot_id, "name": name or bot_id, "folder": str(target), "template": template,
            "files": [f["path"] for f in project.files()],
            "next": "phone_screenshot"}


# ---------------------------------------------------------------------- files
def _stamp() -> str:
    t = time.gmtime()
    return time.strftime("%Y%m%dT%H%M%S", t) + f"-{int((time.time() % 1) * 1_000_000):06d}"


class BotProject:
    """Files of one bot folder: list, read, write, edit and undo, all inside the folder and nowhere else."""

    def __init__(self, folder: str | Path) -> None:
        self.folder = Path(folder).expanduser().resolve()

    # ------------------------------------------------------------ paths
    def resolve(self, rel: str, *, kinds: tuple[str, ...] = ("text",)) -> Path:
        """Bot-relative path -> real path inside the folder. Raises `file_not_allowed` for anything else."""
        raw = str(rel or "").strip().replace("\\", "/")
        if not raw:
            raise ToolError("file_not_allowed", "Нужен путь к файлу внутри папки бота, например main.py.")
        if raw.startswith("/") or re.match(r"^[A-Za-z]:", raw):
            raise ToolError("file_not_allowed", f"Путь «{rel}» абсолютный: нужен путь внутри папки бота.")
        parts = [p for p in raw.split("/") if p not in ("", ".")]
        if any(p == ".." for p in parts):
            raise ToolError("file_not_allowed", f"В пути «{rel}» есть «..»: выходить из папки бота нельзя.")
        for part in parts[:-1]:
            if part in SKIP_DIRS or part.startswith("."):
                raise ToolError("file_not_allowed", f"Папка «{part}» служебная, туда нельзя.")
        path = (self.folder / "/".join(parts)).resolve()
        if path != self.folder and self.folder not in path.parents:
            raise ToolError("file_not_allowed", f"Путь «{rel}» ведёт наружу папки бота.")
        allowed = (TEXT_SUFFIXES if "text" in kinds else ()) + (IMAGE_SUFFIXES if "image" in kinds else ())
        if path.suffix.lower() not in allowed:
            raise ToolError("file_not_allowed",
                            f"Файлы «{path.suffix or 'без расширения'}» так трогать нельзя. Можно: "
                            + " ".join(allowed) + ".")
        return path

    def rel(self, path: Path) -> str:
        return path.resolve().relative_to(self.folder).as_posix()

    def manifest_id(self) -> str:
        manifest, _, _ = read_manifest(self.folder)
        return manifest.id if manifest else ""

    # ------------------------------------------------------------- list
    def files(self) -> list[dict[str, Any]]:
        """Every file of the bot (без служебных папок): path, size and whether tools may edit it."""
        rows: list[dict[str, Any]] = []
        for path in sorted(self.folder.rglob("*")):
            if not path.is_file():
                continue
            parts = path.relative_to(self.folder).parts
            if any(p in SKIP_DIRS or p.startswith(".") for p in parts[:-1]):
                continue
            suffix = path.suffix.lower()
            kind = "text" if suffix in TEXT_SUFFIXES else "image" if suffix in IMAGE_SUFFIXES else "other"
            rows.append({"path": "/".join(parts), "bytes": path.stat().st_size, "kind": kind})
            if len(rows) >= MAX_FILES_LISTED:
                break
        return rows

    # ------------------------------------------------------------- read
    def read(self, rel: str, offset: int = 0, limit: int = 0) -> dict[str, Any]:
        """Text of a file (or the bytes of a .png). `offset`/`limit` count lines from 0."""
        path = self.resolve(rel, kinds=("text", "image"))
        if not path.is_file():
            raise ToolError("bad_params", f"Нет файла {self.rel(path) if path.exists() else rel} в папке бота.",
                            next_tool="bot_files")
        size = path.stat().st_size
        if path.suffix.lower() in IMAGE_SUFFIXES:
            if size > MAX_BYTES * 8:
                raise ToolError("file_not_allowed", f"Картинка {rel} больше {MAX_BYTES * 8 // 1024} КБ.")
            return {"path": self.rel(path), "kind": "image", "bytes": size, "image": path.read_bytes()}
        if size > MAX_BYTES:
            raise ToolError("file_not_allowed", f"Файл {rel} весит {size // 1024} КБ, читать можно до "
                                                f"{MAX_BYTES // 1024} КБ.")
        text = path.read_text(encoding="utf-8", errors="replace")
        lines = text.splitlines()
        offset = max(0, int(offset or 0))
        limit = max(0, int(limit or 0))
        part = lines[offset: offset + limit] if limit else lines[offset:]
        return {"path": self.rel(path), "kind": "text", "bytes": size, "lines_total": len(lines), "offset": offset,
                "lines": len(part), "truncated": offset + len(part) < len(lines),
                "text": "\n".join(part)}

    # ------------------------------------------------------------ write
    def _history_dir(self) -> Path:
        return self.folder / HISTORY_DIR

    def _save_history(self, path: Path) -> str | None:
        """Copy the current file into .astra-history before it is overwritten (keeps the last 50 copies)."""
        if not path.is_file():
            return None
        history = self._history_dir()
        history.mkdir(parents=True, exist_ok=True)
        name = f"{_stamp()}__{self.rel(path).replace('/', '__')}"
        shutil.copy2(path, history / name)
        copies = sorted(p for p in history.iterdir() if p.is_file())
        for old in copies[:-HISTORY_KEEP]:
            old.unlink(missing_ok=True)
        return name

    def _after_write(self, path: Path, content: str) -> dict[str, Any]:
        """Checks that save the child a run: Python syntax and the manifest."""
        out: dict[str, Any] = {}
        rel = self.rel(path)
        if path.suffix.lower() == ".py":
            try:
                ast.parse(content, filename=rel)
            except SyntaxError as exc:
                out["warning"] = (f"{rel}: синтаксическая ошибка в строке {exc.lineno or 0}: {exc.msg}"
                                  + (f" — «{(exc.text or '').strip()}»" if exc.text else ""))
                out["syntax_error"] = {"line": exc.lineno or 0, "column": exc.offset or 0, "message": exc.msg,
                                       "text": (exc.text or "").rstrip()}
        elif path.name == MANIFEST_NAME:
            try:
                data = json.loads(content)
            except ValueError as exc:
                out["warning"] = f"{rel}: это не JSON ({exc})"
                out["problems"] = [str(exc)]
                return out
            _, problems, warnings = validate_manifest(data, self.folder)
            if problems:
                out["problems"] = problems
                out["warning"] = f"{rel}: " + "; ".join(problems)
            elif warnings:
                out["problems"] = []
                out["warning"] = f"{rel}: " + "; ".join(warnings)
        return out

    def write(self, rel: str, content: str) -> dict[str, Any]:
        """Write a text file (the old version goes to .astra-history first)."""
        path = self.resolve(rel)
        if not isinstance(content, str):
            raise ToolError("bad_params", "content — текст файла целиком.")
        data = content.encode("utf-8")
        if len(data) > MAX_BYTES:
            raise ToolError("file_not_allowed", f"Файл получился {len(data) // 1024} КБ, можно до "
                                                f"{MAX_BYTES // 1024} КБ.")
        existed = path.is_file()
        backup = self._save_history(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8", newline="\n")
        result = {"path": self.rel(path), "bytes": len(data), "created": not existed, "undo": bool(backup),
                  "next": "bot_start"}
        result.update(self._after_write(path, content))
        return result

    def edit(self, rel: str, old: str, new: str, replace_all: bool = False) -> dict[str, Any]:
        """Replace an exact piece of text (like Edit in Claude Code): it must be in the file exactly once."""
        path = self.resolve(rel)
        if not path.is_file():
            raise ToolError("bad_params", f"Нет файла {rel} в папке бота.", next_tool="bot_files")
        if not isinstance(old, str) or not old:
            raise ToolError("bad_params", "old — кусок текста, который нужно заменить.")
        if not isinstance(new, str):
            raise ToolError("bad_params", "new — текст замены (может быть пустым).")
        text = path.read_text(encoding="utf-8", errors="replace")
        count = text.count(old)
        if count == 0:
            raise ToolError("edit_not_found", f"В {self.rel(path)} нет такого куска текста.")
        if count > 1 and not replace_all:
            raise ToolError("edit_not_unique", f"В {self.rel(path)} такой кусок встречается {count} раз(а).")
        updated = text.replace(old, new) if replace_all else text.replace(old, new, 1)
        result = self.write(self.rel(path), updated)
        result["replaced"] = count if replace_all else 1
        return result

    # ------------------------------------------------------------- undo
    def undo(self, rel: str | None = None) -> dict[str, Any]:
        """Put back the newest saved version (of one file, or of whatever was changed last)."""
        history = self._history_dir()
        copies = sorted((p for p in history.iterdir() if p.is_file()), reverse=True) if history.is_dir() else []
        wanted = None
        if rel:
            wanted = self.rel(self.resolve(rel)).replace("/", "__")
        for copy in copies:
            name = copy.name.split("__", 1)[1] if "__" in copy.name else ""
            if wanted and name != wanted:
                continue
            target = self.resolve(name.replace("__", "/"))
            target.parent.mkdir(parents=True, exist_ok=True)
            content = copy.read_text(encoding="utf-8", errors="replace")
            self._save_history(target)
            target.write_text(content, encoding="utf-8", newline="\n")
            copy.unlink(missing_ok=True)
            return {"path": self.rel(target), "restored_from": copy.name, "bytes": len(content.encode("utf-8")),
                    "next": "bot_read"}
        where = f" для {rel}" if rel else ""
        raise ToolError("bad_params", f"В истории правок нет сохранённых версий{where}: отменять нечего.",
                        next_tool="bot_files")
