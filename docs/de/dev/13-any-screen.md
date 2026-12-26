# Ein Bot für jeden Bildschirm

Du hast ein Handy und die Spieler haben viele: 19,5:9, 20:9, 16:9, Tablets, Emulatoren. `self.screen` rechnet deine
Koordinaten und Templates auf den Bildschirm des Spielers um. Es ist optional: `self.device` und `vision` arbeiten wie bisher.

Du brauchst SDK 1.3.0. Es läuft auch im veröffentlichten Astra Qt 1.4.2, aber das trägt SDK 1.2.0 in sich: Installier das neue
in den Bot-Ordner, `py -m venv .venv` und `.venv\Scripts\pip install astraqt-sdk`.

## Warum ein Bot kaputtgeht

Ein Spiel zieht das Bild nicht auseinander. Ein Button behält seine Größe und hält sich an seinem eigenen Rand fest: „Spielen“ an der
unteren rechten Ecke, der Tisch in der Mitte. Auf einem längeren Bildschirm ist der Abstand zwischen ihnen anders, und Koordinaten von deinem
Handy gehen daneben.

## Wie man es benutzt

1. Schreib die Größe **deines** Screenshots auf (`astra-bot shot` gibt sie aus):

```json
"screen": { "base_width": 1440, "base_height": 3120, "orientation": "portrait" }
```

2. Schneide die Templates. `crop` merkt sich daneben, in `templates/places.json`, woher jedes stammt:

```powershell
astra-bot crop shots\game.png 1040 2800 340 220 -o templates\play.png
```

3. Nimm im Code `self.screen` statt `vision` und `self.device`:

```python
def loop(self):
    if self.screen.tap_template("templates/play.png"):       # das SDK kennt die Skalierung und die Stelle
        self.status("Spiele")
    self.screen.tap(1290, 2950, anchor="bottom right")       # Pixel deines Screenshots
    self.screen.swipe((200, 2900), (720, 1560))              # eine Karte von der Hand auf den Tisch
    self.sleep(0.5)
```

| Aufruf | Was er tut |
|---|---|
| `find(template, threshold=0.85, region=None)` | ein Template finden: erst dort, wo es geschnitten wurde, dann auf dem ganzen Bildschirm; `Match` oder `None` |
| `wait_for(template, timeout=10)`, `tap_template(template, timeout=0)` | darauf warten; finden und tippen |
| `tap(x, y)`, `hold(x, y, ms=600)`, `swipe(from, to, ms=300)` | Zahlen sind Pixel deines Screenshots, `Match` und `Point` sind schon gefundene Stellen |
| `frame()` | der Frame in Pixeln deines Screenshots: 1080×2400 sieht bei einer Basis von 1440×3120 aus wie 1440×3200 |
| `region(x, y, w, h)`, `point(x, y)` | wo diese Fläche oder dieser Punkt auf dem Bildschirm des Spielers liegt, für `frame().crop(...)` |
| `to_device(x, y)` | Anteile für `self.device`, zum Beispiel `with self.device.finger(0, self.screen.to_device(300, 2700)):` |
| `size` | die Größe des Bildschirms des Spielers in deinen Pixeln |

Was `self.screen` gefunden hat, tippst du mit `self.screen.tap` an, und was `vision` auf einem gewöhnlichen Frame gefunden hat, mit `self.device.tap`.

## Anker

`anchor` sagt, an welchem Rand sich der Button festhält: `left`, `right`, `top`, `bottom`, `center` und `stretch` (eine Stelle in
Prozent), zum Beispiel `"bottom right"`. Ohne ihn nimmt das SDK den nächsten Rand und zählt das mittlere Drittel des
Bildschirms von der Mitte aus. Das ist geraten, meistens richtig. Wenn ein Button auf einem anderen Bildschirm verschoben ist, schreib `anchor`
selbst: im Aufruf, oder beim Schneiden, `astra-bot crop ... --anchor "bottom right"`.

## Die Skalierung des Spiels: screen.scale

| Wert | Wann |
|---|---|
| `"short"` (dasselbe wie ohne das Feld) | die Größe der Buttons folgt der kurzen Seite; passt zu den meisten Spielen |
| `"width"`, `"height"` | sie folgt der Breite oder der Höhe: auf Tablets zu sehen |
| eine Zahl von 0 bis 1 | dazwischen, wie Match in Unity: 0 ist die Breite, 1 ist die Höhe |
| `"auto"` | das SDK misst die Skalierung am ersten Template, das es findet, und merkt sie sich für diesen Bildschirm |

## Wie man andere Bildschirme prüft

**Auf dem eigenen Handy.** Das Handy zeigt eine Weile lang einen Bildschirm anderer Größe, und das Spiel legt seine Buttons so,
wie der Spieler sie sieht:

```powershell
astra-bot shot --screen 1080x2400 -o shots\20x9.png
astra-bot run . --screen 720x1600
```

`astra-bot` fragt, bevor es etwas ändert, und setzt den alten Bildschirm am Ende zurück. Wenn vorher das Kabel herausgerutscht ist, setzt ihn der
nächste Start mit `--screen` oder `astra-bot screen reset` zurück. Die häufigsten Bildschirme sind `1080x2400`,
`1080x2340`, `720x1600`, `1440x3120`, die Emulatoren `1080x1920` und `720x1280`, das Tablet `1600x2560`.

Auf realme, OPPO und OnePlus schalte zuerst in den Entwickleroptionen „Berechtigungsüberwachung deaktivieren“ ein, auf Xiaomi „USB-Debugging
(Sicherheitseinstellungen)“.

**Mit Screenshots.** Sammle Screenshots von verschiedenen Handys in einem Ordner, zum Beispiel von Spielern:

```powershell
astra-bot screens shots .
```

Der Befehl zeigt, welches Template auf welchem Screenshot gefunden wurde und wo. Ein Screenshot, der in einem Bildeditor auf eine andere Größe
gezogen wurde, taugt nicht: Das echte Spiel würde die Buttons anders legen.

## Wenn ein Bildschirm gar nicht passt

Schreib auf, welche Proportionen der Bot kann, die lange Seite zur kurzen:

```json
"screen": { "base_width": 1440, "base_height": 3120, "aspect": [1.77, 2.4] }
```

Auf einem anderen Bildschirm startet der Bot nicht und sagt sofort, warum, statt mitten in einem Match stehen zu bleiben.

## Einen Bot umstellen, der für ein Handy geschrieben wurde

1. Schreib `base_width` und `base_height` deines Handys auf.
2. Code, der Pixel selbst abliest: Nimm `frame = self.screen.frame()`. Auf deinem Handy bleibt der Frame derselbe.
3. Taps nach Zahlen: `self.device.tap(x, y)` → `self.screen.tap(x, y)`. Flächen: `self.screen.region(x, y, w, h)`.
4. Prüf `--screen 1080x2400` und `--screen 720x1600` und setz `anchor`, wo es danebenging.
5. Ein eigenes `wm size` im Bot brauchst du nicht mehr: Der Bildschirm des Spielers bleibt, wie er ist.

## Was self.screen nicht kann

- Ein anderer Aufbau: Wenn das Spiel auf einem Tablet andere Buttons zeigt, brauchst du eigene Templates dafür.
- Winzige Bilder: Auf 720×1600 ist eine Ziffer halb so groß wie auf 1440×3120 und vielleicht nicht lesbar. Prüf es auf `720x1600`.
- Drehung: Ein Bot für einen Hochkant-Bildschirm läuft nicht auf einem Querformat-Bildschirm.

Beispiel: [examples/any-screen](../../../examples/any-screen/).
