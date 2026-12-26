# Der Arbeitsbereich: Helden, Warteschlange, Verlauf, Aufnahmen

Du brauchst **Astra Qt 1.5.0** und **SDK 1.3.0**. Du beschreibst den Bot mit Daten in `astra-bot.json`, und der Nutzer steuert ihn
in Astra Qt: Ein Bot hat kein eigenes Fenster, keine Webseite und keinen eigenen Server. Die genauen Regeln des Protokolls stehen in
[WORKSPACE.md](../../en/WORKSPACE.md), und ein fertiges Beispiel ist `examples/workspace-demo`.

## Was der Nutzer bekommt

| Tab | Woher er kommt |
|---|---|
| Übersicht | hat jeder: der Fortschritt, die Frames, die Latenz, die Vorschau mit deinen Bereichen, die Felder aus `status_fields` |
| Helden (oder dein eigener Name dafür) | `workspace.collections` + `self.collections[...].update()` |
| Warteschlange | `workspace.series` + `self.series` |
| Einstellungen | `settings`, hat jeder |
| Bilder | `icon`, `cover`, die Bilder der Helden und der Modi; der Nutzer darf jedes davon ersetzen |
| Verlauf | die Sitzungen hat jeder, die Matches kommen aus `self.series` |
| Protokoll, Aufnahmen | hat jeder, kein Code nötig |

## Der kürzeste Bot mit einer Warteschlange

```python
from astra_bot import Bot, run

class Arena(Bot):
    def loop(self):
        job = self.series.next()              # wartet bei Pause; None — das Ziel ist erreicht oder die Warteschlange ist leer
        if job is None:
            return False
        self.open_hero(job.hero)              # dein Code: wähl job.hero und den Modus job.mode
        self.find_match()                     # die Suche; sie wurde abgebrochen — kehr einfach zurück, das Match hat nicht begonnen
        with self.series.match(job, id=self.read_match_id()) as match:
            while (result := self.see_result()) is None:
                self.play_step(job)
            match.result(result, trophies=self.see_trophies())

if __name__ == "__main__":
    run(Arena)
```

```json
"workspace": {
  "version": 1,
  "collections": [ { "id": "heroes", "title": "Helden", "singular": "held", "source": "data/heroes.json",
    "fields": [ { "key": "level", "label": "Level", "type": "int", "role": "level" },
                { "key": "trophies", "label": "Trophäen", "type": "int", "role": "trophies" } ] } ],
  "series": { "collection": "heroes", "goals": ["matches", "wins", "trophies", "time"] }
}
```

## Das Programm zählt die Matches

- `self.series.next()` — „wer als Nächstes spielt“. Es prüft das Ziel, die Warteschlange, die Pause nach dem Match und die Durchsicht.
- `with self.series.match(job, id=...)` — der Anfang und das Ende eines Matches. Die `id` muss für jedes Match eine eigene sein: die
  Nummer des Kampfes aus dem Spiel, oder `lauf-nummer`. Ohne `id` denkt sich das SDK eine aus, aber dann lässt sich genau dieses Match
  nach einem Absturz des Bots nicht fortsetzen.
- `match.result("win" | "loss" | "draw" | "unknown", trophies=8)`. Der Ergebnisbildschirm ist viele Frames lang zu sehen: Schick es so oft,
  wie du magst, es zählt einmal. Nicht erkannt — sag ehrlich `"unknown"`: Die Serie stoppt, und der Nutzer setzt den Ausgang selbst.
- `match.result(...)` und `report(...)` geben die Antwort des Programms zurück: `counted`, `duplicate`, `conflict` (ein anderer Ausgang ist schon
  eingetragen), `goal_reached`, `hold`, `progress`.
- `match.cancel("device_lost")` — das Match ist geplatzt und zählt nicht. Wenn du das `with` über einen Fehler oder über „Stopp“ verlässt, bricht das SDK es von selbst ab.
- Das `with` ohne Ergebnis und ohne cancel zu verlassen, ist dasselbe wie `"unknown"`.
- `self.series.report(id, result)` — ein Ergebnis später schicken, zum Beispiel für ein Match, das im vorigen Lauf unterbrochen wurde
  (`self.series.open_match`).

## Helden

```python
self.collections["heroes"].update({"ember": {"level": 9, "trophies": 512}}, source="screen")
```

Schick nur, was du abgelesen hast. Ein Feld, über das nichts bekannt ist, zeigt das Programm als Strich und nicht als Null. Die Zahl der Matches
und die Siegquote rechnet das Programm aus dem Verlauf aus.

## Profile für das Verhalten

```python
class Arena(Bot):
    profiles = {"calm": CalmStyle, "bold": BoldStyle}   # gewöhnliche Klassen des Bots
    def play_step(self, job):
        self.behaviour().step(self)                     # das für dieses Match gewählte Profilobjekt
```

Das Objekt wird einmal pro Lauf erzeugt: `CalmStyle()`, oder `CalmStyle(bot)`, wenn der Konstruktor den Bot braucht. Im Manifest
trägt `workspace.profiles` dieselben `id`s. Das Programm übergibt nur die `id`: Damit lässt sich kein fremder Code laden
oder ausführen.

