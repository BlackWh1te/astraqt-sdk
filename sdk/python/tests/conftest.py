"""Shared fixtures and helpers for the Astra Bot SDK test suite.

Gives every test an isolated ASTRA_BOT_HOME, a factory that writes a throwaway bot folder
(astra-bot.json + main.py) and a DevHost factory that always cleans up its child process.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
import textwrap
import time
from typing import Any, Callable

import numpy as np
import pytest

from astra_bot.devhost.host import DevHost
from astra_bot.licence import TicketSigner
from astra_bot.manifest import VERSION_RE


# --------------------------------------------------------------------- env
@pytest.fixture(autouse=True)
def astra_home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Keep dev keys, data dirs and anything else the SDK stores out of the real home.

    The workspace and the Astra Qt discovery file are redirected too: a test must never find the real
    `Documents/Astra Bots` of the user or talk to a running Astra Qt (and through it to a real phone).
    """
    home = tmp_path / "home"
    home.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("ASTRA_BOT_HOME", str(home))
    monkeypatch.setenv("ASTRA_BOT_WORKSPACE", str(tmp_path / "workspace"))
    monkeypatch.setenv("ASTRA_QT_MCP_FILE", str(tmp_path / "no-astra-qt.json"))
    return home


# ---------------------------------------------------------------- manifests
def base_manifest(bot_id: str = "test.bot", **extra: Any) -> dict[str, Any]:
    manifest: dict[str, Any] = {
        "format": "astra-bot",
        "format_version": 1,
        "id": bot_id,
        "name": "Test bot",
        "version": "1.0.0",
        "author": {"name": "Tester"},
        "entry": {"python": "main.py"},
    }
    manifest.update(extra)
    # Готовый к каталогу бот описывает, что изменилось: без записи «changelog» pack() и --strict ругаются.
    # Тест, которому нужен бот без истории версий, передаёт changelog=None.
    version = manifest.get("version")
    if "changelog" not in manifest and isinstance(version, str) and VERSION_RE.match(version):
        manifest["changelog"] = [{"version": version, "date": "2026-12-26",
                                  "ru": ["Первая версия"], "en": ["First version"]}]
    return manifest


