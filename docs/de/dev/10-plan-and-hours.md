# Das Abo des Spielers: Tarif und Stunden

Der Bot weiß, welches Astra-Qt-Abo der Spieler hat, und entscheidet, was er darauf gibt. Die Stunden der Matches zählt
der **Astra-Server**, du musst keinen Zähler schreiben.

## Bezahlt oder kostenlos für alle

Pflicht ist nur die Lizenz: Ein geprüfter Bot startet mit der Erlaubnis des Astra-Servers, und das SDK kümmert sich
von selbst darum. Der Rest liegt bei dir:

| Wie | Was in `astra-bot.json` steht | Wer ihn starten darf |
|---|---|---|
| nach Tarif, mit Stunden | `limits`, siehe unten | die Tarife aus `limits.plans`, solange Stunden übrig sind |
| nach Tarif, ohne Stunden | nichts | jeder bezahlte Tarif |
| kostenlos für alle | `"access": "all"` | jeder, dessen Astra Qt aktiv ist, auch die Testphase |

`access` ist das, worum du im Katalog bittest: Wenn der Bot veröffentlicht wird, kopieren wir es auf den Server, genau wie `limits`.

## Verschiedene Werte für verschiedene Tarife

```python
steps = self.plan.choose({"basic": 10, "plus": 25, "pro": 50, "max": 1000})
```

Die Tarife sind `basic`, `plus`, `pro`, `max`. Fehlt einer, wird der nächstniedrigere Tarif genommen. Wenn der Tarif
unbekannt ist oder es noch keinen gibt (ein älteres Astra Qt, ein Testlauf), wird der **niedrigste** der aufgezählten Werte
genommen: Der Bot verspricht nie mehr, als er geben darf.

## Stunden und Stufen

Die Limits stehen in `astra-bot.json`. Wenn der Bot veröffentlicht wird, kopieren wir sie auf den Server; danach lassen sie sich
ohne ein Update des Bots ändern.

```json
"limits": {
  "levels": [{"id": "high", "title": "High"}, {"id": "xhigh", "title": "X-High"}, {"id": "max", "title": "Max"}],
  "plans": {
    "basic": {"hours": 48, "level": "high", "extra_level": "xhigh", "extra_hours": 10},
    "plus":  {"hours": 84, "level": "xhigh", "extra_level": "max", "extra_hours": 10},
    "max":   {"hours": null, "level": "max"}
  }
}
```

| Feld | Bedeutung |
|---|---|
| `levels` | die Stufen von schwach nach stark. Lass es weg, wenn du keine hast, dann brauchst du auch `level` nicht |
| `hours` | Stunden pro Woche auf `level` und darunter, `null` heißt unbegrenzt |
| `extra_level`, `extra_hours` | Stunden auf einer Stufe darüber. Ein eigener Zähler, **zusätzlich zu** `hours` |
| `unit` | `match` (die Stunden laufen nur während eines Matches) oder `time` (die ganze Zeit, die der Bot arbeitet). Ohne das Feld `match` |

Einen Tarif, der nicht in `plans` steht, bekommt der Bot nicht. Die Woche zählt ab dem Beginn des Abos, nichts wird
übertragen.

## Ein Match

```python
from astra_bot import NoHours

def loop(self):
    table = self.find_table()               # das Warten zählt nicht
    with self.play(self.settings["level"]) as game:
        self.play_match(table, game.level)  # die Stufe, die der Tarif gibt
```

- `self.play(level)` bittet den Server um einen Pass und wartet auf die Antwort. Die Stunden laufen bis zum Ende des
  `with`-Blocks.
- `game.level` kann niedriger sein, als der Spieler gebeten hat: Spiel auf dieser Stufe.
- Wenn die Stunden mitten im Match ausgehen, spiel es zu Ende. Das nächste lässt der Server nicht zu.
- Bitte um den Pass, **bevor** du dich an den Tisch setzt: Sonst nimmt der Bot einen Platz ein und kann nicht spielen.

Wenn es kein neues Match mehr geben wird, wirft `self.play()` ein `NoHours`. Du darfst es ignorieren: Der Bot stoppt von selbst und zeigt
dem Spieler den Grund. Wenn vorher noch etwas zu Ende gebracht werden muss:

```python
try:
    game = self.play("max")
except NoHours as stop:
    self.log.info(stop.message)   # ein Text für den Spieler
    self.leave_lobby()
    raise
```

`stop.code`: `no_hours` heißt, die Stunden sind aufgebraucht, `refused` heißt, der Server hat den Zugang geschlossen (zum Beispiel, weil das Abo
abgelaufen ist), `offline` heißt, der Server hat innerhalb einer Minute nicht geantwortet.

## Was übrig ist

`self.plan.left` und `self.plan.extra_left` sind Sekunden der gewöhnlichen Stunden und der Stufe darüber, `None` heißt unbegrenzt.
`self.plan.week_ends` ist, wann neue Stunden kommen, `self.plan.until` ist das Ende des Abos.

## Ausprobieren auf dem eigenen PC

Dafür brauchst du kein Abo, das SDK spielt den Server:

```
astra-bot run --plan basic              wie ein Spieler mit Basic
astra-bot run --plan basic --left 5     5 Minuten sind übrig: schau, wie der Bot stoppt
```

Einen geprüften Build kannst du so nicht starten: Er hört nur auf den Astra-Server.