## Bereiche der Erkennung und Aktionen

```python
self.regions([{"label": "Ball", "x": .41, "y": .30, "w": .05, "h": .08, "score": .93}])   # in „Übersicht“ zu sehen

def on_action(self, action):                 # ein Knopf aus workspace.actions
    if action.id == "scan_heroes":
        return f"Helden gelesen: {self.scan()}"   # der Nutzer sieht diesen Text
```

Die Rahmen verschwinden nach 1,5 s von selbst (`ttl_ms`). `regions()` gibt `False` zurück, wenn dieser Satz übersprungen wurde: zu viele pro Sekunde.

## Zwei Finger gleichzeitig

```python
with self.device.finger(0, (0.2, 0.75)) as move, self.device.finger(1, (0.85, 0.75)) as aim:
    move.move((0.25, 0.70))
    aim.move((0.80, 0.60))
```

Das `with` zu verlassen, löst den Finger auch bei einem Fehler, und bei einer Pause, bei „Stopp“ und wenn das Gerät verloren geht, macht das Programm es
selbst. Eine Pause mittendrin: Das SDK wartet und setzt den Finger beim nächsten `move` wieder auf. Du brauchst ein Handy oder einen Emulator,
der in Astra Qt geöffnet ist, oder den Demo-Bildschirm; über nacktes ADB funktioniert nur ein Finger. Bewegungen: bis zu 120 pro Sekunde für alle zusammen.

Wenn eine andere App das Spiel verdeckt (ein Anruf, eine Benachrichtigung), wartet das SDK auf seine Rückkehr und drückt nichts.

Frames und Finger dürfen in verschiedenen Threads leben: Ein langsamer Frame hält die Berührungen nicht auf.

## Mehr als vier Frames pro Sekunde

`"screen": { "max_fps": 15 }` im Manifest, bis zu 30. Bitte um so viele, wie du verarbeiten kannst. Die echte Rate und die Latenz
stehen in „Übersicht“. Auf einem stehenden Bildschirm schickt das Handy keine neuen Frames: Der letzte Frame kommt 150–500 ms später an.

## Ohne Handy: der Demo-Bildschirm

Wähl das Gerät „Demo-Bildschirm“ oder starte `astra-bot run . --demo --goal matches:10`. Mit einem eigenen Szenario
(`workspace.demo`) ist es ein einfaches Spiel: Bildschirme, Knöpfe, Sticks, Ausgänge von Matches. Prüf daran alles, was sich live schwer
einfangen lässt: `"results": ["win", "unknown", "lost", "cancel"]`, die Knöpfe „Spiel minimieren“ und „Trennen“, die Größen 1600×900, 1600×896, 1920×1080.

## Ein neuronales Netz in einer eigenen .venv

Astra Qt startet den Bot aus der `.venv` in seinem Ordner, wenn es eine gibt. Das eingebaute Python (3.12, numpy, OpenCV, das SDK) ist dann nicht beteiligt.

```powershell
py -3.12 -m venv .venv
.venv\Scripts\python -m pip install astraqt-sdk onnxruntime-directml
```

| Python | onnxruntime-directml |
|---|---|
| 3.11, 3.12, 3.13, 3.14 | 1.24.4 |
| 3.10 | 1.23.0 |

- Installier **nur ein** Paket: `onnxruntime-directml` und `onnxruntime` überschreiben einander. Die CPU ist in beiden drin.
- `import onnxruntime` vor `numpy`, `cv2` und `astra_bot`: Die Bibliothek sucht ihre eigene `DirectML.dll` neben sich.
- DirectML braucht `enable_mem_pattern = False` und den sequentiellen Modus.
- Der Fallback ist derselbe Code mit einem anderen Provider:

```python
import onnxruntime as ort

def session(path):
    options = ort.SessionOptions()
    options.enable_mem_pattern = False
    options.execution_mode = ort.ExecutionMode.ORT_SEQUENTIAL
    for providers in (["DmlExecutionProvider", "CPUExecutionProvider"], ["CPUExecutionProvider"]):
        try:
            return ort.InferenceSession(path, options, providers=providers)
        except Exception:                      # keine Grafikkarte mit DirectX 12, oder der Speicher ist belegt
            continue
    raise RuntimeError("das Modell ist weder auf der Grafikkarte noch auf dem Prozessor geladen")
```

Lade das Modell in `on_start`: Der Bot hat 20 Sekunden bis `ready`, also nicht auf Modulebene. Eine `.venv` taugt nicht für den
Katalog: Geprüfte Bots laufen auf dem eingebauten Python, stimm die Bibliotheken also vorher mit uns ab.

## Wo die Daten liegen

- `self.data_dir` — der Ordner des Bots, schreib hinein, was du willst.
- Der Verlauf, die Warteschlange, die ersetzten Bilder, das Protokoll und die Liste der Aufnahmen gehören dem Programm und liegen getrennt; der Bot
  sieht sie nicht. Ein Update des Bots fasst sie nicht an. Nichts davon wird irgendwohin geschickt.
- `secret`-Werte werden verschlüsselt gespeichert, und das Protokoll zeigt statt ihrer `•••`.
