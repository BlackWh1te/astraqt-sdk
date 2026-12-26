# Bot API

```python
from astra_bot import Bot, run, vision, Frame, Match, Point, CallError, Stopped
```

## Lifecycle

```python
class MyBot(Bot):
    def on_start(self): ...            # once, before the first loop()
    def loop(self): ...                # again and again; return False to end the run
    def on_stop(self, reason): ...     # once at the end; taps work here while the bot has no workspace
    def on_series(self, state): ...    # the queue, the goal or the pause changed (the workspace)
    def on_action(self, action): ...   # the user pressed a button from workspace.actions
    def on_clip(self, clip): ...       # a recording has begun or has been saved
    def on_settings(self, changed): ...# the user changed the settings while the bot runs
    def on_ui(self, event): ...        # the user touched something in your panel (self.ui)
    def on_pause(self): ...            # the user picked the phone up
    def on_resume(self): ...           # and gave it back

if __name__ == "__main__":
    run(MyBot)
```

`reason` in `on_stop`:

| `reason` | When |
|---|---|
| `finished` | `loop()` returned False, or `self.stop()` with no reason of its own |
| `user` | the user pressed "Stop" |
| `licence` | the licence ran out or the app took it away |
| `no_hours` / `refused` / `offline` | the plan's hours are used up / the server refused / the server did not answer (`NoHours`) |
| `device_lost` | the phone or the emulator was disconnected |
| `app_exit` | Astra Qt is closing |
| `host_gone` | the app is gone: the bot's `stdin` was closed |
| `stop` | the host closed the input (`stopping`): a bot with a `workspace` is already stopping |
| `replay_end` | the recording ended (`astra-bot replay`) |
| `call_failed:<code>` | a host call failed (`CallError`), for example `call_failed:timeout` |
| `error:<Exception>` | the bot crashed |

`on_stop` is not reached at all when the run never started: `bad_manifest`, `no_hello`, `bad_protocol`,
`wrong_bot`, `bad_run_kind`, `no_licence`. They show up in the log and in the exit code (`stopped.reason`
in docs/en/PROTOCOL.md).

`on_stop` has 15 seconds, and `self.sleep()` there waits at most 2 seconds at a time. Taps work only in bots
without a `workspace`: with one, the input is closed from the first second of the stop and the SDK skips them.
An exception from `on_stop` (`self.stop()` included) no longer breaks the end of the run: the SDK writes a line
into the log and finishes properly.

While the user is holding the phone (paused), taps wait and `self.sleep()` does not end — the bot will carry
on from the same place. You do not have to do anything about it.

## What self gives you

| | |
|---|---|
| `self.device` | the screen and the input |
| `self.screen` | the coordinates and templates of your phone on any screen ([screens](13-any-screen.md)) |
| `self.app` | Astra Qt tools: profiles, macros, recording, AI, HUD |
| `self.ui` | your own panels in the Astra Qt window ([panels](09-ui.md)) |
| `self.bridge` | the bridge into your game ([GAME_BRIDGE](../GAME_BRIDGE.md)) |
| `self.settings` | the settings (read only), `self.settings["rounds"]` |
| `self.mode` | the id of the run mode |
| `self.log` | the log: `self.log.info(...)`, `.warning`, `.error`; visible in Astra Qt |
| `self.data_dir` | a folder for the bot's files (state, cache), kept between runs |
| `self.manifest` | the parsed manifest |
| `self.run_kind` | `"test"` or `"verified"` |
| `self.stopping`, `self.paused` | flags |

## Waiting and stopping

| | |
|---|---|
| `self.sleep(seconds)` | a pause. Use it instead of `time.sleep`: "Stop" breaks it immediately |
| `self.wait_until(function, timeout, interval=0.25)` | wait until the function returns something true; `True`/`False` |
| `self.wait_for(template, timeout=10, threshold=0.85, region=None)` | wait for a picture to show up; `Match` or `None` |
| `self.tap_template(template, timeout=0)` | find and tap; `True` if it tapped |
| `self.stop(reason="finished")` | end the run from the code |
| `self.thread(function, *args, name=None)` | your own work in a separate thread; returns a `Thread` |

Stopping is built on the `Stopped` exception: it flies out of `sleep` and out of taps when the user presses
"Stop". Like `KeyboardInterrupt`, it does not inherit from `Exception`, so a `try/except Exception` in your
code will not catch it. Do not write a bare `except:`, and catch device errors with `except CallError`.

### Your own threads

`self.thread(self.watch_chat)` starts a background thread: "Stop" passes through it quietly (a `Stopped` inside
simply ends the thread), and any other error is written into the log with its traceback without ending the run.
The hooks (`on_settings`, `on_ui`, `on_series`, `on_action`, ...) always run in the thread of `loop()`, so you do
not have to lock anything yourself; in a background thread `self.sleep()` and the input work as usual and are
interrupted by "Stop" the same way. `Connection.call` (any host call) may wait up to two timeouts in a row:
first the queue of calls, then the answer itself — with `timeout=15` that is up to 30 seconds.

