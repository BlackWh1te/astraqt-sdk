# Tool errors (MCP)

Every failed call of an `astra-bot mcp` tool answers the same way: `isError: true`, and the very same JSON in
`structuredContent` and in the text.

```json
{
  "code": "edit_not_unique",
  "message": "That chunk shows up 3 time(s) in main.py.",
  "hint": "Take a bigger chunk so that it is the only one, or pass replace_all: true.",
  "next": "bot_read"
}
```

- `code` — for the program and the AI model, always in Latin letters;
- `message` — what happened, in plain words;
- `hint` — what to do;
- `next` — which tool to call next (empty when a human decides what comes next).

Sometimes there are extra fields next to them, for example `problems` — the list of manifest problems.

The codes come from the bot protocol (`docs/en/PROTOCOL.md`) plus the codes of the tools themselves. The table
in the code is `sdk/python/astra_bot/mcp_errors.py` (`CODES`).

## Protocol codes

| `code` | What it means | What to do | `next` |
|---|---|---|---|
| `bad_params` | the parameters of the call are wrong | check the names and the values: coordinates are fractions 0..1, a region is `[x, y, w, h]`, time is in ms | `docs_read` |
| `unknown_method` | there is no such tool | take the name from the tool list | — |
| `unsupported` | this input cannot do that | do the same with another tool, or by hand in Astra Qt | `astra_status` |
| `not_permitted` | there is no permission for the action | add the permission to `astra-bot.json`, a human will confirm it in Astra Qt | `bot_read` |
| `paused` | the phone is in the human's hands | wait and try again | `astra_status` |
| `not_foreground` | the bot's game is not on the screen | open the game on the phone | `phone_screenshot` |
| `rate_limited` | too many actions in a row | take a pause, call it less often | — |
| `device_lost` | the phone was disconnected | check the cable and USB debugging | `astra_status` |
| `timeout` | the device (or Astra Qt) did not answer in time | repeat the call | `astra_status` |
| `internal` | an error inside Astra | repeat it; if it keeps happening, show the text to the owner | — |

## Tool codes

| `code` | What it means | What to do | `next` |
|---|---|---|---|
| `needs_plan` | another Astra plan is needed: the Astra Qt MCP needs a Basic subscription, taps on the phone made by the AI need Pro | the plan is changed by a human, not by the AI; without Pro let the bot drive the phone (`bot_start`) | `astra_status` |
| `needs_consent` | a human has to allow it in the Astra Qt window | ask the human to press "Allow" and try again | `astra_status` |
| `phone_busy` | the phone is already driven by Astra Qt or by a bot | work through Astra Qt; a bot can be stopped with `bot_stop` | `astra_status` |
| `no_python` | no suitable Python was found for the bot | Python 3.10+ is needed; Astra Qt has one built in | `astra_status` |
| `sdk_missing` | this Python does not have the `astra_bot` library | `pip install astraqt-sdk`, or start it from Astra Qt | `astra_status` |
| `bot_not_found` | there is no bot with that `id` | take the `id` from the bot list | `bot_list` |
| `bad_manifest` | `astra-bot.json` has errors | fix the problems listed in the `problems` field | `bot_read` |
| `limit_reached` | the plan has no places left for test bots | stop or remove another bot in Astra Qt | `bot_list` |
| `not_running` | the bot is not running | start it with `bot_start` | `bot_start` |
| `no_device` | the phone is not connected | connect a phone with USB debugging, or start Astra Qt | `astra_status` |
| `no_screenshot` | there is no screenshot yet | take a screenshot | `phone_screenshot` |
| `file_not_allowed` | this file must not be touched | only files inside the bot folder: `.py .json .md .txt .toml .yaml .yml .ini .cfg`, up to 256 KB | `bot_files` |
| `edit_not_found` | there is no such chunk of text in the file | read the file and copy the chunk word for word, with the indentation | `bot_read` |
| `edit_not_unique` | the chunk shows up several times | take a bigger chunk, or `replace_all: true` | `bot_read` |

## Common cases

| What you see | Why | What to do |
|---|---|---|
| `bot_logs` shows `ModuleNotFoundError: cv2` | the bot has its own Python without OpenCV | `pip install astraqt-sdk` into its `.venv`, or start it from Astra Qt (the built-in Python) |
| `phone_tap` answers `bad_params` about fractions | the coordinate holds pixels instead of fractions | fractions 0..1 or `"units": "px"` |
| `phone_text` answers `phone_busy` while Astra Qt is running | text cannot be sent over ADB to a phone that is open in Astra Qt (it breaks the touches) | type the text in Astra Qt by hand |
| `cv_find` found nothing and the score is 0.7 | the template was cut from a frame of a different size | check `screen.base_width/base_height`, or cut the template again with `cv_crop` |
| `bot_start` answers `needs_consent` | the first run of a test bot is confirmed by a human | press "Allow" in Astra Qt |
