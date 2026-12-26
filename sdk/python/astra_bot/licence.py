"""Play-time tickets (docs/PROTOCOL.md, `licence`).

* Bots use :class:`TicketGuard`: the SDK feeds it every `licence` message and stops the bot when no valid ticket is left.
* Hosts use :class:`TicketSigner`: Astra Qt and the dev host sign TEST tickets with a key that lives only on this PC.
  The licence server signs VERIFIED tickets; that key never leaves the server.
"""
from __future__ import annotations

import base64
import hashlib
import json
import os
from pathlib import Path
import threading
import time
from typing import Any, Callable

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey

CLOCK_GRACE_SEC = 120     # a late renewal is not the end yet
MAX_WINDOW_SEC = 900      # one ticket covers at most 15 minutes
TICKET_VERSION = 1


def b64u(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode("ascii").rstrip("=")


def unb64u(value: str) -> bytes:
    value = str(value or "")
    return base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))


def product_for(bot_id: str, kind: str) -> str:
    return ("bot:" if kind == "verified" else "devbot:") + bot_id


class TicketGuard:
    """Checks tickets for one run. Thread-safe.

    `keys` are the Ed25519 public keys (hex) allowed to sign; `kind` is "test" or "verified".

    Time. The clock of the PC may be wrong or moved, so it is not asked. The first ticket says what time it is on the
    side that signs, from there a clock that cannot be set runs on. A ticket of the server must carry the `nonce` this
    bot has made up for this run, and never be older than the last one: a ticket that was kept cannot be used again.
    """

    def __init__(self, *, bot_id: str, run_id: str, kind: str, keys: list[str] | tuple[str, ...], nonce: str = "",
                 clock: Callable[[], float] = time.monotonic) -> None:
        if kind not in ("test", "verified"):
            raise ValueError(f"unknown run kind {kind!r}")
        self.bot_id = bot_id
        self.run_id = run_id
        self.kind = kind
        self._keys = [Ed25519PublicKey.from_public_bytes(bytes.fromhex(k)) for k in keys if k]
        self._lock = threading.Lock()
        self._nonce = nonce
        self._clock = clock
        self._zero: float | None = None      # time of the signing side minus our clock
        self._issued = 0.0
        self._valid_until = 0.0
        self._data: dict[str, Any] = {}
        self._bound: tuple[str, str] | None = None
        self._devices = 0
        self._received = threading.Event()

    def _now(self) -> float:
        return float("inf") if self._zero is None else self._zero + self._clock()

    def now(self) -> float:
        """The time on the side that signs the tickets (the licence server)."""
        with self._lock:
            return self._now()

    def update(self, payload: str, signature: str) -> str | None:
        """Accept a ticket. Returns None, or a human-readable reason why it was refused."""
        if not self._keys:
            return "no licence key"
        try:
            raw = unb64u(payload)
            sig = unb64u(signature)
        except (ValueError, TypeError):
            return "bad ticket encoding"
        for key in self._keys:
            try:
                key.verify(sig, raw)
                break
            except InvalidSignature:
                continue
        else:
            return "bad ticket signature"
        try:
            data = json.loads(raw)
        except ValueError:
            return "bad ticket payload"
        if not isinstance(data, dict) or data.get("v") != TICKET_VERSION:
            return "unknown ticket version"
        if data.get("kind") != self.kind:
            return f"ticket is for a {data.get('kind')!r} run, this run is {self.kind!r}"
        if data.get("product") != product_for(self.bot_id, self.kind) or data.get("bot") != self.bot_id:
            return "ticket is for another bot"
        if data.get("run_id") != self.run_id:
            return "ticket is for another run"
        try:
            issued = float(data["issued_at"])
            until = float(data["valid_until"])
            devices = int(data.get("devices", 0))
        except (KeyError, TypeError, ValueError):
            return "ticket has no validity window"
        if issued <= 0 or until <= issued or until - issued > MAX_WINDOW_SEC or devices < 1:
            return "ticket window or device count is invalid"
        if self.kind == "test" and devices != 1:
            return "a test ticket allows exactly one device"
        if self.kind == "verified" and (not self._nonce or data.get("nonce") != self._nonce):
            return "ticket was not made for this start of the bot"
        if self.kind == "test" and time.time() >= until + CLOCK_GRACE_SEC:
            return "ticket has expired"  # signed on this PC, so its clock is the right one
        scope = (str(data.get("account") or ""), str(data.get("hwid") or ""))
        with self._lock:
            if self._bound is None:
                self._bound = scope
            elif self._bound != scope:
                return "ticket belongs to another account or PC"
            if issued < self._issued:
                return "ticket is older than the last one"
            here = self._clock()
            # The clock of the signing side is never behind the newest ticket.
            self._zero = issued - here if self._zero is None else max(self._zero, issued - here)
            if self._now() >= until + CLOCK_GRACE_SEC:
                return "ticket has expired"
            self._issued, self._valid_until, self._devices, self._data = issued, until, devices, data
        self._received.set()
        return None

    def valid(self) -> bool:
        with self._lock:
            return self._now() < self._valid_until + CLOCK_GRACE_SEC

    @property
    def data(self) -> dict[str, Any]:
        """The newest accepted ticket: `plan`, `pass`, `denied` (docs/PROTOCOL.md)."""
        with self._lock:
            return self._data

    def wait(self, timeout: float) -> bool:
        return self._received.wait(timeout) and self.valid()

    def interrupt(self) -> None:
        self._received.set()

    @property
    def valid_until(self) -> float:
        with self._lock:
            return self._valid_until

    @property
    def devices(self) -> int:
        with self._lock:
            return self._devices