## Status and history

```python
self.status("Running", coins=120, runs=3)    # the state line + the fields of the card
self.event("drop", "A sword dropped", rarity="epic")   # a line in the history
self.counter("coins", 5)                  # a simple counter: +5, returns the total
self.preview(image)                       # a picture on the card (a frame with your own boxes)
```

You can call `status` often: the SDK sends it no more than 5 times per second. `preview` costs nothing while
nobody is looking at the bot card.

## The device: self.device

### Frames

```python
frame = self.device.frame()          # Frame: frame.image (numpy BGR), frame.width, frame.height
frame = self.device.frame(max_side=960)   # smaller — faster to search
frame.pixel(100, 200)                # (B, G, R)
piece = frame.crop((x, y, w, h))     # a part of the frame: its coordinates start at the corner of the region
frame.save("debug.png")
```

A cropped frame keeps `piece.origin` — its top left corner in pixels of the full frame — and `piece.to_full(hit)`
turns what was found on the piece back into full-frame coordinates. `vision.find` on a piece still returns the
coordinates of that piece: `self.device.tap(piece.to_full(hit))`.

In Astra Qt a frame arrives in 1–10 ms (the screen stream). In `astra-bot run` (ADB) it takes 0.3–1.5 s
depending on the screen resolution: on big screens the SDK picks a fast JPEG screenshot by itself
(`ASTRA_ADB_CAPTURE=raw` gives exact pixels but is slower). For debugging vision, recordings are more
convenient (`astra-bot record` / `replay`).

### Coordinates

Everywhere you may pass **frame pixels** (whole numbers), **screen fractions** (fractional, from 0 to 1),
a `Point` or a `Match`:

```python
self.device.tap(540, 1650)       # pixels of the latest frame
self.device.tap(0.5, 0.85)       # fractions: the middle by width, 85% by height
self.device.tap(match)           # the centre of the template that was found
```

### Input

