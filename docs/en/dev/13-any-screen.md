# One bot for every screen

You have one phone and the players have many: 19.5:9, 20:9, 16:9, tablets, emulators. `self.screen` turns your
coordinates and templates into the player's screen. It is optional: `self.device` and `vision` work as before.

You need SDK 1.3.0. It works in the published Astra Qt 1.4.2 too, but that one carries SDK 1.2.0 inside: install the new
one into the bot folder, `py -m venv .venv` and `.venv\Scripts\pip install astraqt-sdk`.

## Why a bot breaks

A game does not stretch the picture. A button keeps its size and holds on to its own edge: "Play" to the bottom right
corner, the table to the centre. On a longer screen the distance between them is different, and coordinates from your
phone miss.

## How to use it

1. Write down the size of **your** screenshot (`astra-bot shot` prints it):

```json
"screen": { "base_width": 1440, "base_height": 3120, "orientation": "portrait" }
```

2. Cut the templates. `crop` remembers next to them, in `templates/places.json`, where each one comes from:

```powershell
astra-bot crop shots\game.png 1040 2800 340 220 -o templates\play.png
```

3. In the code use `self.screen` instead of `vision` and `self.device`:

```python
def loop(self):
    if self.screen.tap_template("templates/play.png"):       # the SDK knows the scale and the place
        self.status("Playing")
    self.screen.tap(1290, 2950, anchor="bottom right")       # pixels of your screenshot
    self.screen.swipe((200, 2900), (720, 1560))              # a card from the hand to the table
    self.sleep(0.5)
```

| Call | What it does |
|---|---|
| `find(template, threshold=0.85, region=None)` | find a template: first where it was cut, then on the whole screen; `Match` or `None` |
| `wait_for(template, timeout=10)`, `tap_template(template, timeout=0)` | wait for it; find and tap |
| `tap(x, y)`, `hold(x, y, ms=600)`, `swipe(from, to, ms=300)` | numbers are pixels of your screenshot, `Match` and `Point` are places already found |
| `frame()` | the frame in pixels of your screenshot: 1080×2400 with a base of 1440×3120 looks like 1440×3200 |
| `region(x, y, w, h)`, `point(x, y)` | where this area or point is on the player's screen, for `frame().crop(...)` |
| `to_device(x, y)` | fractions for `self.device`, for example `with self.device.finger(0, self.screen.to_device(300, 2700)):` |
| `size` | the size of the player's screen in your pixels |

Tap what `self.screen` found with `self.screen.tap`, and what `vision` found on an ordinary frame with `self.device.tap`.

## Anchors

`anchor` says which edge the button holds on to: `left`, `right`, `top`, `bottom`, `center` and `stretch` (a place in
per cent), for example `"bottom right"`. Without it the SDK takes the nearest edge and counts the middle third of the
screen from the centre. That is a guess, usually a right one. If a button is shifted on another screen, write `anchor`
yourself: in the call, or while cutting, `astra-bot crop ... --anchor "bottom right"`.

## The scale of the game: screen.scale

| Value | When |
|---|---|
| `"short"` (the same without the field) | the size of the buttons follows the short side; fits most games |
| `"width"`, `"height"` | it follows the width or the height: visible on tablets |
| a number from 0 to 1 | in between, like Match in Unity: 0 is the width, 1 is the height |
| `"auto"` | the SDK measures the scale by the first template it finds and remembers it for this screen |

## How to check other screens

**On your own phone.** The phone shows a screen of another size for a while, and the game lays out its buttons the way
the player sees them:

```powershell
astra-bot shot --screen 1080x2400 -o shots\20x9.png
astra-bot run . --screen 720x1600
```

`astra-bot` asks before it changes anything and puts the old screen back at the end. If the cable came out earlier, the
next start with `--screen` or `astra-bot screen reset` puts it back. The most common screens are `1080x2400`,
`1080x2340`, `720x1600`, `1440x3120`, the emulators `1080x1920` and `720x1280`, the tablet `1600x2560`.

On realme, OPPO and OnePlus first turn on "Disable permission monitoring" in the developer options, on Xiaomi "USB
debugging (Security settings)".

**With screenshots.** Collect screenshots from different phones in a folder, for example from players:

```powershell
astra-bot screens shots .
```

The command shows which template was found on which screenshot, and where. A screenshot stretched to another size in an
image editor is no good: the real game would lay out the buttons differently.

## If a screen does not fit at all

Write which proportions the bot can do, the long side to the short one:

```json
"screen": { "base_width": 1440, "base_height": 3120, "aspect": [1.77, 2.4] }
```

On another screen the bot does not start and says why at once, instead of stopping in the middle of a match.

## Moving a bot that was written for one phone

1. Write `base_width` and `base_height` of your phone.
2. Code that reads pixels by itself: use `frame = self.screen.frame()`. On your phone the frame stays the same.
3. Taps by numbers: `self.device.tap(x, y)` → `self.screen.tap(x, y)`. Areas: `self.screen.region(x, y, w, h)`.
4. Check `--screen 1080x2400` and `--screen 720x1600`, and set `anchor` where it missed.
5. Your own `wm size` in the bot is not needed any more: the player's screen stays as it is.

## What self.screen cannot do

- Another layout: if the game shows other buttons on a tablet, you need templates of their own.
- Tiny pictures: on 720×1600 a digit is half the size it has on 1440×3120 and may be unreadable. Check on `720x1600`.
- Rotation: a bot for a portrait screen does not work on a landscape one.

Example: [examples/any-screen](../../../examples/any-screen/).
