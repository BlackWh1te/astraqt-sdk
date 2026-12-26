# The bot workspace, version 1

An addition to [ABP v1](PROTOCOL.md): heroes, the match queue, goals, history, images, actions and recordings
inside Astra Qt. It works with **Astra Qt 1.5.0** and **SDK 1.3.0**. The bot describes the workspace with data in
`astra-bot.json` and the host draws it by itself: a bot has no HTTP server, no HTML and no JavaScript of its own,
and it never can have them.

Old bots notice nothing: without the `workspace` field everything works as it did in SDK 1.2.0. An old host
(Astra Qt before 1.5.0) skips the `workspace` field and answers the new calls with `unknown_method`.

## 1. How the versions agree

| Where | Field | Value |
|---|---|---|
| `hello` | `features` | the list of host features: `touch/1`, `workspace/1`, `regions/1`, `input-stop/1` |
| `hello` | `workspace` | the state of the workspace (section 4), only when the bot has declared `workspace` |
| `ready` | `features` | the list of SDK features: `workspace/1` |
| the manifest | `min_host` | `"1.5.0"`, for example: a host older than this version does not start the bot (hosts from 1.5.0 on check it) |

The number in `workspace.version` of the manifest is the version of the schema. The host accepts versions from 1 up to its own
and treats a bigger one as an error in the manifest. New optional fields are added without changing the number, and unknown
fields are skipped.

## 2. The manifest

```json
{
  "icon": "assets/icon.png",
  "cover": "assets/cover.png",
  "min_host": "1.5.0",
  "screen": { "base_width": 1600, "base_height": 900, "orientation": "landscape", "max_fps": 10 },
  "workspace": {
    "version": 1,
    "collections": [
      { "id": "heroes", "title": "Heroes", "singular": "hero", "source": "data/heroes.json",
        "fields": [
          { "key": "level", "label": "Level", "type": "int", "role": "level" },
          { "key": "trophies", "label": "Trophies", "type": "int", "role": "trophies" },
          { "key": "winrate", "label": "Win rate", "type": "percent" },
          { "key": "class", "label": "Class", "type": "choice", "filter": true,
            "options": [ { "value": "tank", "label": "Tank" }, { "value": "mage", "label": "Mage" } ] }
        ] }
    ],
    "images": [ { "id": "mode.duel", "title": "Duel", "kind": "badge", "file": "assets/modes/duel.png" } ],
    "profiles": [ { "id": "calm", "title": "Calm", "sub": "Keeps its distance" } ],
    "series": { "collection": "heroes", "goals": ["matches", "wins", "trophies", "time"] },
    "actions": [ { "id": "scan_heroes", "title": "Read the heroes off the screen", "tab": "heroes" } ],
    "demo": "demo/scene.json"
  }
}
```

| Field | Rules |
|---|---|
| `icon`, `cover` | a PNG, JPEG or WebP file inside the bot folder, up to 10 MB, a side of 16…8192 pixels. No file, or a broken one: a warning and a placeholder, the bot still starts |
| `screen.max_fps` | 1…30, 4 by default: how many frames per second the bot asks for from the phone stream |
| `collections` | up to 4. `id` by the rules of a key, `title` up to 40 characters, `source` — a JSON file inside the bot folder |
| `collections[].fields` | up to 24. `type`: `int`, `float`, `percent`, `text`, `choice`, `bool`. `role`: `level`, `trophies` or nothing. `unit` up to 10 characters. `filter: true` on `choice`/`bool` adds a filter |
| `images` | up to 200 extra pictures. `kind`: `icon`, `cover`, `portrait`, `badge`. `id`: `[a-z0-9][a-z0-9._-]{0,63}` |
| `profiles` | up to 32 behaviour profiles. The app passes only the `id` to the bot; the code of the profile lives in the bot |
| `series` | turns the "Queue" tab on. `collection` — who goes into the queue (it may be left out), `goals` — the goals that are allowed |
| `actions` | up to 16 buttons. `tab`: `overview`, `heroes`, `queue`, `history`. `items: true` — the action gets the selected heroes, `confirm` — a question before it runs |
| `demo` | the scenario of the demo screen (section 9) |

