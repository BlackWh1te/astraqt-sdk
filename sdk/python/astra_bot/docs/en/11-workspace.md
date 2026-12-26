# The workspace: heroes, the queue, history, recordings

You need **Astra Qt 1.5.0** and **SDK 1.3.0**. You describe the bot with data in `astra-bot.json`, and the user drives it
inside Astra Qt: a bot has no window, no web page and no server of its own. The exact rules of the protocol are in
[WORKSPACE.md](../WORKSPACE.md), and a ready example is `examples/workspace-demo`.

## What the user gets

| Tab | Where it comes from |
|---|---|
| Overview | everybody has it: the progress, the frames, the latency, the preview with your areas, the `status_fields` fields |
| Heroes (or your own name for it) | `workspace.collections` + `self.collections[...].update()` |
| Queue | `workspace.series` + `self.series` |
| Settings | `settings`, everybody has it |
| Images | `icon`, `cover`, the pictures of the heroes and the modes; the user may replace any of them |
| History | everybody has the sessions, the matches come from `self.series` |
| Journal, Recordings | everybody has them, no code needed |

## The shortest bot with a queue

```python
from astra_bot import Bot, run

class Arena(Bot):
    def loop(self):
        job = self.series.next()              # waits while paused; None — the goal is reached or the queue has run out
        if job is None:
            return False
        self.open_hero(job.hero)              # your code: pick job.hero and the mode job.mode
        self.find_match()                     # the search; it was cancelled — just return, the match has not begun
        with self.series.match(job, id=self.read_match_id()) as match:
            while (result := self.see_result()) is None:
                self.play_step(job)
            match.result(result, trophies=self.see_trophies())

if __name__ == "__main__":
    run(Arena)
```

```json
"workspace": {
  "version": 1,
  "collections": [ { "id": "heroes", "title": "Heroes", "singular": "hero", "source": "data/heroes.json",
    "fields": [ { "key": "level", "label": "Level", "type": "int", "role": "level" },
                { "key": "trophies", "label": "Trophies", "type": "int", "role": "trophies" } ] } ],
  "series": { "collection": "heroes", "goals": ["matches", "wins", "trophies", "time"] }
}
```

## The app counts the matches

- `self.series.next()` — "who to play next". It checks the goal, the queue, the pause after the match and the review.
- `with self.series.match(job, id=...)` — the beginning and the end of one match. The `id` must be its own for every match: the
  number of the battle from the game, or `run-number`. Without an `id` the SDK makes one up, but then this very match cannot be
  carried on after the bot crashes.
- `match.result("win" | "loss" | "draw" | "unknown", trophies=8)`. The result screen is visible for many frames: send it as many
  times as you like, it counts once. Did not recognise it — say `"unknown"` honestly: the series stops, and the user sets the outcome themselves.
- `match.result(...)` and `report(...)` return the answer of the app: `counted`, `duplicate`, `conflict` (another outcome is already
  recorded), `goal_reached`, `hold`, `progress`.
- `match.cancel("device_lost")` — the match fell through and does not count. If you leave the `with` through an error or through "Stop", the SDK cancels it by itself.
- Leaving the `with` with no result and no cancel is the same as `"unknown"`.
- `self.series.report(id, result)` — send a result later, for a match that was interrupted in the previous run, for example
  (`self.series.open_match`).

## Heroes

```python
self.collections["heroes"].update({"ember": {"level": 9, "trophies": 512}}, source="screen")
```

Send only what you have read. A field nothing is known about is shown by the app as a dash, not as a zero. The number of matches
and the win rate are counted by the app from the history.

## Behaviour profiles

```python
class Arena(Bot):
    profiles = {"calm": CalmStyle, "bold": BoldStyle}   # ordinary classes of the bot
    def play_step(self, job):
        self.behaviour().step(self)                     # the profile object chosen for this match
```

