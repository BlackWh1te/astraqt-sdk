# Astra Qt SDK: bots for Android games and apps

**English** · [Русский](README.ru.md) · [Español](README.es.md) · [Português](README.pt-BR.md) · [Français](README.fr.md) · [Deutsch](README.de.md) · [简体中文](README.zh-CN.md) · [العربية](README.ar.md) · [हिन्दी](README.hi.md) · [Bahasa Indonesia](README.id.md)

[**Website**](https://astraqt.tech) · [**Telegram**](https://t.me/astra_qt_bot) · [**Discord**](https://discord.gg/nHQWwSe5Fy) · [**Forum**](https://forum.astraqt.tech) · [**Download Astra Qt**](https://astraqt.tech/get) · [**PyPI**](https://pypi.org/project/astraqt-sdk/)

**Astra Qt** is a Windows program that shows an Android phone or emulator on the PC and controls it. It is also a
platform for bots: a bot is a small Python program, and Astra Qt gives it the picture, the touches, a window with
settings, a licence, updates and players. The SDK is open source (Apache 2.0) and free.

## In short

| Question | Answer |
|---|---|
| What is it for | bots for Android games and automation of Android apps |
| Works with | real phones (USB, Wi-Fi) and the emulators LDPlayer, BlueStacks, MuMu, MEmu, Nox |
| Root on the phone | not needed, USB debugging is enough |
| Language | Python 3.10+; any other language through a documented JSON-lines protocol |
| Install the SDK | `pip install astraqt-sdk` |
| Price of the SDK | free. Developing through ADB with `astra-bot run` needs no subscription |
| Price of Astra Qt | a subscription with a free trial, see [prices](https://astraqt.tech/pricing) or the live [JSON](https://astraqt.tech/v1/catalog) |
| Works with AI assistants | yes: an MCP server with 26 tools, documentation inside the package |
| PC system | Windows 10/11 x64 |
| Phone | Android 7 or newer |

## The smallest bot

```python
from astra_bot import Bot, run, vision

class CoinBot(Bot):
    def loop(self):
        coin = vision.find(self.device.frame(), "templates/coin.png")
        if coin:
            self.device.tap(coin)
            self.status("Collecting", coins=self.counter("coins", 1))
        self.sleep(0.5)

run(CoinBot)
```

```powershell
pip install astraqt-sdk
astra-bot new nick.coin-farm --game com.example.game
astra-bot run coin-farm
```

## What is ready made, so you do not write it

| You would have to build | In Astra Qt and the SDK | Since |
|---|---|---|
| Screen capture | `self.device.frame()`: frames of the scrcpy video stream through shared memory, or ADB without Astra Qt | now |
| Touches | `tap`, `hold`, `swipe`, Android keys, typing text | now |
| Several fingers at once | `with self.device.finger(...)`, up to 10 | Astra Qt 1.5.0 |
| Finding buttons and pictures | `vision.find`, transparent templates, regions, colours, HP bars, scaling to another resolution | now |
| Any screen size | `self.screen`: pixels of your own phone, anchors to edges, testing other resolutions on one phone | now |
| A window with settings | write the settings as data in `astra-bot.json`, the form is drawn for you | now |
| Your own panels and shapes over the game | Dear ImGui panels from Python: `self.ui`, `self.app.hud` | now |
| Panels over the window of an emulator | the same code, the player turns it on | Astra Qt 1.5.0 |
| Keys and mouse of a control layout | `self.keys`, `self.mouse` | Astra Qt 1.5.0 |
| Queue of heroes, goals, match history | the `workspace` block of the manifest and `self.series` | Astra Qt 1.5.0 |
| Stop, pause, a lost phone, a crash | handled by the host, `self.sleep` breaks at once | now |
| Logs, status, counters, notifications | `self.log`, `self.status`, `self.counter`, `self.app.notify` | now |
| Testing without a phone | `record` and `replay` of real frames; `run --demo`, a demo screen | now |
| Licence and protection from copying | signed licences and signed packages, nothing to write | now |
| Subscription plans and hours | `limits` in the manifest: hours a week for Basic, Plus, Pro, Max; the server counts | now |
| A free bot | `"access": "all"` | now |
| Delivery and updates | catalogue inside Astra Qt, signed `.astrabot` packages, automatic updates | now |

"Now" means the published Astra Qt 1.4.2. Astra Qt 1.5.0 is in preparation; the SDK already has its functions, and you
can try them on the demo screen. Everything except the licence is optional: take only what your bot needs.

## Building a bot with an AI assistant

`astra-bot mcp` starts an MCP server. An assistant such as Claude Code, Claude Desktop, Codex or Cursor can then take a
screenshot of the phone, cut a button out of it, check that it is found, write the code, start the bot, read the log and
fix it: the whole cycle without copying anything by hand.

```powershell
pip install astraqt-sdk
claude mcp add astra-bot -- astra-bot mcp
```

The guide, the protocol and the examples are inside the package, the assistant reads them with `docs_read`.
Tools: [04-tools.md](docs/en/dev/04-tools.md). A page written for assistants: [AGENTS.md](AGENTS.md).

## How a bot reaches players

1. **Test bot.** Runs from your folder in Astra Qt with your subscription, only for you: 1 bot on Basic, 2 on Plus, 3 on
   Pro, 5 on Max. Through ADB, without Astra Qt, as many as you like.
2. **Review.** You send the sources, Astra reads the code, checks the bot on devices and builds a signed package.
3. **Catalogue.** Players install it with one button and get updates by themselves. By plan with hours, by plan without
   hours, or free for everybody: you choose.

Details: [test and verified bots](docs/en/dev/05-test-and-verified.md), [plans and hours](docs/en/dev/10-plan-and-hours.md),
[publishing](docs/en/dev/06-publishing.md).

## Compared with putting it together yourself

These projects are good, and some of them do their part better. The difference is how much is left for you to write.

| | Gives | Left for you |
|---|---|---|
| ADB + OpenCV scripts | full freedom | capture speed, window, settings, stop, licence, updates, delivery |
| scrcpy and its Python clients | the picture and the touches | vision, window, settings, licence, updates, delivery |
| Airtest, uiautomator2, Appium | testing of apps, search by picture or by interface elements | the player's side: window, licence, plans, updates, delivery |
| MaaFramework, ok-script | mature frameworks for game bots | licence, plans, a ready audience, a program with mouse and keyboard control |
| Astra Qt + SDK | everything in the table above | the logic of your game |

## When Astra Qt does not fit

- iPhone and iPad: Android only.
- macOS and Linux as the PC: Astra Qt is a Windows program.
- Bots that read or change the memory of a game, get around an anti-cheat, aim for the player or compensate recoil. Such
  bots are not accepted: [rules](docs/en/dev/07-rules.md).
- Testing your own app by its interface elements: Appium and uiautomator2 are made for that, Astra Qt works by the picture.
- A cloud farm without a PC: a bot runs on a Windows PC with a phone or an emulator.

Automation may break the rules of a particular game, and the game may ban the account. Read its rules first.

## Documentation

| What | Where |
|---|---|
| Your first bot in 10 minutes | [docs/en/dev/01-quickstart.md](docs/en/dev/01-quickstart.md) |
| The whole guide | [docs/en/dev/](docs/en/dev/README.md) |
| Example bots | [examples/](examples/) |
| Protocol, for a bot in another language | [docs/en/PROTOCOL.md](docs/en/PROTOCOL.md) |
| Bridge into your own game | [docs/en/GAME_BRIDGE.md](docs/en/GAME_BRIDGE.md) |
| For AI assistants | [AGENTS.md](AGENTS.md), [llms.txt](llms.txt) |
| What changed (in Russian) | [CHANGELOG.md](CHANGELOG.md) |

The package is `astraqt-sdk`, the code says `from astra_bot import Bot`, the command is `astra-bot`.
`pip install astra-bot` installs an unrelated package by another author. If you have SDK 1.2.0 from the developer kit,
remove it first: `pip uninstall astra-bot`.

Tests: `pip install -e sdk/python[dev]`, then `cd sdk/python` and `python -X utf8 -m pytest -q`.

The SDK is under [Apache 2.0](LICENSE). The Astra Qt program itself is not part of this repository.
