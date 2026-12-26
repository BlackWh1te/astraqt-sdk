"""ADB backend of the dev host: raw `screencap` (no PNG on the phone) and one long-lived `adb shell` for input.

Astra Qt is much faster (scrcpy stream, ~1 ms frames); this backend is for developing without Astra Qt.
"""
from __future__ import annotations

import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import sys
import threading
import time
from typing import Any

import numpy as np

from .backends import Backend, HostError

_NO_WINDOW = 0x08000000 if sys.platform == "win32" else 0


def find_adb(explicit: str | None = None) -> str | None:
    """adb.exe: --adb, $ASTRA_ADB, the one next to Astra Qt, PATH, Android SDK.

    Astra Qt's own adb comes first on purpose: a client of a different adb build may restart the running adb
    server and drop Astra Qt's connection to the phone.
    """
    candidates: list[str] = []
    if explicit:
        candidates.append(explicit)
    if os.environ.get("ASTRA_ADB"):
        candidates.append(os.environ["ASTRA_ADB"])
    local = os.environ.get("LOCALAPPDATA", "")
    exe = "adb.exe" if sys.platform == "win32" else "adb"
    for base in (Path(local) / "Programs" / "Astra Qt", Path("D:/Programs/Astra Qt")):
        candidates.append(str(base / exe))
    found = shutil.which("adb")
    if found:
        candidates.append(found)
    for base in (Path(local) / "Android" / "Sdk" / "platform-tools", Path("D:/Android/Sdk/platform-tools"),
                 Path(os.environ.get("ANDROID_HOME", "") or "/nonexistent") / "platform-tools"):
        candidates.append(str(base / exe))
    for c in candidates:
        if c and Path(c).is_file():
            return str(Path(c))
    return None


def _run(args: list[str], timeout: float = 10.0) -> subprocess.CompletedProcess:
    try:
        return subprocess.run(args, capture_output=True, timeout=timeout, creationflags=_NO_WINDOW)
    except subprocess.TimeoutExpired as exc:
        raise HostError("timeout", f"{' '.join(args[1:4])}: no answer in {timeout:.0f} s") from exc
    except OSError as exc:
        raise HostError("device_lost", str(exc)) from exc


def list_devices(adb: str) -> list[dict[str, str]]:
    out = _run([adb, "devices", "-l"], 15).stdout.decode("utf-8", "replace")
    devices = []
    for line in out.splitlines()[1:]:
        parts = line.split()
        if len(parts) < 2:
            continue
        info = {"serial": parts[0], "state": parts[1]}
        for p in parts[2:]:
            if ":" in p:
                k, v = p.split(":", 1)
                info[k] = v
        devices.append(info)
    return devices


def pick_device(adb: str, serial: str | None) -> str:
    devices = [d for d in list_devices(adb) if d["state"] == "device"]
    if serial:
        if not any(d["serial"] == serial for d in devices):
            raise HostError("device_lost", f"device {serial} is not connected (adb devices)")
        return serial
    if not devices:
        raise HostError("device_lost", "no device: connect a phone with USB debugging on, or start an emulator")
    if len(devices) > 1:
        names = ", ".join(d["serial"] for d in devices)
        raise HostError("bad_params", f"several devices connected ({names}); choose one with --device")
    return devices[0]["serial"]


