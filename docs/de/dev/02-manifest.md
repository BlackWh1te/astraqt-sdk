# Das Manifest astra-bot.json

Eine Datei im Wurzelverzeichnis des Bot-Ordners. Daraus zeigt Astra Qt die Karte des Bots, zeichnet das Formular mit den
Einstellungen, fragt die Berechtigungen ab und startet den Prozess. Prüfen mit `astra-bot check`.

```json
{
  "format": "astra-bot",
  "format_version": 1,
  "id": "nick.coin-farm",
  "name": "Coin Farm",
  "version": "1.2.0",
  "author": { "name": "nick", "contact": "@nick" },
  "description": "Sammelt Münzen im Lauf-Modus.",
  "game": { "title": "Example Game", "packages": ["com.example.game"], "require_foreground": true },
  "entry": { "python": "main.py" },
  "sdk": ">=1.0",
  "permissions": ["app.macros"],
  "screen": { "base_width": 2340, "base_height": 1080, "orientation": "landscape" },
  "modes": [
    { "id": "run", "title": "Lauf", "sub": "Läuft und sammelt Münzen" },
    { "id": "daily", "title": "Tagesaufgaben", "sub": "Holt die Belohnungen ab und geht" }
  ],
  "settings": [
    { "key": "rounds", "type": "int", "label": "Läufe", "default": 10, "min": 1, "max": 500 },
    { "key": "delay", "type": "float", "label": "Pause, s", "default": 0.8, "min": 0.1, "max": 10 },
    { "key": "boost", "type": "bool", "label": "Boost mitnehmen", "default": false },
    { "key": "route", "type": "choice", "label": "Route", "default": "left",
      "options": [{ "value": "left", "label": "Links" }, { "value": "right", "label": "Rechts" }] },
    { "key": "note", "type": "text", "label": "Notiz", "default": "", "max_length": 40 }
  ],
  "status_fields": [ { "key": "coins", "label": "Münzen" }, { "key": "runs", "label": "Läufe" } ],
  "changelog": [
    { "version": "1.2.0", "date": "2026-12-26", "ru": ["Бот сам забирает награды"],
      "en": ["The bot collects rewards by itself"] }
  ]
}
```

## Felder

