"""`astra-bot check`: manifest + entry point; with --strict also the static review checks Astra runs on submissions.

Strict checks look for things a catalog bot may not do (process memory, injection, credential theft, hidden code) and
for things that need a permission in the manifest (network, own ADB). They are a first filter, not a full review.
"""
from __future__ import annotations

import ast
from dataclasses import dataclass
from pathlib import Path
import re

from .manifest import Manifest, read as read_manifest
from .package import collect, _excluded, _ignore_patterns

NETWORK_MODULES = {"socket", "requests", "urllib", "urllib3", "http", "httpx", "aiohttp", "websocket", "websockets",
                   "ftplib", "smtplib", "paramiko"}
FORBIDDEN_MODULES = {
    "frida": "внедрение в процессы запрещено",
    "pymem": "чтение и запись памяти процессов запрещены",
    "win32cred": "доступ к сохранённым паролям Windows запрещён",
    "keyring": "доступ к сохранённым паролям запрещён",
    "browser_cookie3": "чтение cookies браузера запрещено",
    "pynput": "перехват клавиатуры и мыши ПК запрещён (у бота есть устройство)",
    "keyboard": "перехват клавиатуры ПК запрещён",
}
FORBIDDEN_TEXT = [
    (re.compile(r"ReadProcessMemory|WriteProcessMemory|CreateRemoteThread|VirtualAllocEx"),
     "работа с памятью чужих процессов запрещена"),
    (re.compile(r"/proc/\d*/?(self/)?mem\b|/proc/[^\"']*/maps"), "чтение памяти процессов на телефоне запрещено"),
    (re.compile(r"frida-server|gum-js-loop|LD_PRELOAD"), "внедрение в процессы запрещено"),
    (re.compile(r"CredRead|CryptUnprotectData|Login Data|Local State"), "доступ к паролям и данным браузера запрещён"),
]
BINARY_SUFFIXES = {".exe", ".dll", ".pyd", ".so", ".dylib", ".jar", ".apk", ".dex"}
#: folders a strict scan never walks into (no bot code of its own lives there)
SKIP_DIRS = {".venv", "venv", "__pycache__", ".git", ".astra-history"}
#: how many hidden paths the `.astraignore` warning lists
IGNORE_WARN_PATHS = 10


@dataclass
class Finding:
    severity: str      # "error" blocks publication, "warn" needs an explanation at review
    path: str
    line: int
    message: str

    def __str__(self) -> str:
        where = f"{self.path}:{self.line}" if self.line else self.path
        return f"{self.severity.upper():5} {where}: {self.message}"


def _scan_python(rel: str, source: str, manifest: Manifest) -> list[Finding]:
    found: list[Finding] = []
    try:
        tree = ast.parse(source, filename=rel)
    except SyntaxError as exc:
        return [Finding("error", rel, exc.lineno or 0, f"синтаксическая ошибка: {exc.msg}")]
    if manifest.base_width <= 0 and any(isinstance(n, ast.Attribute) and n.attr == "screen" and isinstance(n.value, ast.Name)
                                        and n.value.id == "self" for n in ast.walk(tree)):
        found.append(Finding("warn", rel, 0, "self.screen не знает размера вашего снимка: впишите в манифест "
                                             "screen.base_width и screen.base_height, иначе координаты промахнутся на других экранах"))
    for node in ast.walk(tree):
        modules: list[str] = []
        if isinstance(node, ast.Import):
            modules = [a.name for a in node.names]
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            modules = [node.module]
        for module in modules:
            root = module.split(".")[0]
            if root in FORBIDDEN_MODULES:
                found.append(Finding("error", rel, node.lineno, f"import {module}: {FORBIDDEN_MODULES[root]}"))
            elif root in NETWORK_MODULES and "network" not in manifest.permissions:
                found.append(Finding("error", rel, node.lineno,
                                     f"import {module}: выход в сеть без разрешения «network» в манифесте"))
            elif root in ("subprocess", "multiprocessing") and "adb" not in manifest.permissions:
                found.append(Finding("warn", rel, node.lineno,
                                     f"import {module}: запуск программ; для ADB нужно разрешение «adb»"))
            elif root == "ctypes":
                found.append(Finding("warn", rel, node.lineno, "import ctypes: вызовы Windows API объясните на проверке"))
            elif root in ("marshal", "pickle") :
                found.append(Finding("warn", rel, node.lineno, f"import {root}: загрузка кода или данных из байтов"))
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in ("eval", "exec",
                                                                                              "compile", "__import__"):
            literal = node.args and isinstance(node.args[0], ast.Constant)
            if not literal:
                found.append(Finding("warn", rel, node.lineno, f"{node.func.id}() с вычисляемым кодом"))
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr in ("system", "popen") \
                and isinstance(node.func.value, ast.Name) and node.func.value.id == "os":
            found.append(Finding("warn", rel, node.lineno, f"os.{node.func.attr}(): запуск команд оболочки"))
        if isinstance(node, ast.Constant) and isinstance(node.value, (str, bytes)) and len(node.value) > 4000:
            text = node.value if isinstance(node.value, str) else node.value.decode("latin-1")
            if re.fullmatch(r"[A-Za-z0-9+/=_\-\s]+", text[:4000]):
                found.append(Finding("warn", rel, node.lineno, "длинная закодированная строка (спрятанный код?)"))
    for pattern, message in FORBIDDEN_TEXT:
        for m in pattern.finditer(source):
            found.append(Finding("error", rel, source.count("\n", 0, m.start()) + 1, message))
    return found


