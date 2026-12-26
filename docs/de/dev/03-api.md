# Bot-API

```python
from astra_bot import Bot, run, vision, Frame, Match, Point, CallError, Stopped
```

## Lebenszyklus

```python
class MyBot(Bot):
    def on_start(self): ...            # einmal, vor dem ersten loop()
    def loop(self): ...                # immer wieder; False beendet den Lauf
    def on_stop(self, reason): ...     # einmal am Ende; Taps gehen hier, solange der Bot keinen Arbeitsbereich hat
    def on_series(self, state): ...    # Warteschlange, Ziel oder Pause haben sich geändert (der Arbeitsbereich)
    def on_action(self, action): ...   # der Nutzer hat einen Knopf aus workspace.actions gedrückt
    def on_clip(self, clip): ...       # eine Aufnahme hat begonnen oder wurde gespeichert
    def on_settings(self, changed): ...# der Nutzer hat die Einstellungen geändert, während der Bot läuft
    def on_ui(self, event): ...        # der Nutzer hat etwas in deinem Panel angefasst (self.ui)
    def on_pause(self): ...            # der Nutzer hat das Handy in die Hand genommen
    def on_resume(self): ...           # und wieder hergegeben

if __name__ == "__main__":
    run(MyBot)
```

`reason` in `on_stop`:

| `reason` | Wann |
|---|---|
| `finished` | `loop()` hat False zurückgegeben, oder `self.stop()` ohne eigenen Grund |
| `user` | der Nutzer hat „Stopp“ gedrückt |
| `licence` | die Lizenz ist abgelaufen oder das Programm hat sie entzogen |
| `no_hours` / `refused` / `offline` | die Stunden des Tarifs sind aufgebraucht / der Server hat abgelehnt / der Server hat nicht geantwortet (`NoHours`) |
| `device_lost` | das Handy oder der Emulator wurde getrennt |
| `app_exit` | Astra Qt wird geschlossen |
| `host_gone` | das Programm ist weg: der `stdin` des Bots wurde geschlossen |
| `stop` | der Host hat die Eingabe geschlossen (`stopping`): ein Bot mit `workspace` stoppt bereits |
| `replay_end` | die Aufnahme ist zu Ende (`astra-bot replay`) |
| `call_failed:<code>` | ein Aufruf an den Host ist fehlgeschlagen (`CallError`), zum Beispiel `call_failed:timeout` |
| `error:<Exception>` | der Bot ist abgestürzt |

`on_stop` wird gar nicht erreicht, wenn der Lauf nie begonnen hat: `bad_manifest`, `no_hello`, `bad_protocol`,
`wrong_bot`, `bad_run_kind`, `no_licence`. Sie erscheinen im Log und im Exit-Code (`stopped.reason`
in docs/en/PROTOCOL.md).

`on_stop` hat 15 Sekunden, und `self.sleep()` wartet dort höchstens 2 Sekunden am Stück. Taps gehen nur in Bots
ohne `workspace`: Mit einem ist die Eingabe ab der ersten Sekunde des Stopps geschlossen und das SDK überspringt sie.
Eine Ausnahme aus `on_stop` (auch `self.stop()`) bricht das Ende des Laufs nicht mehr ab: Das SDK schreibt eine Zeile
ins Log und beendet sauber.

Solange der Nutzer das Handy in der Hand hält (pausiert), warten die Taps und `self.sleep()` endet nicht — der Bot macht
an derselben Stelle weiter. Du musst dich darum nicht kümmern.

## Was dir self gibt

| | |
|---|---|
| `self.device` | der Bildschirm und die Eingabe |
| `self.screen` | die Koordinaten und Templates deines Handys auf jedem Bildschirm ([Bildschirme](13-any-screen.md)) |
| `self.app` | die Werkzeuge von Astra Qt: Profile, Makros, Aufnahme, KI, HUD |
| `self.ui` | deine eigenen Panels im Fenster von Astra Qt ([Panels](09-ui.md)) |
| `self.bridge` | die Brücke in dein Spiel ([GAME_BRIDGE](../../en/GAME_BRIDGE.md)) |
| `self.settings` | die Einstellungen (nur lesen), `self.settings["rounds"]` |
| `self.mode` | die id des Laufmodus |
| `self.log` | das Log: `self.log.info(...)`, `.warning`, `.error`; in Astra Qt sichtbar |
| `self.data_dir` | ein Ordner für die Dateien des Bots (Zustand, Cache), bleibt zwischen den Läufen erhalten |
| `self.manifest` | das eingelesene Manifest |
| `self.run_kind` | `"test"` oder `"verified"` |
| `self.stopping`, `self.paused` | Flags |

## Warten und Stoppen

