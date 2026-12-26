"""A verified build runs only its own bot: `_build.VERIFIED` + `_build.BOT_ID` (P0-4 of docs/SECURITY_REVIEW_BOTS.md).

The runtime is driven here without a real host: a pair of pipes stands in for stdin/stdout, the test writes the
`hello` of the host itself and reads back what the bot sent (`ready`, `stopped`).
"""
from __future__ import annotations

import json
import logging
import os
from pathlib import Path
import sys
import time
from typing import Any

import pytest

from astra_bot import _build, bot as bot_mod
from astra_bot.bot import Bot
from astra_bot.errors import EXIT_LICENCE
from astra_bot.protocol import PROTOCOL_VERSION, encode
from conftest import write_bot

BOT_ID = "test.bot"
RUN_ID = "r-verified-1"

SOURCE = """
from astra_bot import Bot, run


class B(Bot):
    def loop(self):
        return False


if __name__ == "__main__":
    run(B)
"""


class _Idle(Bot):
    """Never reached in these tests: the run stops on the licence check before on_start()."""

    def loop(self) -> bool:
        return False


class _Streams:
    """Stand-in for sys.stdin / sys.stdout: the runtime only needs the raw `.buffer`."""

    def __init__(self, buffer: Any) -> None:
        self.buffer = buffer


def hello_message(kind: str = "verified") -> dict[str, Any]:
    return {"type": "hello", "protocol": PROTOCOL_VERSION, "host": {"name": "test-host", "version": "1.0.0"},
            "run": {"id": RUN_ID, "kind": kind, "started_at": time.time()},
            "bot": {"id": BOT_ID, "version": "1.0.0"}, "device": {}, "mode": "", "settings": {}, "permissions": [],
            "licence": {"kind": kind, "key": ""}}


def run_runtime(folder: Path, hello: dict[str, Any], monkeypatch: pytest.MonkeyPatch) -> tuple[int, dict[str, Any]]:
    """Run `_Runtime` against a fake host that only says `hello`. Returns (exit code, the `stopped` message)."""
    monkeypatch.setattr(bot_mod, "LICENCE_TIMEOUT", 0.3)        # no ticket ever comes in these tests
    to_bot_r, to_bot_w = os.pipe()
    to_host_r, to_host_w = os.pipe()
    reader, writer = os.fdopen(to_bot_r, "rb"), os.fdopen(to_host_w, "wb")
    monkeypatch.setattr(sys, "stdin", _Streams(reader))
    monkeypatch.setattr(sys, "stdout", _Streams(writer))
    os.write(to_bot_w, encode(hello))
    root = logging.getLogger()
    handlers, level = list(root.handlers), root.level
    try:
        code = bot_mod._Runtime(_Idle, folder).run()
        writer.close()
        with os.fdopen(to_host_r, "rb") as out:
            messages = [json.loads(line) for line in out.read().splitlines() if line.strip()]
    finally:
        root.handlers, root.level = handlers, level             # the runtime adds its own log handler
        os.close(to_bot_w)
        try:
            reader.close()
        except OSError:
            pass
    stopped = [m for m in messages if m.get("type") == "stopped"]
    assert stopped, messages
    return code, stopped[-1]


# ------------------------------------------------------------------ refused
def test_verified_build_without_a_bot_id_refuses_to_run(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    folder = write_bot(tmp_path / "verified", SOURCE, bot_id=BOT_ID)
    monkeypatch.setattr(_build, "VERIFIED", True)
    monkeypatch.setattr(_build, "BOT_ID", "")
    code, stopped = run_runtime(folder, hello_message("verified"), monkeypatch)
    assert code == EXIT_LICENCE
    assert stopped["reason"] == "verified_build_needs_verified_run"


def test_verified_build_refuses_the_manifest_of_another_bot(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    folder = write_bot(tmp_path / "free", SOURCE, bot_id=BOT_ID)
    monkeypatch.setattr(_build, "VERIFIED", True)
    monkeypatch.setattr(_build, "BOT_ID", "other.paid")
    code, stopped = run_runtime(folder, hello_message("verified"), monkeypatch)
    assert code == EXIT_LICENCE
    assert stopped["reason"] == "verified_build_needs_verified_run"


# ------------------------------------------------------------------ allowed
def test_verified_build_with_its_own_bot_id_passes_the_check(tmp_path: Path,
                                                             monkeypatch: pytest.MonkeyPatch) -> None:
    folder = write_bot(tmp_path / "verified", SOURCE, bot_id=BOT_ID)
    monkeypatch.setattr(_build, "VERIFIED", True)
    monkeypatch.setattr(_build, "BOT_ID", BOT_ID)
    code, stopped = run_runtime(folder, hello_message("verified"), monkeypatch)
    assert stopped["reason"] != "verified_build_needs_verified_run"
    assert stopped["reason"] == "no_licence"                    # the run waited for a ticket, nobody sent one
    assert code == EXIT_LICENCE
