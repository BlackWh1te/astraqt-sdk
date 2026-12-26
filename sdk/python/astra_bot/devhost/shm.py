"""Host side of frame transport: two named shared-memory slots per run (Windows), inline base64 elsewhere."""
from __future__ import annotations

import base64
import sys
from typing import Any


class FrameSlots:
    def __init__(self, run_id: str, *, use_shm: bool | None = None) -> None:
        self.run_id = run_id
        self.use_shm = (sys.platform == "win32") if use_shm is None else use_shm
        self._maps: dict[int, Any] = {}
        self._capacity = 0
        self._generation = 0
        self._count = 0

    def _name(self, slot: int) -> str:
        return f"Local\\astra-bot-{self.run_id}-{self._generation}-{slot}"

    def write(self, data: bytes) -> dict[str, Any]:
        """Store one frame; returns the part of the `device.frame` result that tells the bot where it is."""
        if not self.use_shm:
            return {"inline": base64.b64encode(data).decode("ascii")}
        import mmap
        if len(data) > self._capacity:
            self.close()
            self._generation += 1
            self._capacity = max(len(data), 1)
            for slot in (0, 1):
                self._maps[slot] = mmap.mmap(-1, self._capacity, tagname=self._name(slot))
        slot = self._count % 2
        self._count += 1
        m = self._maps[slot]
        m.seek(0)
        m.write(data)
        return {"shm": {"name": self._name(slot), "size": len(data), "capacity": self._capacity}}

    def close(self) -> None:
        for m in self._maps.values():
            try:
                m.close()
            except Exception:  # noqa: BLE001
                pass
        self._maps.clear()
        self._capacity = 0
