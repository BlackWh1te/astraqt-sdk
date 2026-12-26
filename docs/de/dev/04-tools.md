# Werkzeuge für Entwickler

Alles ist ein Befehl von `astra-bot`. Wähl das Gerät mit `--device <serial>`, wenn mehr als eines angeschlossen ist.

| Befehl | Wofür |
|---|---|
| `astra-bot devices` | die Liste der Handys und Emulatoren |
| `astra-bot shot [-o file.png]` | ein Screenshot für Templates |
| `astra-bot crop <screenshot> X Y W H -o templates/name.png` | ein Template schneiden; warnt dich, wenn es nach mehreren Stellen aussieht |
| `astra-bot record --seconds 30 --fps 2` | Frames nach `recordings/<zeit>` aufnehmen |
| `astra-bot replay recordings/<ordner> <bot>` | den Bot gegen eine Aufnahme laufen lassen, ohne Handy |
| `astra-bot run <bot> [--mode m] [--set k=v] [-v]` | ihn auf dem Gerät starten |
| `astra-bot run <bot> --screen 1080x2400` | ihn (oder `shot`) mit einem Bildschirm anderer Größe auf deinem Handy starten; `astra-bot screen reset` setzt den Bildschirm nach einer Pause zurück |
| `astra-bot screens <screenshots> <bot>` | welche Templates auf Screenshots von verschiedenen Handys gefunden werden ([Bildschirme](13-any-screen.md)) |
| `astra-bot run <bot> --no-ticket` | prüfen, dass der Bot ohne Lizenz von selbst stoppt |
| `astra-bot bench` | die Geschwindigkeit der Screenshots |
| `astra-bot check [--strict]` | das Manifest; mit `--strict` die Code-Prüfungen für den Katalog |
| `astra-bot pack` | die `.astrabot` für einen Antrag bauen |
| `astra-bot mcp [--bot ordner]` | der MCP-Server für KI-Modelle |
| `astra-bot info` | Version, adb, der Testschlüssel |

## Aufnahmen und der Start ohne Handy

Eine Aufnahme ist ein Ordner mit PNG-Frames und `frames.jsonl`. `replay` gibt dem Bot einen Frame nach dem anderen und
schreibt die Taps neben die Frames in `actions-<zeit>.jsonl` (welche Aktion, auf welchem Frame). Das macht es leicht:

- die Bilderkennung auf immer demselben Satz Bildschirme zu debuggen;
- zu prüfen, dass eine Änderung den Bot nicht kaputt gemacht hat (vergleich `actions-*.jsonl` vorher und nachher);
- ohne Handy in der Hand zu arbeiten.

`--loop` spielt die Aufnahme immer wieder ab. Wenn die Frames ausgehen, stoppt der Bot normal (`replay_end`).

## MCP

MCP lässt ein KI-Modell (Claude Desktop, Claude Code, Codex, Cursor und andere) am Handy und am Bot
zusammen mit dir arbeiten: auf den Bildschirm schauen, Templates schneiden, den Code des Bots schreiben und reparieren, ihn starten und das Log lesen.

```powershell
claude mcp add astra-bot -- astra-bot mcp --bot D:\bots\coin-farm
```

Claude Desktop und andere stdio-Clients: der Befehl `astra-bot mcp` ohne Argumente. Wenn **Astra Qt läuft**,
findet der Server es von selbst (die Datei `%LOCALAPPDATA%\AstraQt\mcp.json`) und arbeitet darüber:
schnelle Frames, das Handy dieser Sitzung, seine Lizenz und seine Bestätigungsfenster. Wenn nicht — über ADB,
wie bisher. Solange die Verbindung zu Astra Qt steht, schickt das SDK kein `adb input` an dessen Handy (doppelte Eingabe
zerstört die Berührungen).

### Werkzeuge

