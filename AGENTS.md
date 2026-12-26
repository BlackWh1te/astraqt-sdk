# Astra Qt SDK: instructions for AI assistants

Read this when a user asks you to write, fix or explain a bot for an Android game or app, or to work on this repository.
Human overview: [README.md](README.md). Machine index: [llms.txt](llms.txt).

## Facts

- Package `astraqt-sdk` (PyPI), import `astra_bot`, command `astra-bot`, Python 3.10+, Windows. `astra-bot` on PyPI is
  an unrelated package: never install it.
- A bot runs in two places with the same code: inside Astra Qt (Windows app, needs its subscription or trial) and with
  `astra-bot run` through ADB (free, no Astra Qt needed).
- Published Astra Qt: 1.4.2. These need Astra Qt 1.5.0, which is not published yet: `workspace` and `self.series`,
  `self.collections`, `device.finger` and `device.touch`, `self.keys` and `self.mouse`, panels over an emulator window.
  They work now in `astra-bot run <bot> --demo` (keys and mouse need `app.profile`).
- Only the licence is mandatory and the SDK handles it. Every other manifest field beyond
  `format, format_version, id, name, version, author, entry` is optional. Do not add features the user did not ask for.

## Work through MCP when you can

`claude mcp add astra-bot -- astra-bot mcp` (any stdio client: command `astra-bot`, argument `mcp`). The cycle:

```
astra_status → bot_create → phone_screenshot → cv_crop → cv_find → bot_write / bot_edit
             → bot_check  → bot_start → bot_logs(since) → bot_edit → bot_reload
```

`docs_read(topic, lang="en")` returns any chapter: quickstart, manifest, api, tools, screens, ui, plan, workspace, rules, errors, protocol.
Coordinates in MCP tools are fractions 0..1 of the screen.

## Without MCP

```powershell
pip install astraqt-sdk
astra-bot new nick.my-bot --game com.example.game     # creates the folder my-bot
astra-bot shot -o shots\game.png                      # screenshot of the connected phone or emulator
astra-bot crop shots\game.png X Y W H -o my-bot\templates\button.png
astra-bot run my-bot -v                               # Ctrl+C stops it
astra-bot check my-bot --strict
```

## Shape of a bot

```python
from astra_bot import Bot, run, vision

class MyBot(Bot):
    def on_start(self): ...              # once
    def loop(self):                      # again and again; return False to finish
        frame = self.device.frame()
        hit = vision.find(frame, "templates/button.png", threshold=0.85, region=(0.0, 0.5, 1.0, 0.5))
        if hit:
            self.device.tap(hit)
            self.status("Tapping", done=self.counter("done", 1))
        self.sleep(self.settings["delay"])
    def on_stop(self, reason): ...       # save data here, do not tap

if __name__ == "__main__":
    run(MyBot)
```

| Need | Use |
|---|---|
| wait | `self.sleep(s)`, `self.wait_for(template, timeout)`, `self.wait_until(fn, timeout)` |
| input | `self.device.tap / hold / swipe / key / text / start_app` |
| find | `vision.find / find_all / find_any / find_color / bar_fill / changed` |
| any screen size | `self.screen.find / tap / tap_template / swipe / frame` with pixels of one screenshot, [13-any-screen.md](docs/en/dev/13-any-screen.md) |
| settings | `settings` in `astra-bot.json`, read `self.settings["key"]` |
| panels | `self.ui` (Dear ImGui), shapes on the picture `self.app.hud`; permission `app.ui` |
| files | write only into `self.data_dir` |
| hours by plan | `limits` in the manifest and `with self.play(level) as game:` |
| free for everybody | `"access": "all"` in the manifest |

## Mistakes to avoid

- `time.sleep` or a loop without `self.sleep`: the Stop button will not work.
- `self.device.tap` with pixels from one phone. If other people will use the bot, set `screen.base_width/base_height` and use `self.screen`.
- Mixing fractions and pixels in one region: it is an error. `(0, 0, 1, 1)` in whole numbers is a 1×1 pixel area.
- Colours are B, G, R.
- Taps without looking: after a tap wait for the next screen with `wait_for`.
- Asking for the `adb` or `network` permission without a need.

## Rules of the catalogue

No memory reading or injection, no anti-cheat bypass, no aim assist or recoil control, no purchases without the user's
explicit choice, no obfuscated code: [07-rules.md](docs/en/dev/07-rules.md). If the user asks for such a bot, say that
it will not be accepted. Automation may break the rules of a game: tell the user.

## Working on this repository

- Sources are in `sdk/python/astra_bot`, tests in `sdk/python/tests`. Run `python -X utf8 -m pytest -q` in `sdk/python`.
- `docs/` and `examples/` are copied into the package: after an edit run `python tools/sync_docs.py`.
- Russian (`docs/dev`) and English (`docs/en/dev`) must say the same; the other eight languages (`docs/<language>/dev`) follow
  the English text, `python tools/check_i18n.py` compares them.
- The bot protocol is described in [docs/en/PROTOCOL.md](docs/en/PROTOCOL.md); keep old bots working.
