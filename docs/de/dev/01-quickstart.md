# Schnellstart

## 1. Installieren

Du brauchst Python 3.10 oder neuer und ein Handy mit eingeschaltetem USB-Debugging (oder einen Emulator: BlueStacks, LDPlayer, MuMu…).

```powershell
py -m venv .venv
.venv\Scripts\activate
pip install astraqt-sdk          # offline: die .whl-Datei aus dem Entwickler-Kit (Ordner sdk)
astra-bot info                   # Version, ob adb gefunden wurde
astra-bot devices                # dein Handy muss im Zustand device stehen
```

Das SDK findet `adb` von selbst: neben Astra Qt, im Android SDK, in PATH. Wenn es keines gefunden hat,
zeig ihm den Weg mit `--adb pfad\zu\adb.exe`.

## 2. Ein neuer Bot

```powershell
astra-bot new nick.coin-farm --game com.example.game
```

Du bekommst einen Ordner `coin-farm`:

```
coin-farm/
  astra-bot.json   Manifest: Name, Einstellungen, Modi, Berechtigungen
  main.py          der Code des Bots
  README.md        Beschreibung für die Nutzer
  templates/       Bilder der Buttons, die auf dem Bildschirm gesucht werden
```

`id` (`nick.coin-farm`) ist der eindeutige Name des Bots: `autor.name`, lateinische Buchstaben, Ziffern, `. - _`.
Das Paket des Spiels (`com.example.game`) siehst du in der Adresse der Spielseite bei Google Play.

## 3. Ein Template für einen Button

```powershell
astra-bot shot -o shots\game.png                                   # Screenshot
astra-bot crop shots\game.png 840 1630 400 120 -o coin-farm\templates\button.png
```

`X Y W H` sind die linke obere Ecke, die Breite und die Höhe des Buttons in Pixeln des Screenshots.
Paint ist praktisch, um sie abzulesen: Setz die Maus auf eine Ecke, die Koordinaten stehen unten im Fenster.
`crop` nennt dir die Grundgröße des Screenshots: Schreib sie in `screen` im Manifest, dann passen sich die Templates
von selbst an Handys mit einer anderen Auflösung an.

## 4. Der Code

```python
from astra_bot import Bot, run, vision

class CoinFarm(Bot):
    def loop(self):
        frame = self.device.frame()                       # ein frischer Frame
        button = vision.find(frame, "templates/button.png")
        if button:
            self.device.tap(button)                       # tippt in die Mitte des Fundes
            self.status("Tippe", done=self.counter("done", 1))
        self.sleep(self.settings["delay"])                # eine Pause; „Stopp“ bricht sie sofort ab

if __name__ == "__main__":
    run(CoinFarm)
```

## 5. Starten

```powershell
astra-bot run coin-farm                         # Strg+C zum Stoppen
astra-bot run coin-farm --set delay=0.5 -v      # eine Einstellung und ein ausführliches Log (print() erscheint auch)
```

## 6. In Astra Qt

„Bots“ → „Meine Bots“ → „+ Bot hinzufügen“ → wähle den Ordner `coin-farm`. Der Bot bekommt das Abzeichen „TEST“, das Formular mit den
Einstellungen aus dem Manifest, das Log und den Status. Test-Bots pro Tarif: Basic 1, Plus 2, Pro 3, Max 5.

## Weiter

- Lass das Handy in Ruhe und lass den Bot gegen eine Aufnahme laufen: [Werkzeuge](04-tools.md).
- Debuggen zusammen mit einem KI-Modell über MCP: [Werkzeuge → MCP](04-tools.md#mcp).
- Veröffentlichen: [Veröffentlichen](06-publishing.md).
