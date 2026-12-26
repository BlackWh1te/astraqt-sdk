# Quick start

## 1. Install

You need Python 3.10 or newer and a phone with USB debugging turned on (or an emulator: BlueStacks, LDPlayer, MuMu…).

```powershell
py -m venv .venv
.venv\Scripts\activate
pip install astraqt-sdk          # offline: the .whl file from the developer kit (sdk folder)
astra-bot info                   # version, whether adb was found
astra-bot devices                # your phone must be in the device state
```

The SDK finds `adb` on its own: next to Astra Qt, in the Android SDK, in PATH. If it did not find one,
point at it with `--adb path\to\adb.exe`.

## 2. A new bot

```powershell
astra-bot new nick.coin-farm --game com.example.game
```

You get a `coin-farm` folder:

```
coin-farm/
  astra-bot.json   manifest: name, settings, modes, permissions
  main.py          the bot code
  README.md        description for users
  templates/       pictures of buttons to look for on the screen
```

`id` (`nick.coin-farm`) is the unique name of the bot: `author.name`, Latin letters, digits, `. - _`.
You can see the game package (`com.example.game`) in the address of the game page on Google Play.

## 3. A button template

```powershell
astra-bot shot -o shots\game.png                                   # screenshot
astra-bot crop shots\game.png 840 1630 400 120 -o coin-farm\templates\button.png
```

`X Y W H` is the top-left corner, the width and the height of the button in the pixels of the screenshot.
Paint is a handy way to read them: put the mouse on a corner and the coordinates show at the bottom of the window.
`crop` will tell you the base size of the screenshot: write it into `screen` in the manifest and the templates
will then adjust themselves to phones with a different resolution.

## 4. The code

```python
from astra_bot import Bot, run, vision

class CoinFarm(Bot):
    def loop(self):
        frame = self.device.frame()                       # a fresh frame
        button = vision.find(frame, "templates/button.png")
        if button:
            self.device.tap(button)                       # tap the centre of what was found
            self.status("Tapping", done=self.counter("done", 1))
        self.sleep(self.settings["delay"])                # a pause; "Stop" breaks it immediately

if __name__ == "__main__":
    run(CoinFarm)
```

## 5. Running it

```powershell
astra-bot run coin-farm                         # Ctrl+C to stop
astra-bot run coin-farm --set delay=0.5 -v      # a setting and a verbose log (print() shows up too)
```

## 6. Inside Astra Qt

"Bots" → "My bots" → "+ Add bot" → pick the `coin-farm` folder. The bot gets a "TEST" badge, the settings form from the
manifest, the log and the status. Test bots per plan: Basic 1, Plus 2, Pro 3, Max 5.

## Next

- Leave the phone alone and run the bot against a recording: [tools](04-tools.md).
- Debug together with an AI model over MCP: [tools → MCP](04-tools.md#mcp).
- Publish it: [publishing](06-publishing.md).
