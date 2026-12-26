# Bots für Astra Qt — Entwicklerhandbuch

English: [English version](../../en/dev/README.md)

Astra Qt ist ein Programm, um Handy-Spiele auf dem PC zu spielen, und zugleich ein **Werkzeugkasten für Bot-Entwickler**.
Alles, was das Programm kann (schneller Bildschirmstream, Touch-Eingaben, Tastenprofile, Aufnahme, eigene Panels),
steht deinem Bot über die Engine offen. Du schreibst nur die Logik: wonach auf dem Bildschirm zu suchen ist und worauf zu tippen.

## Wo du anfängst

1. [Schnellstart](01-quickstart.md) — dein erster Bot in 10 Minuten.
2. [Das Manifest astra-bot.json](02-manifest.md) — Name, Einstellungen, Modi, Berechtigungen.
3. [Bot-API](03-api.md) — `self.device`, `vision`, `self.app`, Status, Ereignisse, Stoppen.
4. [Werkzeuge](04-tools.md) — Screenshots, Templates, Aufnahmen, Start ohne Handy, MCP für KI-Modelle.
5. [Test-Bots und geprüfte Bots](05-test-and-verified.md) — Lizenzen, Grenzen der Tarife.
6. [Veröffentlichen](06-publishing.md) — wie der Bot in den Katalog kommt und Geld verdient.
7. [Regeln](07-rules.md) — was erlaubt ist und was nicht.
8. [Fehler der Werkzeuge](08-errors.md) — MCP-Fehlercodes: was sie bedeuten und was zu tun ist.
9. [Bot-Panels](09-ui.md) — dein eigenes Fenster mit Schaltern und einem Log in Astra Qt, dazu Debug-Formen.
10. [Das Abo des Spielers](10-plan-and-hours.md) — Tarif, Stunden und Stufen: was du auf Basic, Plus, Pro und Max gibst.
11. [Der Arbeitsbereich](11-workspace.md) — Helden, Warteschlange, Ziele, Verlauf, zwei Finger, Demo-Bildschirm, ein neuronales Netz in einer `.venv`.
12. [Umstieg auf SDK 1.3.0](12-migration-1.3.md) — vom alten SDK und von deinem eigenen Controller.
13. [Ein Bot für jeden Bildschirm](13-any-screen.md) — `self.screen`: die Koordinaten deines Handys auf dem Bildschirm jedes Spielers.

Wenn du ein eigenes Spiel machst, gibt es [Astra Game Bridge](../../en/GAME_BRIDGE.md): Der Bot bekommt den Zustand der Welt
direkt aus dem Spiel. Das Protokoll für Bots in anderen Sprachen ist [PROTOCOL.md](../../en/PROTOCOL.md) und
[WORKSPACE.md](../../en/WORKSPACE.md).

## Wie es funktioniert

```
 Dein Bot (Python + SDK)  ⇄  Astra Qt (oder astra-bot run)  ⇄  Handy / Emulator
        Logik                Frames, Taps, Lizenz,               Spiel
                             Einstellungen, Log, Status
```

Ein Bot ist ein eigener Prozess. Astra Qt startet ihn, gibt ihm die Frames des Bildschirms und führt die Taps aus, zeigt das
Formular mit den Einstellungen, das Log und den Status und stoppt den Bot, wenn der Knopf gedrückt wird. Der Bot sieht nie deine
Passwörter und deine Astra-Tokens.

## Aktueller Stand

| Teil | Fertig |
|---|---|
| SDK `astra_bot`, CLI `astra-bot`, Start über ADB, Aufnahmen, MCP | ja |
| Die Seite „Bots“ in Astra Qt (Test-Bots und geprüfte Bots) | ja, Astra Qt 1.3.0 und neuer; Bot-Panels — 1.3.1 und neuer; der Arbeitsbereich — 1.5.0 |
| Der Katalog in Astra Qt | ja, Astra Qt 1.4.2 und neuer |
| [Anträge auf der Website](https://astraqt.tech/en/developers/submit) | ja |

Du kannst einen Bot auch ohne Astra Qt entwickeln und prüfen, mit `astra-bot run`: Es verhält sich genau wie
Astra Qt (dasselbe Protokoll, dieselbe Testlizenz, dieselben Prüfungen bei den Taps).