The pictures every bot has: `icon`, `cover`; a collection item has `heroes.<id>`, a mode has `mode.<id>` (the file is the
`image` field of the mode), a profile has `profile.<id>` (the `image` field). An `images[]` entry given explicitly with the
same `id` wins.

### The collection file

```json
{ "version": 1,
  "items": [
    { "id": "ember", "name": "Ember", "image": "assets/heroes/ember.png", "values": { "class": "mage" } }
  ] }
```

The `id` of an item: `[a-z0-9][a-z0-9_-]{0,47}`, up to 2000 items, the file up to 4 MB. The `id` is permanent: the statistics,
the queue and the replaced pictures all hang on it. Do not write what the bot does not know: the app shows a dash, not a zero.

### Settings: the new fields

| Field | Value |
|---|---|
| `group` | the title of a group in the form, up to 40 characters |
| `unit` | the unit after the number (`s`, `%`), up to 10 characters |
| `step` | the step of a number |
| `depends_on` | `{ "key": value }` or `{ "key": [values] }`: the setting is available while the condition holds |
| `scopes` | `["hero", "device"]`: the setting may be given separately for a hero and/or for a device |
| `restart` | `true`: the new value takes effect after the bot restarts, and the form shows a mark |
| `secret` | `true` on `text`: the value is hidden, stored encrypted, and never gets into the journal or an export |
| `options[].image` | a picture for an option of `choice`: the choice turns into tiles |

There may be up to 120 settings (hosts before 1.5.0 take 40). The value in force: the common one ← the device's ← the hero's,
the one further right wins.

### Translations

`"i18n": { "en": { "Герои": "Heroes" } }` is a dictionary "a string of the manifest → its translation". It covers every label
of the manifest and the names of collection items. The languages: `en`, `de`, `es`, `pt_BR`. No translation: the English one
is shown, and without it the original string. An English translation alone is enough for everyone who does not read Russian.

## 3. The order of events in a match

```
bot                                   host
 │── match.next ────────────────────▶ │  goal not reached? anyone in the queue? no pause?
 │ ◀──────────── go + the job (job) ──│
 │   (menu, match search)             │
 │── match.begin {id} ──────────────▶ │  the goal is checked once more; the "running" record is saved to disk
 │ ◀────────────────────── {number} ──│  the video recording starts, if "by matches" was chosen
 │   (the game)                       │
 │── match.result {id, result} ─────▶ │  the result is saved to disk, and only then the answer comes
 │ ◀────── counted, progress ─────────│
 │── match.result {id, result} ─────▶ │  the same screen was recognised once more
 │ ◀────── duplicate: true ───────────│  the score does not change
```

The rules you can rely on:

1. **The score belongs to the host.** The progress is worked out every time from the records of the history by the `id` of the
   match; there is no counter of its own.
2. **One `id` is one match forever**, including after a restart of the bot, a restart of the app and an import of the history.
3. Only `win`, `loss` and `draw` count. `unknown` is written with a "needs review" mark and **puts the series on hold** until
   the user sets the outcome in "History" or the bot sends a known result for the same `id`.
4. A late result for an interrupted (`aborted`) or unknown match is accepted once and counts.
5. A different result for a match that has already counted is not accepted: `duplicate: true, conflict: true`, and the record
   gets a mark.
6. Cancelling the search and losing the connection are `match.cancel`: the match gets the `aborted` outcome and does not count.
7. `match.begin` with a new `id` while the previous match is still open: the previous one becomes `unknown` and the call gets a
   `review` error.
8. The goal is checked both in `match.next` and in `match.begin`. Once it is reached, no new match begins. What `match.next` has
   allowed stays allowed until that match begins: a pause pressed or a time goal reached during the search does not take it back.