| Feld | Pflicht | Beschreibung |
|---|---|---|
| `format`, `format_version` | ja | `"astra-bot"` und `1` |
| `id` | ja | 3–64 Zeichen aus `a-z 0-9 . - _`, am besten als `autor.name`. Sie darf sich nie ändern: Katalog, Updates und Lizenzen laufen alle darüber |
| `name` | ja | bis 60 Zeichen |
| `version` | ja | `1.0.0`; jeder neue Build für den Katalog braucht eine neue Version |
| `author` | ja | `{"name", "contact"}` oder ein String |
| `description` | nein | bis 500 Zeichen |
| `game.packages` | nein | die Android-Pakete, in denen der Bot arbeitet |
| `game.require_foreground` | nein | standardmäßig `true`, wenn `packages` gesetzt ist: Astra Qt lässt den Bot nicht tippen, solange eine andere App auf dem Bildschirm ist |
| `entry` | ja | `{"python": "main.py"}`; für den Katalog bauen wir die exe selbst |
| `sdk` | nein | die SDK-Version, mit der der Bot geprüft wurde |
| `permissions` | nein | siehe unten |
| `screen` | nein | die Größe des Screenshots, aus dem die Templates geschnitten wurden, die Ausrichtung und `max_fps` — wie viele Frames pro Sekunde der Bot braucht (1–30, standardmäßig 4). Optional `scale` und `aspect`: [ein Bot für jeden Bildschirm](13-any-screen.md) |
| `icon`, `cover` | nein | die Bilder des Bots: eine PNG-, JPEG- oder WebP-Datei im Bot-Ordner |
| `min_host` | nein | das älteste Astra Qt, auf dem der Bot läuft, zum Beispiel `"1.5.0"`. Astra Qt prüft das ab 1.5.0; 1.4.2 und älter kennen das Feld nicht und starten den Bot |
| `access` | nein | wer den Bot im Katalog bekommt: `"paid"` — nach Tarif (dasselbe wie ohne das Feld), `"all"` — kostenlos für alle, ohne Stunden: [Tarife und Stunden](10-plan-and-hours.md#bezahlt-oder-kostenlos-für-alle) |
| `layout` | nein | das Tasten-Layout für `self.keys` und `self.mouse`, braucht die Berechtigung `app.profile`: [Tasten und Maus](03-api.md) |
| `workspace` | nein | Helden, Warteschlange, Profile, Aktionen, Demo-Bildschirm: [der Arbeitsbereich](11-workspace.md) |
| `i18n` | nein | die Übersetzungen der Beschriftungen: `{"en": {"Герои": "Heroes"}}` |
| `modes` | nein | die Modi des Laufs; der erste ist der Standard; im Code ist das `self.mode` |
| `settings` | nein | bis zu 120 Einstellungen (Astra Qt vor 1.5.0 — 40), das Formular in Astra Qt; im Code ist das `self.settings["key"]` |
| `status_fields` | nein | Beschriftungen für die Felder von `self.status(...)` auf der Karte |
| `changelog` | nein | was sich in jeder Version geändert hat, die neueste zuerst: `{"version", "date", "ru": [...], "en": [...]}`. Optional: [Versionshistorie](06-publishing.md#2-was-sich-geändert-hat-die-versionshistorie) |

## Einstellungen

| `type` | Felder | Im Code |
|---|---|---|
| `bool` | `default` | `True` / `False` |
| `int` | `default`, `min`, `max`, `step` | `int`, immer innerhalb von `min..max` |
| `float` | `default`, `min`, `max`, `step` | `float` |
| `choice` | `options` (`[{value, label}]` oder eine Liste von Werten), `default` | der `value` |
| `text` | `default`, `max_length` (bis 2000) | `str` |

Alle nehmen `key` (lateinische Buchstaben, Ziffern, `_`), `label` (bis 60 Zeichen) und `help` (ein Hinweis, bis
300 Zeichen). Alle nehmen außerdem `group` (die Gruppe im Formular), `unit` (die Einheit), `depends_on` (wann die Einstellung
verfügbar ist), `scopes` (`hero`, `device`), `restart` (ein Neustart ist nötig), `secret` bei `text` und `image` bei den Optionen
von `choice`. Die Details: [WORKSPACE.md](../../en/WORKSPACE.md#settings-the-new-fields).
Das vollständige Schema der Datei für deinen Editor: `docs/astra-bot.schema.json` (`"$schema"` oben im Manifest).

Die Werte kommen schon geprüft an: Das SDK wandelt den Typ um und hält Zahlen im erlaubten Bereich.
Der Nutzer darf die Einstellungen ändern, während der Bot läuft: `self.settings` wird aktualisiert und `on_settings(changed)` aufgerufen.

## Berechtigungen

| Berechtigung | Was sie gibt | Was der Nutzer sieht |
|---|---|---|
| `app.profile` | Tasten und Maus über ein Tasten-Layout (`self.keys`, `self.mouse`, `self.app.press_key`) | die Liste vor dem ersten Start |
| `app.macros` | deine Makros starten | — " — |
| `app.record` | Video aufnehmen und die letzten Sekunden abspielen | — " — |
| `app.ai` | Fragen an die eigene KI des Nutzers zum Frame (noch nicht verfügbar) | dass die Frage von seinem Konto beim Anbieter bezahlt wird |
| `app.ui` | eigene Panels und Debug-Formen im Fenster von Astra Qt ([Panels](09-ui.md)) | — " — |
| `files` | Dateien aus dem Bot-Ordner ans Handy senden | — " — |
| `bridge` | Verbindung zur Brücke in deinem Spiel | — " — |
| `adb` | der Pfad zu adb und die Seriennummer des Geräts: Der Bot steuert das Handy selbst | **eine Warnung** |
| `network` | Zugang zum Internet (erkläre bei der Prüfung, wohin und wofür) | — " — |

Ohne die Berechtigung gibt die Methode einen Fehler `not_permitted` zurück. Nimm nur, was du brauchst: Jede überflüssige
Berechtigung verlangsamt die Prüfung für den Katalog.