class AdbBackend(Backend):
    name = "adb"
    max_fingers = 1

    def __init__(self, adb: str, serial: str, capture: str | None = None) -> None:
        self.adb = adb
        self.serial = serial
        self._shell: subprocess.Popen | None = None
        self._lock = threading.Lock()
        self._model = ""
        self._size: tuple[int, int] = (0, 0)
        self.kind = "emulator" if serial.startswith(("emulator-", "127.0.0.1:", "localhost:")) else "phone"
        # raw = exact pixels, big transfer; jpeg = `screencap -j` (newer Android), ~2-3x faster on big screens,
        # slightly lossy; png = exact, slow to encode on the phone. auto = time raw and jpeg once, keep the faster.
        self.capture = (capture or os.environ.get("ASTRA_ADB_CAPTURE") or "auto").lower()
        if self.capture not in ("auto", "raw", "jpeg", "png"):
            raise HostError("bad_params", "capture is auto, raw, jpeg or png")

    # --------------------------------------------------------------- helpers
    def _adb(self, *args: str, timeout: float = 10.0) -> bytes:
        result = _run([self.adb, "-s", self.serial, *args], timeout)
        if result.returncode != 0:
            text = (result.stderr or result.stdout).decode("utf-8", "replace").strip()
            if "not found" in text or "offline" in text or "unauthorized" in text:
                raise HostError("device_lost", text)
            raise HostError("internal", text or f"adb {' '.join(args[:2])} failed")
        return result.stdout

    def shell_out(self, command: str, timeout: float = 10.0) -> str:
        return self._adb("shell", command, timeout=timeout).decode("utf-8", "replace")

    def _send(self, command: str) -> None:
        """Input goes through one persistent shell: no new adb process per tap."""
        with self._lock:
            if self._shell is None or self._shell.poll() is not None:
                self._shell = subprocess.Popen([self.adb, "-s", self.serial, "shell"], stdin=subprocess.PIPE,
                                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                               creationflags=_NO_WINDOW)
            try:
                assert self._shell.stdin is not None
                self._shell.stdin.write((command + "\n").encode("utf-8"))
                self._shell.stdin.flush()
            except OSError as exc:
                self._shell = None
                raise HostError("device_lost", f"adb shell closed: {exc}") from exc

    # ------------------------------------------------------------------ info
    def info(self) -> dict[str, Any]:
        if not self._model:
            self._model = self.shell_out("getprop ro.product.model", 5).strip() or self.serial
        if self._size == (0, 0):
            self.frame()
        w, h = self._size
        return {"id": f"{self.kind}:{self.serial}", "kind": self.kind, "model": self._model, "width": w,
                "height": h, "rotation": 0 if h >= w else 1, "serial": self.serial}

    def frame(self) -> np.ndarray:
        if self.capture == "auto":
            t = time.perf_counter()
            image = self._frame_raw()
            raw_time = time.perf_counter() - t
            try:
                t = time.perf_counter()
                self._frame_encoded("-j")
                jpeg_time = time.perf_counter() - t
            except HostError:
                jpeg_time = float("inf")
            self.capture = "jpeg" if jpeg_time < raw_time * 0.7 else "raw"
            return image
        if self.capture == "jpeg":
            return self._frame_encoded("-j")
        if self.capture == "png":
            return self._frame_encoded("-p")
        return self._frame_raw()

    def _frame_encoded(self, flag: str) -> np.ndarray:
        import cv2
        data = self._adb("exec-out", "screencap", flag, timeout=15)
        image = cv2.imdecode(np.frombuffer(data, dtype=np.uint8), cv2.IMREAD_COLOR) if data[:2] in (
            b"\xff\xd8", b"\x89P") else None
        if image is None:
            raise HostError("unsupported", f"screencap {flag} is not supported on this device")
        self._size = (int(image.shape[1]), int(image.shape[0]))
        return image

    def _frame_raw(self) -> np.ndarray:
        data = self._adb("exec-out", "screencap", timeout=15)
        if len(data) < 12:
            raise HostError("device_lost", "empty screencap")
        w, h, fmt = struct.unpack_from("<III", data, 0)
        pixels = w * h * 4
        header = len(data) - pixels
        if w == 0 or h == 0 or header not in (12, 16):
            raise HostError("internal", f"unexpected screencap size {len(data)} for {w}x{h}")
        if fmt not in (1, 2):
            raise HostError("unsupported", f"screencap pixel format {fmt}")
        rgba = np.frombuffer(data, dtype=np.uint8, count=pixels, offset=header).reshape(h, w, 4)
        self._size = (int(w), int(h))
        return np.ascontiguousarray(rgba[:, :, 2::-1])

    # ----------------------------------------------------------------- input
    def tap(self, x: int, y: int) -> None:
        self._send(f"input tap {x} {y}")

    def hold(self, x: int, y: int, ms: int) -> None:
        self._send(f"input swipe {x} {y} {x} {y} {ms}")

    def swipe(self, x1: int, y1: int, x2: int, y2: int, ms: int) -> None:
        self._send(f"input swipe {x1} {y1} {x2} {y2} {ms}")

    def touch(self, action: str, pointer: int, x: int, y: int) -> None:
        if pointer != 0:
            raise HostError("unsupported", "ADB input knows one finger; multi-touch works in Astra Qt")
        self._send(f"input motionevent {action.upper()} {x} {y}")

    def key(self, code: int, action: str) -> None:
        if action == "press":
            self._send(f"input keyevent {code}")
        elif action == "down":
            self._send(f"input keyevent --longpress {code}")
        else:
            pass  # `input` has no separate key-up; a press already released the key

    def text(self, text: str) -> None:
        if not text.isascii():
            raise HostError("unsupported", "ADB input types only ASCII; Astra Qt types any text")
        escaped = text.replace("'", "'\\''").replace(" ", "%s")
        self._send(f"input text '{escaped}'")

    # ------------------------------------------------------------------ apps
    def foreground(self) -> str:
        out = self.shell_out("dumpsys activity activities | grep -E 'topResumedActivity|mResumedActivity'", 8)
        m = re.search(r"\s([A-Za-z0-9_.]+)/[A-Za-z0-9_.$]+", out)
        return m.group(1) if m else ""

    def app(self, action: str, package: str) -> None:
        if action == "start":
            self.shell_out(f"monkey -p {package} -c android.intent.category.LAUNCHER 1", 15)
        elif action == "stop":
            self.shell_out(f"am force-stop {package}", 10)
        else:
            raise HostError("bad_params", f"unknown app action {action}")

    def push_file(self, local: Path, name: str) -> str:
        remote = f"/sdcard/Download/{name}"
        self._adb("push", str(local), remote, timeout=120)
        return remote

    def forward(self, remote: str) -> int:
        if not re.fullmatch(r"(tcp:\d{1,5}|localabstract:[A-Za-z0-9_.-]{1,64})", remote):
            raise HostError("bad_params", "remote is tcp:<port> or localabstract:<name>")
        out = self._adb("forward", "tcp:0", remote).decode("ascii", "replace").strip()
        try:
            return int(out.splitlines()[-1])
        except (ValueError, IndexError) as exc:
            raise HostError("internal", f"adb forward said {out!r}") from exc

    def close(self) -> None:
        with self._lock:
            if self._shell is not None:
                try:
                    self._shell.stdin.close()  # type: ignore[union-attr]
                    self._shell.wait(3)
                except Exception:  # noqa: BLE001
                    self._shell.kill()
                self._shell = None


def bench(backend: AdbBackend, count: int = 5) -> dict[str, float]:
    """Frame capture timing (ms) for `astra-bot bench`."""
    times = []
    for _ in range(count):
        t = time.perf_counter()
        backend.frame()
        times.append((time.perf_counter() - t) * 1000)
    times.sort()
    return {"frames": count, "min_ms": times[0], "median_ms": times[len(times) // 2], "max_ms": times[-1]}