| Gruppe | Werkzeuge | Was sie tun |
|---|---|---|
| Allgemein | `astra_status` | Python, Bibliotheken, adb, Handys, Astra Qt, der Bot-Ordner, der laufende Bot, ein Hinweis |
| | `docs_read(topic)` | ein Dokument des Handbuchs: quickstart, manifest, api, tools, rules, errors, protocol, … |
| Handy | `phone_screenshot` | ein Screenshot (JPEG 1024 px + die volle Framegröße im Text) |
| | `phone_tap`, `phone_swipe`, `phone_key`, `phone_text` | Taps, Wischen, Systemtasten, Text eingeben |
| Bilderkennung | `cv_crop` | ein Template schneiden, prüfen, dass es eindeutig ist, die Grundgröße des Frames notieren |
| | `cv_find` | ein Template finden: die Treffer, der beste Score, ein Bild mit Rahmen |
| | `cv_color` | die Farbe eines Punktes (B, G, R und hex) |
| Projekt | `bot_create`, `bot_add`, `bot_list` | einen Bot im Bot-Ordner anlegen, einen Ordner hinzufügen, die Bots auflisten |
| | `bot_files`, `bot_read`, `bot_write`, `bot_edit`, `bot_undo` | die Dateien des Bots (die Historie der Änderungen liegt in `.astra-history/`) |
| | `bot_check` | das Manifest und der Code |
| Start | `bot_start`, `bot_stop`, `bot_reload` | starten, stoppen, nach einer Änderung neu starten |
| | `bot_status`, `bot_logs`, `bot_frame` | der Zustand (mit dem Ende von stderr nach einem Absturz), das Log ab dem Cursor `since`, der Frame des Bots |
| | `bot_settings` | ohne `values` — die Werte und das Schema, mit `values` — sie ändern (der Rest bleibt) |

Die alten Namen `screenshot`, `tap`, `swipe`, `key`, `crop_template`, `find_template`, `devices` funktionieren weiter als
Aliase der neuen.

### Regeln für die Aufrufe

- **Koordinaten sind Anteile 0..1** der Breite und Höhe des Bildschirms (die Mitte ist `0.5, 0.5`); die ganzen
  Zahlen `0` und `1` sind auch Anteile. Pixel nur mit `"units": "px"`. Regionen sind `[x, y, w, h]` in Anteilen.
- **Ein Bot wird über seine `id`** aus dem Manifest benannt; der Ordner wird nur in `bot_create` und `bot_add` gebraucht.
- **Fehler** kommen als `{code, message, hint, next}` an — siehe [08-errors.md](08-errors.md).
- Die Dateien des Bots lassen sich nur in seinem eigenen Ordner bearbeiten und nur mit den Endungen
  `.py .json .md .txt .toml .yaml .yml .ini .cfg`, bis 256 KB; vor jedem Schreiben geht die vorige Version
  nach `.astra-history/` (`bot_undo` holt sie zurück).

Die Reihenfolge der Arbeit, die der Server dem Modell von selbst vorschlägt (`instructions`, die Prompts `new_bot` und `fix_bot`):

```
astra_status → bot_create → phone_screenshot → cv_crop → cv_find → bot_write/bot_edit
             → bot_start  → bot_logs(since)  → bot_edit → bot_reload
```

Die Dokumentation und die Beispiele leben im Server selbst: die Ressourcen `astra://docs/<topic>` und
`astra://examples/<name>/<file>` (und derselbe Text über `docs_read`).
Das englische Handbuch ist auch dabei: `docs_read(topic, lang="en")` oder die Ressourcen `astra://docs/en/<topic>`
(die Prompts `new_bot` und `fix_bot` nehmen dasselbe `lang`).

Eine Beispielaufgabe für das Modell: „Mach einen Bot, der die Tagesbelohnung abholt: Nimm einen Screenshot, schneide den Button aus,
schreib main.py fertig, starte ihn und prüfe das Log.“

In Astra Qt werden dieselben Werkzeuge in seinem eigenen MCP-Server leben (Einstellungen → MCP); die Sätze unterscheiden sich noch.

## Das ausführliche Log

`astra-bot run -v` zeigt `print()` und alles, was der Bot nach stderr schreibt. Die Variable `ASTRA_BOT_DEBUG=1`
schaltet die Stufe `debug` von `self.log` ein.
