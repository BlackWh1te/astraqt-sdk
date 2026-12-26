# ABP v1 — the Astra Bot protocol

Heroes, the queue, the history, the recordings and the whole rest of the workspace are described separately: [WORKSPACE.md](WORKSPACE.md).

The protocol between the **host** (Astra Qt or the dev host `astra-bot run`) and the **bot process**.
The Python SDK `astra_bot` implements all of it. A bot in another language must speak the same way.

## Transport

- The host starts the bot process. The working directory is the bot folder.
- `stdin` (host → bot) and `stdout` (bot → host): UTF-8, **one JSON object per line**, separated by `\n`.
- `stderr` is free text. The host writes it into the log as `debug`; the protocol does not read it.
- A line is no longer than 1 MiB. Big data (frames) goes through shared memory.
- The end of `stdin` means the host has closed: the bot must stop just as it would on `stop`.
- Environment variables: `ASTRA_BOT_PROTOCOL=1`, `ASTRA_BOT_RUN_ID`, `ASTRA_BOT_DATA_DIR` (the folder for the
  bot's data, writing is allowed). The bot gets no other `ASTRA_*`.

## Lifecycle

```
host                                   bot
 │── hello ──────────────────────────▶ │
 │ ◀──────────────────────────── ready │
 │── licence ────────────────────────▶ │   the first one ≤ 30 s after hello, then every ~5 min
 │ ◀─────── call / log / status / event│
 │── result ─────────────────────────▶ │
 │── settings / pause / resume ──────▶ │   at any moment
 │── stop ───────────────────────────▶ │
 │ ◀────────────────────────── stopped │   the last line, then it exits
```

The host waits 20 seconds for `ready` and 15 seconds for `stopped` after `stop`, then kills the process.

## Host messages

### `hello`

```json
{"type": "hello", "protocol": 1,
 "host": {"name": "astra-qt", "version": "1.3.0"},
 "run": {"id": "r-5f2c9a", "kind": "test", "started_at": 1766150000.0},
 "bot": {"id": "nick.coins", "version": "1.0.0"},
 "device": {"id": "phone:R5CX", "kind": "phone", "model": "SM-S928N",
            "width": 2340, "height": 1080, "rotation": 1, "backend": "session", "fingers": 10},
 "mode": "farm",
 "settings": {"rounds": 10, "fast": true},
 "permissions": ["adb", "app.macros"],
 "adb": {"path": "C:/.../adb.exe", "serial": "R5CX"},
 "licence": {"kind": "test", "key": "<ed25519 public hex>"},
 "data_dir": "C:/Users/.../bots/data/nick.coins"}
```

- `run.kind`: `test` or `verified`.
- `device.backend`: `session` (the Astra Qt stream), `adb` (the fallback path) or `replay` (a recording of
  frames, with no device).
- `adb` is only there when the manifest asks for the `adb` permission and the user has confirmed it.
- `licence.key` is only there for test runs. A verified build **ignores** this key and checks the tickets with
  the server key baked in at build time.

### `licence`

```json
{"type": "licence", "payload": "<base64url JSON>", "signature": "<base64url Ed25519>"}
```

The fields of `payload`:

| Field | Value |
|---|---|
| `v` | `1` |
| `kind` | `test` or `verified` |
| `product` | `devbot:<id>` (test) or `bot:<id>` |
| `bot` | the bot id |
| `run_id` | matches `hello.run.id` |
| `account`, `hwid` | hashes of the account and of the PC (the same in every ticket of the run) |
| `devices` | how many devices are allowed (always 1 for a test) |
| `issued_at`, `valid_until` | Unix seconds; `valid_until − issued_at` ≤ 900 |
| `nonce` | the string from `ready`: the ticket is good for this start only. Required for verified bots |
| `plan` | the player's subscription: `id`, `until`, `unit`, `level`, `left`, `extra_level`, `extra_left`, `week_ends` ([fields](dev/10-plan-and-hours.md)) |
| `pass` | the pass for a match `{match, level, extra, until}` or `null` |
| `denied` | a refused match `{match, code, message}` or `null` |

The bot takes the time from the tickets, not from the clock of the PC: the first ticket says what time it is, then a
clock that cannot be set runs on. A ticket older than the last one is refused. The bot runs while
`now < valid_until + 120`. With no ticket 30 seconds after `hello`, or after the last
one has expired, the bot exits with code 2.

When the server refuses (the subscription is over, the access is closed, the bot runs on another PC), a refusal without a
signature comes instead of a ticket:

```json
{"type": "licence", "error": {"code": "BOT_UNPAID", "message": "<a text for the player>"}}
```

The last ticket is good until its time is over: the bot finishes the match that has begun and starts no new one.

### `result`

```json
{"type": "result", "id": 7, "ok": true, "result": {}}
{"type": "result", "id": 7, "ok": false, "error": {"code": "not_permitted", "message": "..."}}
```

### The rest

| Message | Fields | What the bot does |
|---|---|---|
| `settings` | `values` (the full set) | apply them on the fly, call `on_settings` |
| `ui` | `panel`, `id` (the widget), `event` (`change`/`click`), `value` (not for `click`) | apply it to your panel, call `on_ui` |
| `pause` | `reason` (`user` — the user picked the phone up) | do not tap; the host would reject the input with `paused` anyway |
| `resume` | — | carry on |
| `preview` | `on`, `fps` | send previews or stop sending them |
| `stop` | `reason`: `user`, `licence`, `app_exit`, `device_lost`, `limit` | finish the step, save the state, send `stopped` |

## Bot messages

### `ready`

```json
{"type": "ready", "sdk": {"name": "astra-bot-python", "version": "1.2.0"},
 "bot": {"id": "nick.coins", "version": "1.0.0"}, "nonce": "<a random string of this start>"}
```

The host compares `bot.id` with the manifest and stops the process when they do not match.

### `call`

```json
{"type": "call", "id": 7, "method": "device.tap", "params": {"x": 0.5, "y": 0.82}}
```

`id` is a whole number, unique within the run. The answer is a `result` with the same `id`. The bot may keep up
to 16 calls unanswered; the host answers in any order.

### `match`

```json
{"type": "match", "state": "begin", "id": "m1-a0b1c2d3", "level": "max"}
{"type": "match", "state": "end", "id": "m1-a0b1c2d3"}
```

The bot wants to begin a match, or it is over. On each of these messages the host asks the server for a new ticket at
once: it holds `pass` or `denied` with the same `match`. While the match runs the host names it at every renewal. A
host that does not know this message sends tickets without `plan`: a test bot then plays without limits.

### Notifications

| Message | Fields |
|---|---|
| `log` | `level` (`debug`/`info`/`warn`/`error`), `text` |
| `status` | `state` (the line for the card), `fields` (an object "key → number or string") |
| `event` | `kind` (`lap`, `drop`, `error`, ... any string), `text`, `data` (an object) |
| `preview` | `width`, `height`, `jpeg` (base64), no more often than the `fps` of the `preview` command |
| `alive` | no fields: "I am alive". The SDK sends it at most once every 2 s while it holds a finger and does nothing |
| `stopped` | `code`, `reason` — the last line |

The host releases the bot's fingers when it holds one and says nothing for 5 seconds (WORKSPACE.md, section 8).
Any line from the bot is a sign of life, so `alive` does nothing else: a host that does not know it simply skips
it, like any other unknown message.

Exit codes (`stopped.code` and the process code): `0` — normal, `1` — an error in the bot, `2` — no licence,
`3` — a protocol error or the host is gone, `4` — the device was lost.

## Methods

Coordinates everywhere are **fractions** of the frame from the top-left corner: `x`, `y` from 0 to 1. The SDK
converts frame pixels into fractions by itself. Time is in milliseconds (`ms`).

### The device

| Method | Parameters | Result |
|---|---|---|
| `device.info` | — | like `hello.device` + `foreground` (the package on the screen, if it is known) |
| `device.frame` | `format`: `bgr` (default) / `png` / `jpeg`; `max_side` (0 = the native size) | see "Frames" |
| `device.tap` | `x`, `y` | `{}` |
| `device.hold` | `x`, `y`, `ms` (50–10000) | `{}` |
| `device.swipe` | `x1`, `y1`, `x2`, `y2`, `ms` (50–5000) | `{}` |
| `device.touch` | `action` (`down`/`move`/`up`), `pointer` (0–9), `x`, `y` | `{}`; the rules and the limits are in [WORKSPACE.md, section 8](WORKSPACE.md#8-touches-and-frames) |
| `device.release` | — | `{}`; release every finger of the bot |
| `device.key` | `key` (`back`, `home`, `recents`, `enter`, `del`, `volume_up`, `volume_down`, `power`) or `code` (an Android keycode); `action` (`press`/`down`/`up`) | `{}` |
| `device.text` | `text` (up to 1000 characters) | `{}` |
| `device.app` | `action` (`foreground` / `start` / `stop`), `package` | `{"package": ...}` for `foreground` |
| `device.clipboard` | `text` (when given — write it) | `{"text": ...}` |
| `device.push_file` | `path` (a file in the bot folder), `name` | `{"remote": "/sdcard/Download/..."}`; the `files` permission |

`device.app start/stop` are only allowed for the packages from `game.packages` of the manifest.

### Frames

The answer of `device.frame`:

```json
{"seq": 1532, "ts": 1766150123.481, "width": 2340, "height": 1080, "format": "bgr",
 "shm": {"name": "Local\\astra-bot-r-5f2c9a-1-0", "size": 7581600, "capacity": 7581600}}
```

`capacity` is the size of the shared memory (the bot maps that much), `size` is how many bytes this frame takes.
When a frame gets bigger, the host creates new slots with a different name.

Or, when there is no shared memory (another OS, an error), `"inline": "<base64>"` instead of `shm`.

- `bgr`: the bytes in a row, line after line, 3 bytes per pixel, with no padding.
- `png`/`jpeg`: an encoded picture, `size` is its length.
- The host alternates between two slots: the slot of frame N is not overwritten until call N+2 is answered.
  The SDK copies the data right away.

### App tools (`app.*`, Astra Qt only)

| Method | Parameters | Result | Permission |
|---|---|---|---|
| `app.profile_keys` | — | `{"keys": [{"key": "Q", "name": "Attack", "x": 0.8, "y": 0.7}]}` | `app.profile` |
| `app.press_key` | `key`, `action` (`press`/`down`/`up`) | `{}` | `app.profile` |
| `app.layout` | — | `{"source": "bot"/"user", "layout": {…}}` — the button layout in the format of the profiles of Astra Qt: the `layout` file of the manifest, without it the profile of the user; with neither — `unsupported` | `app.profile` |
| `app.macros` | — | `{"macros": [{"id": "...", "name": "..."}]}` | `app.macros` |
| `app.run_macro` | `id` | `{}`; Astra Qt 1.3.1 still answers `unsupported` | `app.macros` |
| `app.record` | `action` (`start`/`stop`/`save_replay`), `seconds` | `{"file": "..."}` | `app.record` |
| `app.ai_ask` | `prompt`, `model` (optional) | `{"text": "..."}`; Astra Qt 1.3.1 still answers `unsupported` | `app.ai` |
| `app.ui` | `op` (`show` / `set` / `close`), `panel`, `values` | `{"values": {...}}` for `show`, `{}` otherwise | `app.ui` |
| `app.hud` | `items`: `[{"kind": "box"/"text"/"line"/"circle"/"point", "x", "y", "w", "h", "x2", "y2", "r", "text", "color"}]`, `ttl_ms` | `{}` | `app.ui` (without it the host still answers `{}` and draws nothing) |
| `app.notify` | `title`, `text` | `{}` | — |

The dev host answers `app.*` with an `unsupported` error, except `app.notify`, `app.hud` and `app.ui`: those
it writes into the log (and `app.ui` also keeps the panels, so it can send events back to the bot).

### Developer panels (`app.ui`)

The bot describes a panel, the host draws it next to the phone picture and sends `ui` messages back. No bot
code runs inside the host: a panel is a list of ready-made widgets (docs/en/dev/09-ui.md).

| `op` | Parameters | Result |
|---|---|---|
| `show` | `panel` — the panel object | `{"values": {"<widget id>": <value>}}` — the current values (the host may return a value the user changed earlier in this run) |
| `set` | `panel` — the panel id, `values` — `{"<widget id>": <new>}` | `{}` |
| `close` | `panel` — the panel id; without it every panel of the bot is closed | `{}` |

```json
{"id": "main", "title": "Clicker", "x": 0.02, "y": 0.05, "width": 280,
 "widgets": [
  {"type": "text", "id": "state", "text": "Waiting"},
  {"type": "toggle", "id": "farm", "label": "Farm", "value": true},
  {"type": "slider", "id": "speed", "label": "Speed", "value": 0.5, "min": 0, "max": 1, "step": 0.05},
  {"type": "number", "id": "count", "label": "Laps", "value": 5, "min": 0, "max": 100, "step": 1},
  {"type": "input", "id": "name", "label": "Name", "value": "", "max_length": 64},
  {"type": "choice", "id": "mode", "label": "Mode", "value": "a", "options": [{"value": "a", "label": "A"}, {"value": "b", "label": "B"}]},
  {"type": "button", "id": "reset", "label": "Reset"},
  {"type": "progress", "id": "done", "label": "Done", "value": 0.3},
  {"type": "separator"},
  {"type": "log", "id": "log", "lines": 6},
  {"type": "table", "id": "stats", "rows": [["Coins", "12"], ["Laps", "3"]]}
 ]}
```

`x`, `y` are fractions of the phone picture for the top-left corner the first time the panel is shown (after
that the user drags it). `width` is 120…600 logical pixels, optional (280 by default).
On screen a panel takes at most 45 % of the picture width and 60 % of its height; the rest scrolls.

The meaning of a value in `set` by widget type: `text` — a string; `toggle` — `true`/`false`; `slider`,
`number` — a number; `input` — a string; `choice` — the value of an option; `progress` — a number 0…1;
`log` — a string (one line appended) or a list of strings; `table` — a list of `[key, value]` pairs (it
replaces every row); `button` — ignored.

Limits (the host enforces them, and the SDK checks them before sending): no more than 4 panels per bot and
64 widgets per panel; panel and widget ids match `^[A-Za-z0-9_.-]{1,32}$` and are unique inside a panel
(`separator` has no id); `title`, `label`, `text` up to 200 characters; `log.lines` 1…20, an appended line is
cut to 300 characters, at most 200 lines per call (`bad_params` otherwise); `choice` up to 32 options; `table` up to 32 rows; `input.max_length` 1…200; `slider`
and `number` need `min` < `max` and the value is clamped into that range.

For `app.hud`: the coordinates are fractions of the picture, `color` is `#RRGGBB` or `#RRGGBBAA`, `ttl_ms` is
100…5000 (1500 by default), up to 64 items, and every call replaces the bot's previous shapes. The shapes are
visible only while the bot controls the phone (the user picks the phone up — they are gone).

The host answers `rate_limited` above 30 `app.ui` calls per second and above 10 `app.hud` calls per second.

### The bridge into your own game (Game Bridge)

| Method | Parameters | Result |
|---|---|---|
| `bridge.forward` | `remote` (`tcp:7400` or `localabstract:<name>`) | `{"port": 53120}` — the port on 127.0.0.1 of the PC |

The `bridge` permission. After that the bot talks to the game over that port by itself
(see `docs/en/GAME_BRIDGE.md`).

## Errors

| `code` | When |
|---|---|
| `bad_params` | the parameters are wrong |
| `unknown_method` | there is no such method |
| `unsupported` | the method exists, but this host cannot do it |
| `not_permitted` | the permission is missing from the manifest, or the user did not give it |
| `paused` | the user picked the phone up |
| `not_foreground` | the bot's game is not on the screen (`game.require_foreground`) |
| `rate_limited` | more than 30 input actions per second, `device.touch` with `move` — more than 120 (`app.ui` calls — 30, `app.hud` — 10) |
| `stopping` | a bot with a `workspace` has been stopped: the input is closed |
| `limit_reached`, `hold`, `review`, `duplicate`, `unknown_match` | the answers of a series of matches, [WORKSPACE.md](WORKSPACE.md#3-the-order-of-events-in-a-match) |
| `device_lost` | the device was disconnected |
| `timeout` | the device did not answer |
| `internal` | an error in the host |

## Versions

`protocol` in `hello` is the protocol version. The host supports every version from 1 up to the current one.
New fields and methods are added without changing the version. A bot must ignore unknown fields and messages.