| | |
|---|---|
| `self.sleep(seconds)` | eine Pause. Nimm sie statt `time.sleep`: „Stopp“ bricht sie sofort ab |
| `self.wait_until(function, timeout, interval=0.25)` | warten, bis die Funktion etwas Wahres zurückgibt; `True`/`False` |
| `self.wait_for(template, timeout=10, threshold=0.85, region=None)` | auf ein Bild warten; `Match` oder `None` |
| `self.tap_template(template, timeout=0)` | finden und tippen; `True`, wenn getippt wurde |
| `self.stop(reason="finished")` | den Lauf aus dem Code heraus beenden |
| `self.thread(function, *args, name=None)` | eigene Arbeit in einem separaten Thread; gibt einen `Thread` zurück |

Das Stoppen ist auf der Ausnahme `Stopped` gebaut: Sie fliegt aus `sleep` und aus den Taps, wenn der Nutzer
„Stopp“ drückt. Wie `KeyboardInterrupt` erbt sie nicht von `Exception`, ein `try/except Exception` in deinem
Code fängt sie also nicht. Schreib kein nacktes `except:` und fang Gerätefehler mit `except CallError` ab.

### Eigene Threads

`self.thread(self.watch_chat)` startet einen Hintergrund-Thread: „Stopp“ geht leise durch ihn hindurch (ein `Stopped` darin
beendet einfach den Thread), und jeder andere Fehler landet mit seinem Traceback im Log, ohne den Lauf zu beenden.
Die Hooks (`on_settings`, `on_ui`, `on_series`, `on_action`, …) laufen immer im Thread von `loop()`, du musst also
nichts selbst sperren; in einem Hintergrund-Thread arbeiten `self.sleep()` und die Eingabe wie gewohnt und werden
von „Stopp“ genauso unterbrochen. `Connection.call` (jeder Aufruf an den Host) kann zwei Timeouts hintereinander warten:
erst die Warteschlange der Aufrufe, dann die Antwort selbst — bei `timeout=15` sind das bis zu 30 Sekunden.

## Status und Verlauf

```python
self.status("Läuft", coins=120, runs=3)    # die Statuszeile + die Felder der Karte
self.event("drop", "Ein Schwert ist gefallen", rarity="epic")   # eine Zeile im Verlauf
self.counter("coins", 5)                  # ein einfacher Zähler: +5, gibt die Summe zurück
self.preview(image)                       # ein Bild auf der Karte (ein Frame mit deinen eigenen Rahmen)
```

`status` darfst du oft aufrufen: Das SDK sendet es höchstens 5-mal pro Sekunde. `preview` kostet nichts, solange
niemand auf die Karte des Bots schaut.

## Das Gerät: self.device

### Frames

```python
frame = self.device.frame()          # Frame: frame.image (numpy BGR), frame.width, frame.height
frame = self.device.frame(max_side=960)   # kleiner — schneller zu durchsuchen
frame.pixel(100, 200)                # (B, G, R)
piece = frame.crop((x, y, w, h))     # ein Teil des Frames: seine Koordinaten beginnen in der Ecke der Region
frame.save("debug.png")
```

Ein zugeschnittener Frame behält `piece.origin` — seine linke obere Ecke in Pixeln des ganzen Frames — und `piece.to_full(hit)`
rechnet einen Fund auf dem Stück zurück in die Koordinaten des ganzen Frames. `vision.find` auf einem Stück gibt weiter die
Koordinaten dieses Stücks zurück: `self.device.tap(piece.to_full(hit))`.

In Astra Qt kommt ein Frame in 1–10 ms an (der Bildschirmstream). In `astra-bot run` (ADB) dauert es 0,3–1,5 s,
je nach Auflösung des Bildschirms: Auf großen Bildschirmen wählt das SDK von selbst einen schnellen JPEG-Screenshot
(`ASTRA_ADB_CAPTURE=raw` gibt exakte Pixel, ist aber langsamer). Zum Debuggen der Bilderkennung sind Aufnahmen
bequemer (`astra-bot record` / `replay`).

### Koordinaten

Überall darfst du **Pixel des Frames** (ganze Zahlen), **Anteile des Bildschirms** (gebrochene, von 0 bis 1),
einen `Point` oder ein `Match` übergeben:

```python
self.device.tap(540, 1650)       # Pixel des letzten Frames
self.device.tap(0.5, 0.85)       # Anteile: die Mitte der Breite, 85 % der Höhe
self.device.tap(match)           # die Mitte des gefundenen Templates
```

### Eingabe

