# astraqt-sdk

SDK for writing bots for Android games and apps. The bots run inside [Astra Qt](https://astraqt.tech) (Windows): it
shows the phone on the PC, starts the bot and gives it the picture and the touches.

```
pip install astraqt-sdk
```

```python
from astra_bot import Bot, run, vision

class CoinBot(Bot):
    def loop(self):
        coin = vision.find(self.device.frame(), "templates/coin.png")
        if coin:
            self.device.tap(coin)
            self.status("Collecting", coins=self.counter("coins", 1))
        self.sleep(0.5)

if __name__ == "__main__":
    run(CoinBot)
```

- The package is `astraqt-sdk`, the import is `astra_bot`, the command is `astra-bot`.
  `pip install astra-bot` installs an unrelated package by another author.
- `astra-bot new` makes a bot from a template, `astra-bot run` runs it on a phone over ADB, just like Astra Qt;
  `astra-bot run . --demo` needs no phone.
- Tools: `devices`, `shot`, `crop`, `record`, `replay`, `bench`, `pack`, `mcp`, `check --strict`.
- Python 3.10+, dependencies: numpy, opencv-python-headless, cryptography.
- Bots that give an unfair advantage in competitive games (aim assist, recoil control and the like) are not accepted.

Moving from the old `astra-bot` 1.2.0 wheel: run `pip uninstall astra-bot` first.

Documentation: [English](https://github.com/BlackWh1te/astraqt-sdk/tree/main/docs/en/dev) ·
[Русский](https://github.com/BlackWh1te/astraqt-sdk/tree/main/docs/dev).
Examples: [examples](https://github.com/BlackWh1te/astraqt-sdk/tree/main/examples).
