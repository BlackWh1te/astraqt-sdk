# Moving to SDK 1.3.0

## From SDK 1.2.0

You do not have to change the code: a bot without the `workspace` field works as it did before. Check these points.

| It was | It is now |
|---|---|
| `device.touch` answered `unsupported` | it works: 10 fingers on a phone in Astra Qt and on the demo screen, 1 over ADB |
| up to 40 settings | up to 120; above 40 — set `"min_host": "1.5.0"` |
| templates grew with the long side of the screen | they grow with the short side, like the game's own interface; if nothing is found, the old way is tried too |
| taps worked in `on_stop` | they still do while the bot has no `workspace`. With `workspace` "Stop" closes the input at once, and `on_stop` is left to save the data |

The package is now called `astraqt-sdk`; the code still says `from astra_bot import ...` and the command is still `astra-bot`.
Remove the old one first: both put their files into the same folder, and removing the old one later breaks the new one.

```powershell
pip uninstall astra-bot
pip install astraqt-sdk
```

The order of the move: the new SDK → `astra-bot check .` → add `workspace` → check it
on the demo screen → check it on a phone. Set `"min_host": "1.5.0"` if the bot makes no sense without the new tabs.

Astra Qt 1.4.2 and older know neither `workspace` nor `min_host`: they start the bot. So check it in the bot too (an example for a bot with a queue, `workspace.series`):

```python
def on_start(self):
    if not self.series.available:
        self.log.error("Astra Qt 1.5.0 or newer is needed")
        self.stop()
```

## From an external controller (your own window or a web panel)

| In the controller | In Astra Qt |
|---|---|
| a web page with the "Start" and "Stop" buttons | the header of the workspace, no code needed |
| a list of characters and their portraits | `workspace.collections`, the pictures in the package; the user may replace them with their own |
| counters of wins and losses | drop them: with `self.series` the app keeps the score |
| a file with the statistics | "History" → "Import…": a JSON with a list of `matches` (`id`, `result`, `hero`, `started_at`); importing it again creates no duplicates |
| settings in a file of your own | `settings` with `group`, `unit`, `depends_on`, `scopes` |
| a choice of strategy | `workspace.profiles` + `profiles = {...}` in the bot class |
| your own ADB and `minitouch` | `self.device.finger()`, the `adb` permission is not needed |
| screen recording | the "Recordings" tab, no code needed |
| window capture or scrcpy | `self.device.frame()`, `screen.max_fps` up to 30 |
| a log in a file | `self.log` |

What is not there yet:

- tabs of your own with any layout you like: only the collections, fields, pictures and buttons from the schema;
- more than 30 frames per second, and frames straight in the memory of the graphics card;
- the sound of the game, the clipboard, macros and questions to the AI from the bot;
- several devices for one test bot;
- a recording exact to better than 2 seconds: if another app covers the game and goes away within 2 s, those frames may get into the video;
- several fingers over bare ADB;
- working in the background while Astra Qt is closed.
