"""Device backends of the dev host. Astra Qt has its own (scrcpy session, ADB); these mirror them for development.

* AdbBackend (adb.py) — a real phone or emulator over ADB.
* ReplayBackend — frames recorded with `astra-bot record`; input is written to a file instead of the phone.
* FakeBackend — a picture (or a function producing pictures) in memory; for tests and demos.
"""
from __future__ import annotations

import json
from pathlib import Path
import threading
import time
from typing import Any, Callable

import numpy as np

KEYCODES = {"back": 4, "home": 3, "recents": 187, "enter": 66, "del": 67, "volume_up": 24, "volume_down": 25,
            "power": 26, "menu": 82, "tab": 61, "escape": 111}


class HostError(Exception):
    """A protocol error the host returns to the bot (`code` from docs/PROTOCOL.md)."""

    def __init__(self, code: str, message: str = "") -> None:
        super().__init__(f"{code}: {message}")
        self.code = code
        self.message = message


class ReplayEnd(HostError):
    def __init__(self) -> None:
        super().__init__("device_lost", "the recording has no more frames")


class Backend:
    name = "base"
    kind = "phone"
    max_fingers = 10            # сколько пальцев держит device.touch

    def info(self) -> dict[str, Any]:
        raise NotImplementedError

    def frame(self) -> np.ndarray:
        raise NotImplementedError

    def tap(self, x: int, y: int) -> None:
        raise HostError("unsupported", "tap")

    def hold(self, x: int, y: int, ms: int) -> None:
        raise HostError("unsupported", "hold")

    def swipe(self, x1: int, y1: int, x2: int, y2: int, ms: int) -> None:
        raise HostError("unsupported", "swipe")

    def touch(self, action: str, pointer: int, x: int, y: int) -> None:
        raise HostError("unsupported", "multi-touch is not available on this backend")

    def key(self, code: int, action: str) -> None:
        raise HostError("unsupported", "key")

    def text(self, text: str) -> None:
        raise HostError("unsupported", "text")

    def foreground(self) -> str:
        return ""

    def app(self, action: str, package: str) -> None:
        raise HostError("unsupported", "apps")

    def clipboard(self, text: str | None) -> str:
        raise HostError("unsupported", "the clipboard works only in Astra Qt")

    def push_file(self, local: Path, name: str) -> str:
        raise HostError("unsupported", "files")

    def forward(self, remote: str) -> int:
        raise HostError("unsupported", "port forwarding")

    def close(self) -> None:
        pass


class FakeBackend(Backend):
    """In-memory device. `image` is a BGR array or a function (frame number) -> BGR array."""
    name = "fake"

    def __init__(self, image: np.ndarray | Callable[[int], np.ndarray], *, foreground: str = "",
                 model: str = "Fake phone") -> None:
        self._image = image
        self._count = 0
        self.foreground_package = foreground
        self.model = model
        self.actions: list[dict[str, Any]] = []
        self._lock = threading.Lock()

    def _current(self) -> np.ndarray:
        return self._image(self._count) if callable(self._image) else self._image

    def info(self) -> dict[str, Any]:
        h, w = self._current().shape[:2]
        return {"id": "fake:0", "kind": "phone", "model": self.model, "width": int(w), "height": int(h),
                "rotation": 0 if h >= w else 1}

    def frame(self) -> np.ndarray:
        image = self._current()
        self._count += 1
        return image

    def _record(self, **action: Any) -> None:
        with self._lock:
            self.actions.append(dict(action, ts=time.time()))

    def tap(self, x: int, y: int) -> None:
        self._record(kind="tap", x=x, y=y)

    def hold(self, x: int, y: int, ms: int) -> None:
        self._record(kind="hold", x=x, y=y, ms=ms)

    def swipe(self, x1: int, y1: int, x2: int, y2: int, ms: int) -> None:
        self._record(kind="swipe", x1=x1, y1=y1, x2=x2, y2=y2, ms=ms)

    def touch(self, action: str, pointer: int, x: int, y: int) -> None:
        self._record(kind="touch", action=action, pointer=pointer, x=x, y=y)

    def key(self, code: int, action: str) -> None:
        self._record(kind="key", code=code, action=action)

    def text(self, text: str) -> None:
        self._record(kind="text", text=text)

    def foreground(self) -> str:
        return self.foreground_package

    def app(self, action: str, package: str) -> None:
        self._record(kind="app", action=action, package=package)
        if action == "start":
            self.foreground_package = package
        elif action == "stop" and self.foreground_package == package:
            self.foreground_package = ""

    def clipboard(self, text: str | None) -> str:
        if text is not None:
            self._clip = text
        return getattr(self, "_clip", "")