def write_bot(folder: Path | str, code: str, *, bot_id: str = "test.bot", **extra: Any) -> Path:
    """Write a runnable bot folder: astra-bot.json (+ `extra` fields) and main.py with `code`."""
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "astra-bot.json").write_text(
        json.dumps(base_manifest(bot_id, **extra), ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    (folder / "main.py").write_text(textwrap.dedent(code).lstrip("\n"), encoding="utf-8")
    return folder


@pytest.fixture
def bot_folder(tmp_path: Path) -> Callable[..., Path]:
    def _make(code: str, *, name: str = "bot", **kwargs: Any) -> Path:
        return write_bot(tmp_path / name, code, **kwargs)
    return _make


# -------------------------------------------------------------------- hosts
@pytest.fixture
def make_host() -> Any:
    """DevHost factory with a throwaway signing key; every host is stopped at teardown."""
    hosts: list[DevHost] = []

    def _make(folder: Path | str, backend: Any, **kwargs: Any) -> DevHost:
        kwargs.setdefault("signer", TicketSigner.generate())
        host = DevHost(folder, backend, **kwargs)
        hosts.append(host)
        return host

    yield _make
    for host in hosts:
        try:
            if host.running:
                host.stop("user", timeout=5)
        except Exception:  # noqa: BLE001 - teardown must never fail the test
            pass


# ---------------------------------------------------------------- mcp server
def workspace_dir() -> Path:
    """The throwaway bot workspace of the current test (ASTRA_BOT_WORKSPACE)."""
    path = Path(os.environ["ASTRA_BOT_WORKSPACE"])
    path.mkdir(parents=True, exist_ok=True)
    return path


@pytest.fixture
def mcp_server() -> Any:
    """`astra-bot mcp` with a fake 320x180 phone and no Astra Qt link."""
    from astra_bot.devhost.backends import FakeBackend
    from astra_bot.mcp import McpServer
    server = McpServer(use_qt=False)
    server._backend = FakeBackend(gradient_image(320, 180), foreground="com.a.b")
    yield server
    server.close()


def call(server: Any, name: str, arguments: dict[str, Any] | None = None) -> dict[str, Any]:
    """One tools/call through the JSON-RPC surface: returns the `result` object."""
    reply = server.handle({"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                           "params": {"name": name, "arguments": arguments or {}}})
    assert reply is not None and "result" in reply, reply
    return reply["result"]


def text_of(result: dict[str, Any]) -> str:
    return "\n".join(item["text"] for item in result["content"] if item["type"] == "text")


def bot_output_of(result: dict[str, Any]) -> str:
    """What the bot itself wrote: the inside of the `<bot-output untrusted="true">` frame (P1-4)."""
    from astra_bot.mcp import BOT_OUTPUT_CLOSE, BOT_OUTPUT_OPEN
    text = text_of(result)
    assert text.startswith(BOT_OUTPUT_OPEN) and text.endswith(BOT_OUTPUT_CLOSE), text
    return text[len(BOT_OUTPUT_OPEN):-len(BOT_OUTPUT_CLOSE)].strip("\n")


def error_of(result: dict[str, Any]) -> dict[str, Any]:
    """The {code, message, hint, next} payload of a failed tool call."""
    assert result["isError"] is True, result
    payload = result["structuredContent"]
    assert json.loads(text_of(result)) == payload, "the text must repeat structuredContent"
    return payload


# ------------------------------------------------------------------- probes
def log_text(host: DevHost) -> str:
    return "\n".join(entry.text for entry in list(host.logs))


def log_lines(host: DevHost, level: str | None = None) -> list[str]:
    return [entry.text for entry in list(host.logs) if level is None or entry.level == level]


def wait_for_log(host: DevHost, needle: str, timeout: float = 10.0) -> bool:
    """Wait until `needle` shows up in any log line (or the bot exits)."""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if needle in log_text(host):
            return True
        if host.exited.is_set():
            break
        time.sleep(0.05)
    return needle in log_text(host)


def wait_for(predicate: Callable[[], Any], timeout: float = 10.0, interval: float = 0.05) -> bool:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if predicate():
            return True
        time.sleep(interval)
    return bool(predicate())


def finish(host: DevHost, timeout: float = 25.0) -> int:
    """Wait for the bot process to exit and fail with its log if it hangs."""
    code = host.wait(timeout)
    assert code is not None, f"the bot did not exit in {timeout} s; log:\n{log_text(host)}"
    return code


# ------------------------------------------------------------------- images
def gradient_image(width: int = 320, height: int = 180) -> np.ndarray:
    """Small BGR picture with a non-repeating-enough gradient to use as a fake screen."""
    xs = np.arange(width, dtype=np.int32).reshape(1, width)
    ys = np.arange(height, dtype=np.int32).reshape(height, 1)
    b = np.broadcast_to((xs + ys) % 256, (height, width))
    g = np.broadcast_to((xs * 3 + 11) % 256, (height, width))
    r = np.broadcast_to((ys * 5 + 7) % 256, (height, width))
    return np.ascontiguousarray(np.stack([b, g, r], axis=-1).astype(np.uint8))


def paste_pattern(image: np.ndarray, x: int, y: int, w: int = 32, h: int = 24,
                  seed: int = 7) -> tuple[int, int, int, int]:
    """Paste a fixed random patch (lots of variance -> a unique template) and return its rect."""
    rng = np.random.default_rng(seed)
    image[y:y + h, x:x + w] = rng.integers(0, 256, size=(h, w, 3), dtype=np.uint8)
    return (x, y, w, h)
