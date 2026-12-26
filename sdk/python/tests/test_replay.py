"""Running a bot over a recording: ReplayBackend feeds frames from disk and writes taps to a file."""
from __future__ import annotations

import json
from pathlib import Path

import cv2
import pytest

from astra_bot.devhost.backends import ReplayBackend
from conftest import finish, gradient_image, log_text

REPLAY_BOT = """
from astra_bot import Bot, run


class B(Bot):
    def loop(self):
        frame = self.device.frame()
        self.log.info("frame %d %dx%d", frame.seq, frame.width, frame.height)
        self.device.tap(0.5, 0.5)


if __name__ == "__main__":
    run(B)
"""


@pytest.fixture
def recording(tmp_path: Path) -> Path:
    folder = tmp_path / "recording"
    folder.mkdir()
    rows = []
    for i in range(3):
        image = gradient_image(64, 48)
        image[0:8, 0:8] = (i * 60, 255 - i * 60, 30)      # make the frames distinguishable
        name = f"{i:06d}.png"
        ok, data = cv2.imencode(".png", image)
        assert ok
        (folder / name).write_bytes(data.tobytes())
        rows.append({"file": name, "seq": i, "ts": 1766150000.0 + i, "width": 64, "height": 48})
    (folder / "frames.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    (folder / "device.json").write_text(json.dumps({"model": "recording", "foreground": "com.a.b"}),
                                        encoding="utf-8")
    return folder


def test_replay_runs_until_the_recording_ends(bot_folder, make_host, recording: Path) -> None:
    folder = bot_folder(REPLAY_BOT)
    backend = ReplayBackend(recording)
    assert backend.info()["width"] == 64 and backend.info()["kind"] == "replay"

    host = make_host(folder, backend)
    host.start()

    assert finish(host) == 0
    assert host.stopped_reason == "replay_end"
    assert "frame 3 64x48" in log_text(host)

    assert len(backend.actions) == 3
    assert backend.actions_file.is_file()
    rows = [json.loads(line) for line in backend.actions_file.read_text(encoding="utf-8").splitlines() if line.strip()]
    assert len(rows) == 3
    assert [r["kind"] for r in rows] == ["tap", "tap", "tap"]
    assert [r["frame"] for r in rows] == [0, 1, 2]
    assert [r["file"] for r in rows] == ["000000.png", "000001.png", "000002.png"]
    assert all(r["x"] == 32 and r["y"] == 24 for r in rows)
    assert len(host.actions) == 3


WORKSPACE_REPLAY_BOT = """
from astra_bot import Bot, run


class B(Bot):
    def loop(self):
        self.device.frame()

    def on_stop(self, reason):
        self.log.info("прощаюсь: %s", reason)
        self.device.tap(0.5, 0.5)        # бот с рабочим местом: ввод уже закрыт, но падать нельзя
        self.log.info("попрощался")


if __name__ == "__main__":
    run(B)
"""


def test_the_end_of_a_recording_closes_the_input_like_the_stop_button(bot_folder, make_host, recording: Path) -> None:
    """`replay_end` — такой же «Стоп»: у бота с workspace ввод закрыт, on_stop доходит до конца."""
    folder = bot_folder(WORKSPACE_REPLAY_BOT, workspace={"version": 1})
    backend = ReplayBackend(recording)
    host = make_host(folder, backend)
    host.start()

    assert finish(host) == 0, log_text(host)
    assert host.stopped_reason == "replay_end"
    assert "прощаюсь: replay_end" in log_text(host)
    assert "попрощался" in log_text(host), "on_stop не дошёл до конца"
    assert [a for a in backend.actions if a["kind"] == "tap"] == [], "ввод после «Стоп» закрыт"
