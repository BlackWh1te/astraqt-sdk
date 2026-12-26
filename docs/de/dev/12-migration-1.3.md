# Umstieg auf SDK 1.3.0

## Von SDK 1.2.0

Du musst den Code nicht ändern: Ein Bot ohne das Feld `workspace` arbeitet wie vorher. Prüf diese Punkte.

| Es war | Es ist jetzt |
|---|---|
| `device.touch` antwortete `unsupported` | es funktioniert: 10 Finger auf einem Handy in Astra Qt und auf dem Demo-Bildschirm, 1 über ADB |
| bis zu 40 Einstellungen | bis zu 120; über 40 — setz `"min_host": "1.5.0"` |
| Vorlagen wuchsen mit der langen Seite des Bildschirms | sie wachsen mit der kurzen Seite, wie die Oberfläche des Spiels selbst; wird nichts gefunden, wird auch der alte Weg versucht |
| Taps gingen in `on_stop` | sie gehen weiter, solange der Bot kein `workspace` hat. Mit `workspace` schließt „Stopp“ die Eingabe sofort, und `on_stop` bleibt zum Sichern der Daten |

Das Paket heißt jetzt `astraqt-sdk`; im Code steht weiter `from astra_bot import ...` und der Befehl ist weiter `astra-bot`.
Entferne das alte zuerst: Beide legen ihre Dateien in denselben Ordner, und das alte später zu entfernen, macht das neue kaputt.

```powershell
pip uninstall astra-bot
pip install astraqt-sdk
```

Die Reihenfolge des Umstiegs: das neue SDK → `astra-bot check .` → `workspace` hinzufügen → auf dem
Demo-Bildschirm prüfen → auf einem Handy prüfen. Setz `"min_host": "1.5.0"`, wenn der Bot ohne die neuen Tabs keinen Sinn ergibt.

Astra Qt 1.4.2 und älter kennen weder `workspace` noch `min_host`: Sie starten den Bot. Prüf es also auch im Bot (ein Beispiel für einen Bot mit Warteschlange, `workspace.series`):

```python
def on_start(self):
    if not self.series.available:
        self.log.error("Astra Qt 1.5.0 oder neuer ist nötig")
        self.stop()
```

## Von einem externen Controller (eigenes Fenster oder eine Webseite)

| Im Controller | In Astra Qt |
|---|---|
| eine Webseite mit den Knöpfen „Start“ und „Stopp“ | die Kopfzeile des Arbeitsbereichs, kein Code nötig |
| eine Liste der Charaktere und ihrer Porträts | `workspace.collections`, die Bilder im Paket; der Nutzer darf sie durch eigene ersetzen |
| Zähler für Siege und Niederlagen | wirf sie weg: Mit `self.series` führt das Programm die Rechnung |
| eine Datei mit der Statistik | „Verlauf“ → „Importieren…“: ein JSON mit einer Liste `matches` (`id`, `result`, `hero`, `started_at`); ein erneuter Import erzeugt keine Dubletten |
| Einstellungen in einer eigenen Datei | `settings` mit `group`, `unit`, `depends_on`, `scopes` |
| eine Auswahl der Strategie | `workspace.profiles` + `profiles = {...}` in der Klasse des Bots |
| eigenes ADB und `minitouch` | `self.device.finger()`, die Berechtigung `adb` ist nicht nötig |
| Aufnahme des Bildschirms | der Tab „Aufnahmen“, kein Code nötig |
| Fensteraufnahme oder scrcpy | `self.device.frame()`, `screen.max_fps` bis 30 |
| ein Log in einer Datei | `self.log` |

Was es noch nicht gibt:

- eigene Tabs mit beliebigem Aufbau: nur die Sammlungen, Felder, Bilder und Knöpfe aus dem Schema;
- mehr als 30 Frames pro Sekunde und Frames direkt im Speicher der Grafikkarte;
- den Ton des Spiels, die Zwischenablage, Makros und Fragen an die KI aus dem Bot;
- mehrere Geräte für einen Test-Bot;
- eine Aufnahme, die auf besser als 2 Sekunden genau ist: Wenn eine andere App das Spiel verdeckt und innerhalb von 2 s wieder weggeht, können diese Frames ins Video geraten;
- mehrere Finger über nacktes ADB;
- Arbeiten im Hintergrund, während Astra Qt geschlossen ist.