def _python_sources(folder: Path) -> list[tuple[str, Path]]:
    """Every `*.py` of the bot folder, including files `.astraignore` keeps out of the package (P1-6).

    Nuitka compiles a hidden import anyway, so the review must read the code the package does not carry.
    """
    rows: list[tuple[str, Path]] = []
    for path in sorted(folder.rglob("*.py")):
        if not path.is_file():
            continue
        rel = path.relative_to(folder)
        if any(part in SKIP_DIRS for part in rel.parts[:-1]):
            continue
        rows.append((rel.as_posix(), path))
    return rows


def _hidden_by_astraignore(folder: Path, packaged: set[str]) -> list[str]:
    """Files `.astraignore` alone drops from the package (not the ones excluded for everybody, like `__pycache__`)."""
    if not _ignore_patterns(folder):
        return []
    hidden: list[str] = []
    for path in sorted(folder.rglob("*")):
        if not path.is_file():
            continue
        rel = path.relative_to(folder).as_posix()
        if rel not in packaged and not _excluded(rel, []):
            hidden.append(rel)
    return hidden


def check(folder: str | Path, strict: bool = False) -> tuple[Manifest | None, list[Finding]]:
    """All problems of a bot folder. Errors in the list block running (manifest) or publishing (strict)."""
    folder = Path(folder).resolve()
    manifest, problems, warnings = read_manifest(folder)
    findings = [Finding("error", "astra-bot.json", 0, p) for p in problems]
    findings += [Finding("warn", "astra-bot.json", 0, w) for w in warnings]
    if manifest is None or not strict:
        return manifest, findings
    files = collect(folder)
    for rel, path in _python_sources(folder):     # every *.py, even one hidden from the package (P1-6)
        try:
            source = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            findings.append(Finding("error", rel, 0, "файл не в UTF-8"))
            continue
        findings += _scan_python(rel, source, manifest)
    hidden = _hidden_by_astraignore(folder, {rel for rel, _ in files})
    if hidden:
        shown = ", ".join(hidden[:IGNORE_WARN_PATHS])
        if len(hidden) > IGNORE_WARN_PATHS:
            shown += f" и ещё {len(hidden) - IGNORE_WARN_PATHS}"
        findings.append(Finding("warn", ".astraignore", 0,
                                f".astraignore исключает из пакета: {shown}; проверяющий смотрит и эти файлы"))
    for rel, path in files:
        suffix = path.suffix.lower()
        if suffix in BINARY_SUFFIXES and not (manifest.entry_kind == "exe" and rel == manifest.entry):
            findings.append(Finding("warn", rel, 0, "бинарный файл: для каталога нужен его исходный код"))
    if manifest.entry_kind == "exe":
        findings.append(Finding("warn", manifest.entry, 0,
                                "exe как точка входа: для каталога пришлите исходники, exe соберёт Astra"))
    if not any(rel.lower().startswith("readme") for rel, _ in files):
        findings.append(Finding("warn", "README.md", 0, "нет README: опишите, что делает бот и как его настроить"))
    return manifest, findings