9. The answer to `match.*` comes after the write to disk. No answer came (the bot or the app crashed) — repeat it with the
   same `id`.

## 4. The state of the series

`hello.workspace` and the `series` notification (it comes on every change of the queue, the goal or the pause):

```json
{ "type": "series", "version": 1, "rev": 7, "profile": "calm",
  "series": {
    "id": "s-3f9a1c", "state": "active", "hold": "",
    "goal": { "type": "matches", "count": 10 },
    "progress": { "matches": 4, "wins": 3, "losses": 1, "draws": 0, "unknown": 0, "trophies": 20, "seconds": 812 },
    "queue": [ { "entry": "q-1", "hero": "ember", "mode": "duel", "profile": "calm",
                 "goal": { "type": "wins", "count": 3 }, "progress": { "matches": 4, "wins": 3 }, "done": true } ],
    "open_match": null } }
```

`state`: `active` or `done` (the goal is reached). `hold`: `""`, `after_match` (the user pressed "Pause after the match") or
`review`. `open_match` is `{id, hero, mode, started_at}`: the match that was left without a result in the previous run. If the
bot sees its screen, it sends `match.result` with the same `id`; the very first `match.next` turns it into `aborted`.

`goal.type`: `matches` (the finished ones), `wins`, `trophies` (the sum of the changes), `time` (minutes of work without the
pauses). A goal can be common (`series.goal`) or belong to a row of the queue. A row without a goal of its own runs until the
common one. The queue is empty — the bot plays with whoever is selected in the game.

## 5. Bot calls

| Method | Parameters | Answer |
|---|---|---|
| `match.next` | — | `{"go": true, "job": {...}, "progress": {...}}` or `{"go": false, "reason": "...", "wait": bool, "message": "..."}` |
| `match.begin` | `id`, `entry`, `hero`, `mode`, `profile` | `{"number": 5}`; the errors `limit_reached`, `hold`, `review`, `duplicate` |
| `match.result` | `id`, `result`, `trophies`, `place`, `duration_sec`, `text`, `data` | `{"counted", "duplicate", "conflict", "goal_reached", "hold", "progress"}`; the error `unknown_match` |
| `match.cancel` | `id`, `reason` (`search_cancelled`, `device_lost`, `left`, `stopped`, `error`), `text` | `{"progress": {...}}` |
| `collection.update` | `collection`, `items`: `[{"id", "name"?, "values"}]`, `source` | `{"updated": 3}` |
| `device.release` | — | `{}`; release every finger of the bot |

- `job`: `entry`, `hero`, `mode`, `profile`, `settings` (the settings in force, with the hero and the device taken into account), `number` (the number of the match in the series).
- `reason`: `goal` (the goal is reached), `empty` (the queue has run out), `after_match` (a pause after the match), `review` (a review is needed).
  With `wait: true` ask again later: the SDK does that by itself.
- The `id` of a match: `[0-9A-Za-z_.:-]{1,80}`. Take what the game shows itself, or put it together from the run and the number.
- `trophies` is the change over this match, a whole number −100000…100000; if you do not know it, do not send it, and the history will show a dash.
- `collection.update`: up to 500 items per call. `source`: `screen`, `file` or `manual`, shown as the source of the data.
  A `null` value erases what was known: a dash again. A new `id` is added to the collection.
- These calls need no permissions, and they answer `unsupported` when the bot has not declared `workspace.series` or the collection.

## 6. Bot notifications

| Message | Fields |
|---|---|
| `regions` | `items`: up to 64 areas `{"label", "x", "y", "w", "h", "score"?, "color"?}`, fractions of the frame; `ttl_ms` 100…10000 (1500 by default). No more often than 15 times per second, the host drops the extras |
| `action_result` | `token`, `ok`, `text` — the answer to an `action` |

The areas are visible on the "Overview" tab once the user has turned the preview on. The host takes the picture for the preview
from the frames the bot has asked for anyway: there is no second connection to the device.

## 7. Host messages

