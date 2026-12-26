# Astra Qt SDK

Русский: [README.md](README.md)

A Python library for bots that play Android games and use Android apps. The bots run inside
[Astra Qt](https://astraqt.tech) (Windows): it shows the phone on the PC, starts the bot and gives it the picture and the touches.

```powershell
py -m venv .venv
.venv\Scripts\activate
pip install astraqt-sdk
astra-bot new nick.my-bot --game com.example.game
astra-bot run my-bot
```

The package is `astraqt-sdk`, the code says `from astra_bot import Bot`, the command is `astra-bot`.
`pip install astra-bot` installs an unrelated package by another author.
If you have SDK 1.2.0 from the developer kit, remove it first: `pip uninstall astra-bot`.

| What | Where |
|---|---|
| Guide for bot developers | [docs/en/dev/](docs/en/dev/README.md) |
| Rules: which bots are accepted | [docs/en/dev/07-rules.md](docs/en/dev/07-rules.md) |
| Example bots | [examples/](examples/) |
| Protocol between a bot and Astra Qt | [docs/en/PROTOCOL.md](docs/en/PROTOCOL.md) |
| Bridge into your own game | [docs/en/GAME_BRIDGE.md](docs/en/GAME_BRIDGE.md) |
| What changed (in Russian) | [CHANGELOG.md](CHANGELOG.md) |

Tests: `pip install -e sdk/python[dev]`, then `cd sdk/python` and `python -X utf8 -m pytest -q`.

The SDK is under [Apache 2.0](LICENSE). The Astra Qt program itself is not part of this repository.
