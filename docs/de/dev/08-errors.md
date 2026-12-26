# Fehler der Werkzeuge (MCP)

Jeder fehlgeschlagene Aufruf eines Werkzeugs von `astra-bot mcp` antwortet gleich: `isError: true`, und genau dasselbe JSON in
`structuredContent` und im Text.

```json
{
  "code": "edit_not_unique",
  "message": "Dieser Abschnitt kommt in main.py 3-mal vor.",
  "hint": "Nimm einen größeren Abschnitt, damit er der einzige ist, oder übergib replace_all: true.",
  "next": "bot_read"
}
```

- `code` — für das Programm und das KI-Modell, immer in lateinischen Buchstaben;
- `message` — was passiert ist, in einfachen Worten;
- `hint` — was zu tun ist;
- `next` — welches Werkzeug als Nächstes zu rufen ist (leer, wenn ein Mensch über das Weitere entscheidet).

Manchmal stehen daneben noch weitere Felder, zum Beispiel `problems` — die Liste der Probleme des Manifests.

Die Codes kommen aus dem Protokoll des Bots (`docs/en/PROTOCOL.md`) plus die Codes der Werkzeuge selbst. Die Tabelle
im Code ist `sdk/python/astra_bot/mcp_errors.py` (`CODES`).

## Codes des Protokolls

| `code` | Was er bedeutet | Was zu tun ist | `next` |
|---|---|---|---|
| `bad_params` | die Parameter des Aufrufs stimmen nicht | prüf die Namen und die Werte: Koordinaten sind Anteile 0..1, eine Region ist `[x, y, w, h]`, die Zeit ist in ms | `docs_read` |
| `unknown_method` | so ein Werkzeug gibt es nicht | nimm den Namen aus der Liste der Werkzeuge | — |
| `unsupported` | diese Eingabe kann das nicht | mach dasselbe mit einem anderen Werkzeug oder von Hand in Astra Qt | `astra_status` |
| `not_permitted` | für die Aktion fehlt die Berechtigung | füge die Berechtigung in `astra-bot.json` hinzu, ein Mensch bestätigt sie in Astra Qt | `bot_read` |
| `paused` | das Handy ist in den Händen des Menschen | warte und versuch es noch einmal | `astra_status` |
| `not_foreground` | das Spiel des Bots ist nicht auf dem Bildschirm | öffne das Spiel auf dem Handy | `phone_screenshot` |
| `rate_limited` | zu viele Aktionen hintereinander | mach eine Pause, ruf es seltener auf | — |
| `device_lost` | das Handy wurde getrennt | prüf das Kabel und das USB-Debugging | `astra_status` |
| `timeout` | das Gerät (oder Astra Qt) hat nicht rechtzeitig geantwortet | wiederhol den Aufruf | `astra_status` |
| `internal` | ein Fehler innerhalb von Astra | wiederhol es; wenn es immer wieder passiert, zeig den Text dem Besitzer | — |

## Codes der Werkzeuge

| `code` | Was er bedeutet | Was zu tun ist | `next` |
|---|---|---|---|
| `needs_plan` | ein anderer Astra-Tarif ist nötig: das MCP von Astra Qt braucht ein Basic-Abo, Taps auf dem Handy durch die KI brauchen Pro | den Tarif wechselt ein Mensch, nicht die KI; ohne Pro lass den Bot das Handy steuern (`bot_start`) | `astra_status` |
| `needs_consent` | ein Mensch muss es im Fenster von Astra Qt erlauben | bitte den Menschen, „Erlauben“ zu drücken, und versuch es noch einmal | `astra_status` |
| `phone_busy` | das Handy wird schon von Astra Qt oder von einem Bot gesteuert | arbeite über Astra Qt; einen Bot kannst du mit `bot_stop` stoppen | `astra_status` |
| `no_python` | für den Bot wurde kein passendes Python gefunden | Python 3.10+ ist nötig; in Astra Qt ist eines eingebaut | `astra_status` |
| `sdk_missing` | dieses Python hat die Bibliothek `astra_bot` nicht | `pip install astraqt-sdk`, oder starte ihn aus Astra Qt | `astra_status` |
| `bot_not_found` | es gibt keinen Bot mit dieser `id` | nimm die `id` aus der Liste der Bots | `bot_list` |
| `bad_manifest` | `astra-bot.json` hat Fehler | behebe die Probleme aus dem Feld `problems` | `bot_read` |
| `limit_reached` | der Tarif hat keine Plätze für Test-Bots mehr frei | stopp oder entferne einen anderen Bot in Astra Qt | `bot_list` |
| `not_running` | der Bot läuft nicht | starte ihn mit `bot_start` | `bot_start` |
| `no_device` | das Handy ist nicht angeschlossen | schließ ein Handy mit USB-Debugging an, oder starte Astra Qt | `astra_status` |
| `no_screenshot` | es gibt noch keinen Screenshot | nimm einen Screenshot | `phone_screenshot` |
| `file_not_allowed` | diese Datei darf nicht angefasst werden | nur Dateien im Bot-Ordner: `.py .json .md .txt .toml .yaml .yml .ini .cfg`, bis 256 KB | `bot_files` |
| `edit_not_found` | so einen Textabschnitt gibt es in der Datei nicht | lies die Datei und kopier den Abschnitt Wort für Wort, mit der Einrückung | `bot_read` |
| `edit_not_unique` | der Abschnitt kommt mehrmals vor | nimm einen größeren Abschnitt, oder `replace_all: true` | `bot_read` |

## Häufige Fälle

| Was du siehst | Warum | Was zu tun ist |
|---|---|---|
| `bot_logs` zeigt `ModuleNotFoundError: cv2` | der Bot hat sein eigenes Python ohne OpenCV | `pip install astraqt-sdk` in seine `.venv`, oder starte ihn aus Astra Qt (das eingebaute Python) |
| `phone_tap` antwortet `bad_params` wegen der Anteile | die Koordinate enthält Pixel statt Anteile | Anteile 0..1 oder `"units": "px"` |
| `phone_text` antwortet `phone_busy`, während Astra Qt läuft | Text lässt sich nicht über ADB an ein Handy schicken, das in Astra Qt offen ist (es zerstört die Berührungen) | tipp den Text in Astra Qt von Hand |
| `cv_find` hat nichts gefunden und der Score ist 0.7 | das Template wurde aus einem Frame anderer Größe geschnitten | prüf `screen.base_width/base_height`, oder schneide das Template mit `cv_crop` neu |
| `bot_start` antwortet `needs_consent` | den ersten Start eines Test-Bots bestätigt ein Mensch | drück in Astra Qt auf „Erlauben“ |