| Message | Fields | SDK |
|---|---|---|
| `series` | section 4 | `self.series`, `on_series(state)` |
| `action` | `token`, `id`, `items` (the ids of the selected heroes) | `on_action(action)`; the SDK sends the `action_result` answer itself |
| `clip` | `id`, `event` (`started`, `saved`, `failed`), `match`, `duration_ms`, `reason`; `file` — only with the `app.record` permission | `on_clip(clip)` |
| `pause` | `reason` | as before: an immediate pause, the fingers are already released |
| `stop` | `reason`, `input`: `"closed"` | for bots with `workspace`: the input is closed from this second on |

**Stop and pause.** "Stop" closes the input at once: the host releases the fingers, answers new touches with a `stopping` error,
finishes writing the video and gives the bot up to 15 seconds for `on_stop`. In bots without `workspace` you can still tap in
`on_stop`, exactly as in SDK 1.2.0.
"Pause" takes the phone away immediately. "Pause after the match" interrupts nothing: the current match is played to the end, and the next `match.next` waits.

## 8. Touches and frames

`device.touch` — `action` (`down`, `move`, `up`), `pointer` 0…9, `x`, `y`. Every finger is independent.

| Device | Fingers |
|---|---|
| the phone in Astra Qt (`session`) | 10 at once |
| ADB without Astra Qt (`adb`) | one, `pointer: 0`; the rest are `unsupported` |
| the demo screen (`demo`) | 10 at once |

- The order is `down → move → up`. A `move` or an `up` without a `down` is a `bad_params` error; a second `down` counts as a `move`.
- The host **releases every finger by itself** on a pause, on "Stop", on an error and when the bot exits, when the device is
  disconnected, and when the bot holds a finger but shows no sign of life for 5 seconds. After that a `move` gets `bad_params`
  with the text "the finger was released". While a finger is down, `self.sleep()` and every other SDK wait send the host an
  `alive` message at least every 2 seconds, so waiting with a finger on the screen may take as long as it needs
  (docs/PROTOCOL.md, "Notifications").
- The limit for the bot, all fingers together: 120 `move` calls and 30 other actions per second, above that `rate_limited`.
- `match.*` and `collection.update`: up to 60 calls per second, above that `rate_limited`. Every record is on the disk before
  the answer, and there are at most 10 such records per second: the host answers the extra ones up to a second later.
  Repeating the same result writes nothing and does not wait.
- At most 256 calls may be waiting for an answer, the others get `rate_limited` at once.
- Another app is on the screen: the host lifts the fingers and answers `not_foreground`. For a bot with a `workspace` the SDK
  waits until the game is back and repeats the action; without `workspace` the bot gets `CallError("not_foreground")` as before.
- `device.frame` does not hold the touches up: while a frame is waiting, calls from another thread go through.

### The frame

BGR, 3 bytes per pixel, rows from top to bottom with no padding, the point (0, 0) at the top left. The frame is already turned
the way the player sees the picture: in a landscape game `width > height`, and the rotation of the phone does not have to be
worked out again (`device.rotation` is there for reference). The long side of a phone frame is no more than 1920 pixels.

Input coordinates are **fractions of the frame**. The encoder of the phone rounds a side of the video to a multiple of 8, so the
same screen may arrive as 1600×900 or as 1600×896: the picture is squeezed a little, the fractions do not change.

| A point on the screen | 1600×900 | 1600×896 | 1920×1080 | the fraction |
|---|---|---|---|---|
| the centre | 800, 450 | 800, 448 | 960, 540 | 0.5, 0.5 |
| the button at the bottom right | 1360, 765 | 1360, 761.6 | 1632, 918 | 0.85, 0.85 |

Letterbox bars. If the game draws 16:9 on a longer screen, bars are left at the sides. `frame.viewport(16 / 9)` finds the
rectangle of the game and converts the coordinates both ways: `vp.to_frame(x, y)` and `vp.to_content(x, y)`.

## 9. The demo screen