The object is created once per run: `CalmStyle()`, or `CalmStyle(bot)` if the constructor needs the bot. In the manifest
`workspace.profiles` carries the same `id`s. The app passes only the `id`: it cannot be used to load or run
somebody else's code.

## Recognition areas and actions

```python
self.regions([{"label": "ball", "x": .41, "y": .30, "w": .05, "h": .08, "score": .93}])   # seen in "Overview"

def on_action(self, action):                 # a button from workspace.actions
    if action.id == "scan_heroes":
        return f"Heroes read: {self.scan()}"   # the user will see this text
```

The boxes disappear by themselves after 1.5 s (`ttl_ms`). `regions()` returns `False` when this set was skipped: too many per second.

## Two fingers at once

```python
with self.device.finger(0, (0.2, 0.75)) as move, self.device.finger(1, (0.85, 0.75)) as aim:
    move.move((0.25, 0.70))
    aim.move((0.80, 0.60))
```

Leaving the `with` releases the finger even on an error, and on a pause, on "Stop" and when the device is lost the app does it
itself. A pause in the middle: the SDK waits and puts the finger down again on the next `move`. You need a phone or an emulator
opened in Astra Qt, or the demo screen; over bare ADB only one finger works. Movements: up to 120 per second for all of them together.

If another app covers the game (a call, a notification), the SDK waits for its return and presses nothing.

Frames and fingers may live in different threads: a slow frame does not hold the touches up.

## More than four frames per second

`"screen": { "max_fps": 15 }` in the manifest, up to 30. Ask for as many as you can process. The real rate and the latency are
shown on "Overview". On a still screen the phone sends no new frames: the last frame arrives 150–500 ms later.

## Without a phone: the demo screen

Pick the "Demo screen" device or run `astra-bot run . --demo --goal matches:10`. With a scenario of your own
(`workspace.demo`) it is a simple game: screens, buttons, sticks, match outcomes. Check on it everything that is hard to catch
live: `"results": ["win", "unknown", "lost", "cancel"]`, the buttons "Minimise the game" and "Disconnect", the sizes 1600×900, 1600×896, 1920×1080.

## A neural network in your own .venv

Astra Qt starts the bot from the `.venv` in its folder when there is one. The built-in Python (3.12, numpy, OpenCV, the SDK) then takes no part.

```powershell
py -3.12 -m venv .venv
.venv\Scripts\python -m pip install astraqt-sdk onnxruntime-directml
```

| Python | onnxruntime-directml |
|---|---|
| 3.11, 3.12, 3.13, 3.14 | 1.24.4 |
| 3.10 | 1.23.0 |

- Install **only one** package: `onnxruntime-directml` and `onnxruntime` overwrite each other. The CPU is in both.
- `import onnxruntime` before `numpy`, `cv2` and `astra_bot`: the library looks for its own `DirectML.dll` next to itself.
- DirectML needs `enable_mem_pattern = False` and the sequential mode.
- The fallback is the same code with another provider:

```python
import onnxruntime as ort

def session(path):
    options = ort.SessionOptions()
    options.enable_mem_pattern = False
    options.execution_mode = ort.ExecutionMode.ORT_SEQUENTIAL
    for providers in (["DmlExecutionProvider", "CPUExecutionProvider"], ["CPUExecutionProvider"]):
        try:
            return ort.InferenceSession(path, options, providers=providers)
        except Exception:                      # no graphics card with DirectX 12, or the memory is busy
            continue
    raise RuntimeError("the model loaded neither on the graphics card nor on the processor")
```

Load the model in `on_start`: the bot has 20 seconds for `ready`, so not at module level. A `.venv` is no good for the
catalogue: verified bots run on the built-in Python, so agree the libraries with us in advance.

## Where the data lives

- `self.data_dir` — the bot folder, write whatever you like into it.
- The history, the queue, the replaced pictures, the journal and the list of recordings belong to the app and live apart; the bot
  does not see them. An update of the bot does not touch them. None of it is sent anywhere.
- `secret` values are stored encrypted, and the journal shows `•••` instead of them.
