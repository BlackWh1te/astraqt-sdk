"""Astra Bot SDK — write bots that run inside Astra Qt.

    from astra_bot import Bot, run, vision

See docs/dev/ for the guide and docs/PROTOCOL.md for the wire protocol.
"""
from . import vision
from .bot import SDK_VERSION, Bot, run
from .errors import (EXIT_DEVICE_LOST, EXIT_ERROR, EXIT_LICENCE, EXIT_OK, EXIT_PROTOCOL, CallError, DeviceLost,
                     ManifestError, Stopped)
from .frame import Frame, Match, Point, Viewport
from .hours import NoHours, Plan, Play
from .screen import Screen
from .series import Job, PlayedMatch, Progress, Report, Series
from .ui import Panel, Ui, UiEvent
from .controls import Keys, Mouse
from .workspace import Action, Clip, Roster

__version__ = SDK_VERSION
__all__ = [
    "Bot", "run", "vision", "Frame", "Match", "Point", "Viewport", "Stopped", "CallError", "DeviceLost",
    "ManifestError", "Panel", "Ui", "UiEvent", "NoHours", "Plan", "Play",
    "Series", "Job", "PlayedMatch", "Progress", "Report", "Action", "Clip", "Roster", "Keys", "Mouse", "Screen",
    "EXIT_OK", "EXIT_ERROR", "EXIT_LICENCE", "EXIT_PROTOCOL", "EXIT_DEVICE_LOST", "__version__",
]