| | |
|---|---|
| `tap(point)` | a touch |
| `hold(point, ms=600)` | a long press |
| `swipe(from, to, ms=300)` | a swipe |
| `touch("down"/"move"/"up", point, pointer=0)` | multi-touch, fingers 0–9: a phone in Astra Qt and the demo screen; over ADB only finger 0 |
| `with finger(0, point) as f: f.move(point)` | a finger that releases itself, even on an error ([two fingers](11-workspace.md#two-fingers-at-once)) |
| `release()` | release every finger |
| `key("back")` / `back()` / `home()` | Android buttons: back, home, recents, enter, del, volume_up/down, power |
| `text("hello")` | typing text (over ADB, Latin letters only) |

### Apps and the rest

| | |
|---|---|
| `foreground()` | the package of the app on the screen |
| `game_open()` | is the game from the manifest on the screen |
| `start_app()` / `stop_app()` | start/close the game (only the packages from `game.packages`) |
| `clipboard(text=None)` | the clipboard (Astra Qt) |
| `push_file("data/save.json")` | a file from the bot folder into `/sdcard/Download` (the `files` permission) |

## Vision: vision

```python
hit = vision.find(frame, "templates/play.png", threshold=0.85, region=(0, 0.5, 1, 0.5))
hits = vision.find_all(frame, "templates/coin.png", 0.9, max_results=20)
best = vision.find_any(frame, ["templates/ok.png", "templates/ok_pressed.png"])
```

- `Match`: `x, y, w, h, score, name`, `match.center`.
- `region` is `(x, y, w, h)` in pixels or in fractions: search only there (faster and with no false hits).
  Fractions are a region where all four numbers are within 0..1 and at least one of them is fractional:
  `(0, 0.5, 1, 0.5)` is the lower half of the frame. All four as whole numbers are pixels: `(0, 0, 1, 1)` is an
  area of 1×1 px. Mixing them is refused (`(0, 0.5, 1920, 0.5)` is an error).
- A transparent PNG is matched by its opaque part: cut the background out in an image editor.
- Templates scale themselves when the manifest has `screen.base_width/base_height`. Otherwise use `scale=0.5`.
  The scale follows the **short** side (the size of the game's UI follows the screen height): a 2400×1080
  screenshot on a 1920×1080 frame is 1.0, and on 2560×1440 it is 1.333. When the frame has another aspect ratio
  and nothing was found at that scale, the SDK makes one last pass with the old long-side scale.
- `gray=True` searches in shades of grey (faster, does not care about colour).

| Colour and screen | |
|---|---|
| `find_color(frame, (B,G,R), tolerance=20, region=None)` | the centre of the pixels of that colour, or `None` |
| `count_color(...)` | how many such pixels there are |
| `color_near(frame, point, (B,G,R), tolerance)` | is the colour at that point close enough? |
| `bar_fill(frame, region, (B,G,R))` | how full an HP/MP bar is: 0..1 |
| `diff(a, b, region)` / `changed(a, b)` | has the screen changed |

Colours in OpenCV are **B, G, R**, not RGB.

For text, plug in any OCR library (`rapidocr`, for example).

## Astra Qt tools: self.app

| | Permission |
|---|---|
| `profile_keys()` | `app.profile` — the buttons of the game's control profile |
| `press_key("Q")` | `app.profile` — press it as if from the keyboard |
| `macros()`, `run_macro(id)` | `app.macros`; not available yet: Astra Qt 1.3.1 answers `unsupported` |
| `record("save_replay", seconds=30)` | `app.record` — save the last seconds of video |
| `ai_ask("What is on the screen?")` | `app.ai`; not available yet: Astra Qt 1.3.1 answers `unsupported` |
| `hud([{"kind": "box", "x":.., "y":.., "w":.., "h":.., "text": "mob"}])` | `app.ui` — shapes on top of the phone window |
| `notify("Done", "100 collected")` | — a notification in the tray |

In `astra-bot run` all of them (except `notify` and `hud`) answer `CallError("unsupported")`: check them in Astra Qt.

## Keys and the mouse: self.keys, self.mouse

A bot can play with the same buttons as a person: with keys and mouse movement instead of coordinates. Where each button is
on the screen is written in a **layout**. It is an ordinary control profile of Astra Qt: place the buttons in the editor
(Ctrl+Shift+K) and put the profile file into the bot folder.

```json
"permissions": ["app.profile"],
"layout": "layout.json"
```

```python
self.keys.press("Q")                    # press and let go
self.keys.hold("W", 1.5)                # hold for a second and a half
with self.keys.held("W", "Shift"):      # hold while the block runs
    self.mouse.move(400, 0)             # and turn the camera right at the same time
    self.mouse.click("left")            # mouse buttons: left, right, middle, back, forward
self.mouse.move(0, -150, ms=300)        # smoothly up in 0.3 s
```

- Without `layout` the profile the user has chosen on the “Controls” page is taken, but only on the device “Phone in Astra
  Qt”. With its own layout the bot does not depend on what the user has assigned to the keys and works on any device.
- `self.keys.names` — the keys of the layout and their labels, `self.keys.source` — `"bot"` or `"user"`, `self.keys.reload()`
  reads it again.
- `mouse.move(dx, dy)`: `dx` to the right, `dy` down. The unit is a pixel of mouse movement in a phone window 1920 pixels wide
  at sensitivity 1.0. The sensitivity, the DPI, the size of the window and whether it is active do not matter: one command is
  one and the same turn. Without `ms` the speed is 3750 units per second.
- Keys and the mouse are touches, so the same applies to them: pause, “Stop”, another app on the screen, the limit of 120
  movements per second. Everything held is let go at the end of the block, after an error and when the bot stops.
- Supported: a plain button, a double and a multiple press, a swipe, a joystick, mouse look and an Android key (on the phone in
  Astra Qt only Back and Home). Aim (`KMT_AIM`) and macros work only in the profile of the user.
- On an emulator through ADB there is one finger: a key and the look at the same time give `CallError("busy")`.
- A layout is no permission to play unfairly: auto-aim and anti-recoil in competitive modes are forbidden by the
  [rules](07-rules.md), and such a bot will not be accepted into the catalog.

A ready bot is `examples/keys-demo`, it needs no phone. The old `self.app.press_key()` has stayed as it was.

## Panels: self.ui

```python
self.panel = (self.ui.panel("main", "Clicker")
              .toggle("farm", "Farm", True)
              .slider("speed", "Pause, s", 1.0, min=0.2, max=5.0, step=0.1)
              .button("reset", "Reset")
              .log("log", 6))
self.panel.show()                       # False — this host draws no panels, the bot carries on
self.panel.append("log", "lap 12")      # one line into the panel log
self.sleep(self.panel["speed"])         # the value of the slider
```

Presses and changes arrive in `on_ui(event)`: `event.panel`, `event.id`, `event.event` (`change` or
`click`), `event.value`. It needs the `app.ui` permission. The details: [bot panels](09-ui.md).

## Errors

`CallError.code`: `bad_params`, `not_permitted`, `not_foreground`, `rate_limited` (more than 30 actions per
second), `paused`, `device_lost`, `timeout`, `unsupported`, `internal`. `DeviceLost` means the phone was
disconnected. An unhandled exception stops the bot with exit code 1 and a full traceback in the log.
