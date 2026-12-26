# Developer tools

Everything is an `astra-bot` command. Pick the device with `--device <serial>` when more than one is connected.

| Command | What for |
|---|---|
| `astra-bot devices` | the list of phones and emulators |
| `astra-bot shot [-o file.png]` | a screenshot for templates |
| `astra-bot crop <screenshot> X Y W H -o templates/name.png` | cut a template; warns you if it looks like several places |
| `astra-bot record --seconds 30 --fps 2` | record frames into `recordings/<time>` |
| `astra-bot replay recordings/<folder> <bot>` | run the bot against a recording, without a phone |
| `astra-bot run <bot> [--mode m] [--set k=v] [-v]` | run it on the device |
| `astra-bot run <bot> --screen 1080x2400` | run it (or `shot`) with a screen of another size on your phone; `astra-bot screen reset` puts the screen back if the phone was disconnected |
| `astra-bot screens <screenshots> <bot>` | which templates are found on screenshots from different phones ([screens](13-any-screen.md)) |
| `astra-bot run <bot> --no-ticket` | check that the bot stops by itself without a licence |
| `astra-bot bench` | the speed of screenshots |
| `astra-bot check [--strict]` | the manifest; with `--strict` the code checks used for the catalogue |
| `astra-bot pack` | build the `.astrabot` for an application |
| `astra-bot mcp [--bot folder]` | the MCP server for AI models |
| `astra-bot info` | version, adb, the test key |

## Recordings and running without a phone

A recording is a folder with PNG frames and `frames.jsonl`. `replay` hands the bot one frame after another and
writes the taps into `actions-<time>.jsonl` next to the frames (which action, on which frame). That makes it easy to:

- debug vision on one and the same set of screens;
- check that an edit did not break the bot (compare `actions-*.jsonl` before and after);
- work without a phone in your hands.

`--loop` plays the recording round and round. When the frames run out, the bot stops normally (`replay_end`).

## MCP

MCP lets an AI model (Claude Desktop, Claude Code, Codex, Cursor and others) work on the phone and the bot
together with you: look at the screen, cut templates, write and fix the bot code, run it and read the log.

```powershell
claude mcp add astra-bot -- astra-bot mcp --bot D:\bots\coin-farm
```

Claude Desktop and other stdio clients: the command `astra-bot mcp` with no arguments. If **Astra Qt is
running**, the server finds it by itself (the file `%LOCALAPPDATA%\AstraQt\mcp.json`) and works through it:
fast frames, the phone of that session, its licence and its confirmation windows. If it is not — through ADB,
as before. While the link to Astra Qt is alive, the SDK does not send `adb input` to its phone (double input
breaks the touches).

### Tools

| Group | Tools | What they do |
|---|---|---|
| General | `astra_status` | Python, libraries, adb, phones, Astra Qt, the bot folder, the running bot, a hint |
| | `docs_read(topic)` | a document of the guide: quickstart, manifest, api, tools, rules, errors, protocol, … |
| Phone | `phone_screenshot` | a screenshot (JPEG 1024 px + the full frame size in the text) |
| | `phone_tap`, `phone_swipe`, `phone_key`, `phone_text` | taps, swipes, system buttons, typing text |
| Vision | `cv_crop` | cut a template, check that it is unique, write down the base frame size |
| | `cv_find` | find a template: the matches, the best score, a picture with boxes |
| | `cv_color` | the colour of a point (B, G, R and hex) |
| Project | `bot_create`, `bot_add`, `bot_list` | create a bot in the bot folder, add a folder, list the bots |
| | `bot_files`, `bot_read`, `bot_write`, `bot_edit`, `bot_undo` | the bot files (the edit history is in `.astra-history/`) |
| | `bot_check` | the manifest and the code |
| Running | `bot_start`, `bot_stop`, `bot_reload` | start, stop, restart after an edit |
| | `bot_status`, `bot_logs`, `bot_frame` | the state (with the tail of stderr after a crash), the log by the `since` cursor, the bot's frame |
| | `bot_settings` | without `values` — the values and the schema, with `values` — change them (the rest are kept) |

The old names `screenshot`, `tap`, `swipe`, `key`, `crop_template`, `find_template`, `devices` still work as
aliases of the new ones.

### Rules for the calls

- **Coordinates are fractions 0..1** of the screen width and height (the middle is `0.5, 0.5`); the whole
  numbers `0` and `1` are fractions too. Pixels only with `"units": "px"`. Regions are `[x, y, w, h]` in fractions.
- **A bot is named by its `id`** from the manifest; the folder is only needed in `bot_create` and `bot_add`.
- **Errors** arrive as `{code, message, hint, next}` — see [08-errors.md](08-errors.md).
- The bot's files can only be edited inside its own folder and only with the extensions
  `.py .json .md .txt .toml .yaml .yml .ini .cfg`, up to 256 KB; before every write the previous version goes
  into `.astra-history/` (`bot_undo` brings it back).

The order of work that the server suggests to the model by itself (`instructions`, the prompts `new_bot` and `fix_bot`):

```
astra_status → bot_create → phone_screenshot → cv_crop → cv_find → bot_write/bot_edit
             → bot_start  → bot_logs(since)  → bot_edit → bot_reload
```

The documentation and the examples live inside the server: the resources `astra://docs/<topic>` and
`astra://examples/<name>/<file>` (and the same text through `docs_read`).
The English guide is there too: `docs_read(topic, lang="en")` or the resources `astra://docs/en/<topic>`
(the prompts `new_bot` and `fix_bot` take the same `lang`).

An example task for the model: "Make a bot that takes the daily reward: take a screenshot, cut the button out,
finish main.py, run it and check the log."

In Astra Qt the same tools will live in its own MCP server (Settings → MCP); the sets still differ.

## The verbose log

`astra-bot run -v` shows `print()` and everything the bot writes to stderr. The variable `ASTRA_BOT_DEBUG=1`
turns on the `debug` level of `self.log`.
