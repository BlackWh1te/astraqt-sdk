"""Dev host: run bots without Astra Qt (ADB, recordings, fake devices). Reference host for docs/PROTOCOL.md."""
from .backends import Backend, FakeBackend, HostError, ReplayBackend
from .host import DevHost

__all__ = ["DevHost", "Backend", "FakeBackend", "ReplayBackend", "HostError"]