| | |
|---|---|
| `tap(point)` | eine Berührung |
| `hold(point, ms=600)` | ein langer Druck |
| `swipe(from, to, ms=300)` | ein Wischen |
| `touch("down"/"move"/"up", point, pointer=0)` | Multi-Touch, Finger 0–9: ein Handy in Astra Qt und der Demo-Bildschirm; über ADB nur Finger 0 |
| `with finger(0, point) as f: f.move(point)` | ein Finger, der sich selbst löst, auch bei einem Fehler ([zwei Finger](11-workspace.md#zwei-finger-gleichzeitig)) |
| `release()` | jeden Finger lösen |
| `key("back")` / `back()` / `home()` | Android-Tasten: back, home, recents, enter, del, volume_up/down, power |
| `text("hello")` | Text eingeben (über ADB nur lateinische Buchstaben) |

### Apps und der Rest

| | |
|---|---|
| `foreground()` | das Paket der App auf dem Bildschirm |
| `game_open()` | ist das Spiel aus dem Manifest auf dem Bildschirm |
| `start_app()` / `stop_app()` | das Spiel starten/schließen (nur die Pakete aus `game.packages`) |
| `clipboard(text=None)` | die Zwischenablage (Astra Qt) |
| `push_file("data/save.json")` | eine Datei aus dem Bot-Ordner nach `/sdcard/Download` (die Berechtigung `files`) |

## Bilderkennung: vision

```python
hit = vision.find(frame, "templates/play.png", threshold=0.85, region=(0, 0.5, 1, 0.5))
hits = vision.find_all(frame, "templates/coin.png", 0.9, max_results=20)
best = vision.find_any(frame, ["templates/ok.png", "templates/ok_pressed.png"])
```

- `Match`: `x, y, w, h, score, name`, `match.center`.
- `region` ist `(x, y, w, h)` in Pixeln oder in Anteilen: nur dort suchen (schneller und ohne Fehltreffer).
  Anteile sind eine Region, in der alle vier Zahlen innerhalb von 0..1 liegen und mindestens eine gebrochen ist:
  `(0, 0.5, 1, 0.5)` ist die untere Hälfte des Frames. Alle vier als ganze Zahlen sind Pixel: `(0, 0, 1, 1)` ist eine
  Fläche von 1×1 px. Mischen wird abgelehnt (`(0, 0.5, 1920, 0.5)` ist ein Fehler).
- Ein transparentes PNG wird über seinen deckenden Teil gesucht: Schneide den Hintergrund in einem Bildeditor heraus.
- Templates skalieren sich selbst, wenn das Manifest `screen.base_width/base_height` hat. Sonst nimm `scale=0.5`.
  Die Skalierung folgt der **kurzen** Seite (die Größe der Spiel-Oberfläche folgt der Höhe des Bildschirms): ein Screenshot
  mit 2400×1080 ist auf einem Frame mit 1920×1080 gleich 1.0 und auf 2560×1440 gleich 1.333. Hat der Frame ein anderes
  Seitenverhältnis und wurde bei dieser Skalierung nichts gefunden, macht das SDK einen letzten Durchlauf mit der alten Skalierung nach der langen Seite.
- `gray=True` sucht in Graustufen (schneller, die Farbe ist egal).

| Farbe und Bildschirm | |
|---|---|
| `find_color(frame, (B,G,R), tolerance=20, region=None)` | die Mitte der Pixel dieser Farbe, oder `None` |
| `count_color(...)` | wie viele solche Pixel es gibt |
| `color_near(frame, point, (B,G,R), tolerance)` | ist die Farbe an dieser Stelle nah genug? |
| `bar_fill(frame, region, (B,G,R))` | wie voll ein HP/MP-Balken ist: 0..1 |
| `diff(a, b, region)` / `changed(a, b)` | hat sich der Bildschirm geändert |

Farben sind in OpenCV **B, G, R**, nicht RGB.

Für Text binde eine beliebige OCR-Bibliothek ein (zum Beispiel `rapidocr`).

## Werkzeuge von Astra Qt: self.app

| | Berechtigung |
|---|---|
| `profile_keys()` | `app.profile` — die Tasten des Steuerungsprofils des Spiels |
| `press_key("Q")` | `app.profile` — sie drücken wie von der Tastatur |
| `macros()`, `run_macro(id)` | `app.macros`; noch nicht verfügbar: Astra Qt 1.3.1 antwortet `unsupported` |
| `record("save_replay", seconds=30)` | `app.record` — die letzten Sekunden Video speichern |
| `ai_ask("Was ist auf dem Bildschirm?")` | `app.ai`; noch nicht verfügbar: Astra Qt 1.3.1 antwortet `unsupported` |
| `hud([{"kind": "box", "x":.., "y":.., "w":.., "h":.., "text": "mob"}])` | `app.ui` — Formen über dem Fenster des Handys |
| `notify("Fertig", "100 gesammelt")` | — eine Benachrichtigung im Tray |

In `astra-bot run` antworten sie alle (außer `notify` und `hud`) mit `CallError("unsupported")`: Prüf sie in Astra Qt.

## Tasten und Maus: self.keys, self.mouse

Ein Bot kann mit denselben Tasten spielen wie ein Mensch: mit Tasten und Mausbewegung statt mit Koordinaten. Wo welche Taste
auf dem Bildschirm liegt, steht in einem **Layout**. Das ist ein ganz normales Steuerungsprofil von Astra Qt: Setz die Tasten im Editor
(Strg+Umschalt+K) und leg die Profildatei in den Bot-Ordner.

```json
"permissions": ["app.profile"],
"layout": "layout.json"
```

```python
self.keys.press("Q")                    # drücken und loslassen
self.keys.hold("W", 1.5)                # anderthalb Sekunden halten
with self.keys.held("W", "Shift"):      # halten, solange der Block läuft
    self.mouse.move(400, 0)             # und gleichzeitig die Kamera nach rechts drehen
    self.mouse.click("left")            # Maustasten: left, right, middle, back, forward
self.mouse.move(0, -150, ms=300)        # sanft nach oben in 0,3 s
```

- Ohne `layout` wird das Profil genommen, das der Nutzer auf der Seite „Steuerung“ gewählt hat, aber nur auf dem Gerät „Handy in
  Astra Qt“. Mit einem eigenen Layout hängt der Bot nicht davon ab, was der Nutzer den Tasten zugewiesen hat, und läuft auf jedem Gerät.
- `self.keys.names` — die Tasten des Layouts und ihre Beschriftungen, `self.keys.source` — `"bot"` oder `"user"`, `self.keys.reload()`
  liest es neu ein.
- `mouse.move(dx, dy)`: `dx` nach rechts, `dy` nach unten. Die Einheit ist ein Pixel Mausbewegung in einem Handy-Fenster von 1920 Pixeln Breite
  bei Empfindlichkeit 1,0. Empfindlichkeit, DPI, Größe des Fensters und ob es aktiv ist, spielen keine Rolle: ein Befehl ist
  immer dieselbe Drehung. Ohne `ms` beträgt die Geschwindigkeit 3750 Einheiten pro Sekunde.
- Tasten und Maus sind Berührungen, für sie gilt also dasselbe: Pause, „Stopp“, eine fremde App auf dem Bildschirm, das Limit von 120
  Bewegungen pro Sekunde. Alles Gehaltene wird am Ende des Blocks losgelassen, nach einem Fehler und wenn der Bot stoppt.
- Unterstützt werden: eine gewöhnliche Taste, ein doppelter und ein mehrfacher Druck, ein Wischen, ein Joystick, der Mausblick und eine Android-Taste (auf dem Handy in
  Astra Qt nur „Zurück“ und „Start“). Zielen (`KMT_AIM`) und Makros gehen nur im Profil des Nutzers.
- Auf einem Emulator über ADB gibt es einen Finger: eine Taste und der Blick gleichzeitig geben `CallError("busy")`.
- Ein Layout ist keine Erlaubnis zum unfairen Spiel: Auto-Zielen und Rückstoßausgleich in kompetitiven Modi sind durch die
  [Regeln](07-rules.md) verboten, und so ein Bot kommt nicht in den Katalog.

Ein fertiger Bot ist `examples/keys-demo`, er braucht kein Handy. Das alte `self.app.press_key()` ist geblieben, wie es war.

## Panels: self.ui

```python
self.panel = (self.ui.panel("main", "Klicker")
              .toggle("farm", "Farmen", True)
              .slider("speed", "Pause, s", 1.0, min=0.2, max=5.0, step=0.1)
              .button("reset", "Zurücksetzen")
              .log("log", 6))
self.panel.show()                       # False — dieser Host zeichnet keine Panels, der Bot macht weiter
self.panel.append("log", "Runde 12")    # eine Zeile in das Log des Panels
self.sleep(self.panel["speed"])         # der Wert des Reglers
```

Drücke und Änderungen kommen in `on_ui(event)` an: `event.panel`, `event.id`, `event.event` (`change` oder
`click`), `event.value`. Es braucht die Berechtigung `app.ui`. Die Details: [Bot-Panels](09-ui.md).

## Fehler

`CallError.code`: `bad_params`, `not_permitted`, `not_foreground`, `rate_limited` (mehr als 30 Aktionen pro
Sekunde), `paused`, `device_lost`, `timeout`, `unsupported`, `internal`. `DeviceLost` heißt, dass das Handy
getrennt wurde. Eine nicht behandelte Ausnahme stoppt den Bot mit Exit-Code 1 und einem vollen Traceback im Log.