class TicketSigner:
    """Signs tickets. Hosts use it for TEST tickets with a per-PC key; tests use it with throwaway keys."""

    def __init__(self, private_key: Ed25519PrivateKey) -> None:
        self._key = private_key

    @classmethod
    def generate(cls) -> "TicketSigner":
        return cls(Ed25519PrivateKey.generate())

    @classmethod
    def load_or_create(cls, path: Path) -> "TicketSigner":
        """Per-PC test key. Created on first use; only the public half ever leaves this PC (in `hello`)."""
        path = Path(path)
        if path.exists():
            key = serialization.load_pem_private_key(path.read_bytes(), password=None)
            if not isinstance(key, Ed25519PrivateKey):
                raise ValueError(f"{path} is not an Ed25519 key")
            return cls(key)
        path.parent.mkdir(parents=True, exist_ok=True)
        key = Ed25519PrivateKey.generate()
        pem = key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                                serialization.NoEncryption())
        tmp = path.with_suffix(".tmp")
        tmp.write_bytes(pem)
        os.replace(tmp, path)
        return cls(key)

    @property
    def public_hex(self) -> str:
        return self._key.public_key().public_bytes(serialization.Encoding.Raw,
                                                   serialization.PublicFormat.Raw).hex()

    def sign(self, payload: dict[str, Any]) -> dict[str, str]:
        raw = json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8")
        return {"payload": b64u(raw), "signature": b64u(self._key.sign(raw))}

    def ticket(self, *, bot_id: str, run_id: str, kind: str = "test", account: str, hwid: str,
               devices: int = 1, window: int = MAX_WINDOW_SEC, now: float | None = None, **more: Any) -> dict[str, str]:
        t = time.time() if now is None else now
        return self.sign({
            "v": TICKET_VERSION, "kind": kind, "product": product_for(bot_id, kind), "bot": bot_id,
            "run_id": run_id, "account": account, "hwid": hwid, "devices": devices,
            "issued_at": int(t), "valid_until": int(t) + int(window), **more,
        })


def digest(*parts: str) -> str:
    """Short stable hash used for `account` / `hwid` in tickets (raw ids never go to bots)."""
    return hashlib.sha256("\x1f".join(parts).encode("utf-8")).hexdigest()[:24]