class ReplayBackend(Backend):
    """Frames from `astra-bot record` (frames.jsonl + PNG files). Input goes to `actions-<time>.jsonl` in that folder."""
    name = "replay"

    def __init__(self, folder: str | Path, *, loop: bool = False, foreground: str = "") -> None:
        import cv2
        self._cv2 = cv2
        self.folder = Path(folder)
        index = self.folder / "frames.jsonl"
        if index.exists():
            rows = [json.loads(line) for line in index.read_text(encoding="utf-8").splitlines() if line.strip()]
            self.files = [self.folder / r["file"] for r in rows]
            self.meta = rows
        else:
            self.files = sorted(p for p in self.folder.iterdir() if p.suffix.lower() in (".png", ".jpg", ".jpeg"))
            self.meta = [{"file": p.name} for p in self.files]
        if not self.files:
            raise FileNotFoundError(f"no frames in {self.folder}")
        info_file = self.folder / "device.json"
        self._info = json.loads(info_file.read_text(encoding="utf-8")) if info_file.exists() else {}
        self.loop = loop
        self.position = 0
        self.foreground_package = foreground or str(self._info.get("foreground") or "")
        self.actions_file = self.folder / f"actions-{time.strftime('%Y%m%d-%H%M%S')}.jsonl"
        self.actions: list[dict[str, Any]] = []
        self._first = self._read(0)

    def _read(self, i: int) -> np.ndarray:
        data = np.fromfile(str(self.files[i]), dtype=np.uint8)
        image = self._cv2.imdecode(data, self._cv2.IMREAD_COLOR)
        if image is None:
            raise HostError("internal", f"cannot read {self.files[i].name}")
        return image

    def info(self) -> dict[str, Any]:
        h, w = self._first.shape[:2]
        return {"id": f"replay:{self.folder.name}", "kind": "replay", "model": self._info.get("model", "recording"),
                "width": int(w), "height": int(h), "rotation": 0 if h >= w else 1}

    def frame(self) -> np.ndarray:
        if self.position >= len(self.files):
            if not self.loop:
                raise ReplayEnd()
            self.position = 0
        image = self._read(self.position)
        self.position += 1
        return image

    def _record(self, **action: Any) -> None:
        action = dict(action, frame=self.position - 1, file=self.files[max(0, self.position - 1)].name)
        self.actions.append(action)
        with self.actions_file.open("a", encoding="utf-8") as f:
            f.write(json.dumps(action, ensure_ascii=False) + "\n")

    def tap(self, x: int, y: int) -> None:
        self._record(kind="tap", x=x, y=y)

    def hold(self, x: int, y: int, ms: int) -> None:
        self._record(kind="hold", x=x, y=y, ms=ms)

    def swipe(self, x1: int, y1: int, x2: int, y2: int, ms: int) -> None:
        self._record(kind="swipe", x1=x1, y1=y1, x2=x2, y2=y2, ms=ms)

    def touch(self, action: str, pointer: int, x: int, y: int) -> None:
        self._record(kind="touch", action=action, pointer=pointer, x=x, y=y)

    def key(self, code: int, action: str) -> None:
        self._record(kind="key", code=code, action=action)

    def text(self, text: str) -> None:
        self._record(kind="text", text=text)

    def foreground(self) -> str:
        return self.foreground_package

    def app(self, action: str, package: str) -> None:
        self._record(kind="app", action=action, package=package)
