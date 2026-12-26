# The astra-bot.json manifest

A file in the root of the bot folder. From it Astra Qt shows the bot card, draws the settings form,
asks for permissions and starts the process. Check it with `astra-bot check`.

```json
{
  "format": "astra-bot",
  "format_version": 1,
  "id": "nick.coin-farm",
  "name": "Coin Farm",
  "version": "1.2.0",
  "author": { "name": "nick", "contact": "@nick" },
  "description": "Collects coins in run mode.",
  "game": { "title": "Example Game", "packages": ["com.example.game"], "require_foreground": true },
  "entry": { "python": "main.py" },
  "sdk": ">=1.0",
  "permissions": ["app.macros"],
  "screen": { "base_width": 2340, "base_height": 1080, "orientation": "landscape" },
  "modes": [
    { "id": "run", "title": "Run", "sub": "Runs and collects coins" },
    { "id": "daily", "title": "Dailies", "sub": "Takes the rewards and leaves" }
  ],
  "settings": [
    { "key": "rounds", "type": "int", "label": "Runs", "default": 10, "min": 1, "max": 500 },
    { "key": "delay", "type": "float", "label": "Pause, s", "default": 0.8, "min": 0.1, "max": 10 },
    { "key": "boost", "type": "bool", "label": "Take the boost", "default": false },
    { "key": "route", "type": "choice", "label": "Route", "default": "left",
      "options": [{ "value": "left", "label": "Left" }, { "value": "right", "label": "Right" }] },
    { "key": "note", "type": "text", "label": "Note", "default": "", "max_length": 40 }
  ],
  "status_fields": [ { "key": "coins", "label": "Coins" }, { "key": "runs", "label": "Runs" } ],
  "changelog": [
    { "version": "1.2.0", "date": "2026-12-26", "ru": ["Бот сам забирает награды"],
      "en": ["The bot collects rewards by itself"] }
  ]
}
```

## Fields

| Field | Required | Description |
|---|---|---|
| `format`, `format_version` | yes | `"astra-bot"` and `1` |
| `id` | yes | 3–64 characters of `a-z 0-9 . - _`, best as `author.name`. It must never change: the catalogue, the updates and the licences all go by it |
| `name` | yes | up to 60 characters |
| `version` | yes | `1.0.0`; every new build for the catalogue needs a new version |
| `author` | yes | `{"name", "contact"}` or a string |
| `description` | no | up to 500 characters |
| `game.packages` | no | the Android packages the bot works in |
| `game.require_foreground` | no | `true` by default when `packages` is set: Astra Qt will not let the bot tap while another app is on the screen |
| `entry` | yes | `{"python": "main.py"}`; for the catalogue we build the exe ourselves |
| `sdk` | no | the SDK version the bot was checked with |
| `permissions` | no | see below |
| `screen` | no | the size of the screenshot the templates were cut from, the orientation, and `max_fps` — how many frames per second the bot needs (1–30, 4 by default). Optional `scale` and `aspect`: [one bot for every screen](13-any-screen.md) |
| `icon`, `cover` | no | the pictures of the bot: a PNG, JPEG or WebP file in the bot folder |
| `min_host` | no | the oldest Astra Qt the bot works on, `"1.5.0"` for example. Astra Qt from 1.5.0 on checks it; 1.4.2 and older do not know the field and start the bot |
| `access` | no | who gets the bot in the catalogue: `"paid"` — by plan (the same without the field), `"all"` — free for everybody, without hours: [plans and hours](10-plan-and-hours.md#paid-or-free-for-everybody) |
| `layout` | no | the button layout for `self.keys` and `self.mouse`, needs the `app.profile` permission: [keys and the mouse](03-api.md) |
| `workspace` | no | heroes, the queue, profiles, actions, the demo screen: [the workspace](11-workspace.md) |
| `i18n` | no | the translations of the labels: `{"en": {"Герои": "Heroes"}}` |
| `modes` | no | run modes; the first one is the default; in the code it is `self.mode` |
| `settings` | no | up to 120 settings (Astra Qt before 1.5.0 — 40), the form in Astra Qt; in the code it is `self.settings["key"]` |
| `status_fields` | no | labels for the fields of `self.status(...)` on the card |
| `changelog` | no | what changed in every version, the newest one first: `{"version", "date", "ru": [...], "en": [...]}`. Optional: [version history](06-publishing.md#2-what-changed-version-history) |

## Settings

| `type` | Fields | In the code |
|---|---|---|
| `bool` | `default` | `True` / `False` |
| `int` | `default`, `min`, `max`, `step` | `int`, always inside `min..max` |
| `float` | `default`, `min`, `max`, `step` | `float` |
| `choice` | `options` (`[{value, label}]` or a list of values), `default` | the `value` |
| `text` | `default`, `max_length` (up to 2000) | `str` |

All of them take `key` (Latin letters, digits, `_`), `label` (up to 60 characters) and `help` (a tip, up to
300 characters). All of them also take `group` (the group in the form), `unit` (the unit), `depends_on` (when the setting
is available), `scopes` (`hero`, `device`), `restart` (a restart is needed), `secret` on `text`, and `image` on the options
of `choice`. The details: [WORKSPACE.md](../WORKSPACE.md#settings-the-new-fields).
The full schema of the file for your editor: `docs/astra-bot.schema.json` (`"$schema"` at the top of the manifest).

The values arrive already checked: the SDK casts the type and keeps numbers inside the range.
The user may change the settings while the bot runs: `self.settings` is updated and `on_settings(changed)` is called.

## Permissions

| Permission | What it gives | What the user sees |
|---|---|---|
| `app.profile` | keys and the mouse by a button layout (`self.keys`, `self.mouse`, `self.app.press_key`) | the list before the first run |
| `app.macros` | running the user's macros | — " — |
| `app.record` | video recording and replaying the last seconds | — " — |
| `app.ai` | questions to the user's own AI about the frame (not available yet) | that the question is paid from their account with the provider |
| `app.ui` | its own panels and debug shapes in the Astra Qt window ([panels](09-ui.md)) | — " — |
| `files` | sending files from the bot folder to the phone | — " — |
| `bridge` | connecting to the bridge in your game | — " — |
| `adb` | the path to adb and the device serial: the bot drives the phone itself | **a warning** |
| `network` | access to the internet (explain where and why during the review) | — " — |

Without the permission the method returns a `not_permitted` error. Take only what you need: every extra
permission slows the catalogue review down.