The "Demo screen" device is in the list for every test bot: no phone, no account and no real match are needed. With no scenario
it shows a grid and the touches. With a `workspace.demo` scenario it behaves like a simple game.

```json
{ "version": 1, "title": "Spark Arena", "package": "com.astra.demo.sparks", "size": [1600, 900], "start": "menu",
  "vars": { "hero": 12, "mode": 3 },
  "results": ["win", "win", "loss", "draw", "unknown", "lost", "cancel"],
  "screens": {
    "menu": {
      "color": "#141a2e",
      "draw": [ { "kind": "rect", "rect": [600, 640, 400, 140], "color": "#3f6bf2" },
                { "kind": "text", "rect": [600, 640, 400, 140], "text": "PLAY", "size": 56, "color": "#ffffff" },
                { "kind": "code", "rect": [40, 40, 240, 40], "value": "hero", "bits": 6 } ],
      "zones": [ { "rect": [600, 640, 400, 140], "goto": "search" },
                 { "rect": [80, 200, 360, 460], "next": "hero" } ] },
    "search": { "color": "#141a2e", "after": { "ms": 600, "goto": "battle" }, "match": "find" },
    "battle": { "color": "#1c2b22", "sticks": [ { "id": "move", "at": [300, 640], "r": 150 }, { "id": "aim", "at": [1300, 640], "r": 150 } ],
                "after": { "ms": 1200, "goto": "result", "held": ["move", "aim"] } },
    "result": { "color": "#141a2e", "draw": [ { "kind": "result", "rect": [500, 240, 600, 200] }, { "kind": "code", "rect": [40, 40, 960, 40], "value": "match", "bits": 32 } ],
                "zones": [ { "rect": [600, 640, 400, 140], "goto": "menu" } ] } } }
```

| Element | Behaviour |
|---|---|
| `size` | the size the coordinates are written in; the frame is stretched to the size chosen for the device: 1600×900, 1600×896 or 1920×1080 |
| `vars` | variables 0…N−1, starting at 0; `next` in a zone adds 1 and wraps around |
| `draw` | `rect` (`rect`, `color`, `radius`), `text` (`rect`, `text`, `size`, `color`; centred), `image` (`rect`, `file`, or `files` with a list plus `value` — the number of the picture is taken from a variable), `code`, `result` |
| `code` | `bits` cells from left to right, the high bit first, a white one `#ffffff` is 1, a black one `#000000` is 0. `value`: the name of a variable or `match` |
| `result` | the fill: `win` `#2ecc71`, `loss` `#e74c3c`, `draw` `#f1c40f`, `unknown` `#7f8c8d` |
| `zones` | a touch (the finger is lifted inside the zone): `goto` and/or `next` |
| `after` | go to `goto` after `ms`; with `held` the time only runs while **all** the sticks listed are held by different fingers |
| `sticks` | the circle `at`, `r`; a finger pressed inside the circle holds the stick until it is lifted |
| `match: "find"` | a match is searched for on this screen: when `after` is over, the next outcome from `results` is taken (wrapping around). `cancel` returns to `start` with no match, otherwise the number of the match goes up by 1 |
| `results` | `lost`: instead of the `result` screen the game returns to `start` (the connection was lost); the rest are seen on `result` |

The code of a match is 32 bits: the high 20 are a random number of this demo-screen session, the low 12 are the number of the
match. Repeated frames show the same code. The demo screen has the buttons "Minimise the game" (another app is on the screen)
and "Disconnect" (the device is lost).

## 10. Recordings

The user turns a recording on and sets it up on the "Recordings" tab; the bot needs no permission for that. Only the game from
`game.packages` is recorded: frames reach the file only after the host has made sure the game was on the screen. It left the
screen — that part is closed and saved; it came back — the next one begins. The `app.record` permission is only needed by a bot
that calls `app.record` itself.

## 11. Errors

The [common list](PROTOCOL.md#errors) has gained `stopping` (the input is closed), `limit_reached`, `hold`, `review`,
`duplicate` and `unknown_match`.
