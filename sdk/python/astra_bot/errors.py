"""Exceptions and exit codes of the Astra Bot SDK (see docs/PROTOCOL.md)."""
from __future__ import annotations

EXIT_OK = 0
EXIT_ERROR = 1
EXIT_LICENCE = 2
EXIT_PROTOCOL = 3
EXIT_DEVICE_LOST = 4


class AstraBotError(Exception):
    """Base class of SDK errors."""


class Stopped(BaseException):
    """Raised inside the bot when the host (or the bot itself) asked to stop.

    Like KeyboardInterrupt it derives from BaseException, so `except Exception:` in bot code does not swallow a stop.
    """

    def __init__(self, reason: str = "stop", code: int = EXIT_OK) -> None:
        super().__init__(reason)
        self.reason = reason
        self.code = code


class CallError(AstraBotError):
    """A host method failed. `code` is one of the protocol error codes (bad_params, not_permitted, ...)."""

    def __init__(self, code: str, message: str = "", method: str = "") -> None:
        super().__init__(f"{method}: {code}: {message}" if method else f"{code}: {message}")
        self.code = code
        self.message = message
        self.method = method


class DeviceLost(CallError):
    """The phone or emulator disconnected."""


class LicenceError(AstraBotError):
    """No valid play-time ticket."""


class ManifestError(AstraBotError):
    """astra-bot.json is missing or invalid. `problems` lists every problem found."""

    def __init__(self, problems: list[str]) -> None:
        super().__init__("; ".join(problems))
        self.problems = problems
