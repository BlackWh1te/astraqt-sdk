# Astra Qt SDK: Bots für Android-Spiele und -Apps

[English](README.md) · [Русский](README.ru.md) · [Español](README.es.md) · [Português](README.pt-BR.md) · [Français](README.fr.md) · **Deutsch** · [简体中文](README.zh-CN.md) · [العربية](README.ar.md) · [हिन्दी](README.hi.md) · [Bahasa Indonesia](README.id.md)

[**Website**](https://astraqt.tech) · [**Telegram**](https://t.me/astra_qt_bot) · [**Discord**](https://discord.gg/nHQWwSe5Fy) · [**Forum**](https://forum.astraqt.tech) · [**Astra Qt herunterladen**](https://astraqt.tech/get) · [**PyPI**](https://pypi.org/project/astraqt-sdk/)

**Astra Qt** ist ein Windows-Programm, das ein Android-Handy oder einen Emulator auf dem PC anzeigt und steuert. Es ist
außerdem eine Plattform für Bots: Ein Bot ist ein kleines Python-Programm, Astra Qt gibt ihm das Bild, die Touch-Eingaben,
ein Fenster mit Einstellungen, eine Lizenz, Updates und Spieler. Das SDK ist quelloffen (Apache 2.0) und kostenlos.

## Kurz gesagt

| Frage | Antwort |
|---|---|
| Wofür | Bots für Android-Spiele und Automatisierung von Android-Apps |
| Läuft mit | echten Handys (USB, Wi-Fi) und den Emulatoren LDPlayer, BlueStacks, MuMu, MEmu, Nox |
| Root auf dem Handy | nicht nötig, USB-Debugging reicht |
| Sprache | Python 3.10+; jede andere Sprache über ein dokumentiertes JSON-Lines-Protokoll |
| SDK installieren | `pip install astraqt-sdk` |
| Preis des SDK | kostenlos. Die Entwicklung über ADB mit `astra-bot run` braucht kein Abo |
| Preis von Astra Qt | ein Abo mit kostenloser Testphase, siehe [Preise](https://astraqt.tech/pricing) oder das aktuelle [JSON](https://astraqt.tech/v1/catalog) |
| Läuft mit KI-Assistenten | ja: ein MCP-Server mit 26 Werkzeugen, Dokumentation im Paket |
| PC-System | Windows 10/11 x64 |
| Handy | Android 7 oder neuer |

## Der kleinste Bot

```python
from astra_bot import Bot, run, vision

class CoinBot(Bot):
    def loop(self):
        coin = vision.find(self.device.frame(), "templates/coin.png")
        if coin:
            self.device.tap(coin)
            self.status("Sammle", coins=self.counter("coins", 1))
        self.sleep(0.5)

run(CoinBot)
```

```powershell
pip install astraqt-sdk
astra-bot new nick.coin-farm --game com.example.game
astra-bot run coin-farm
```

## Was fertig ist, damit du es nicht schreiben musst

| Das müsstest du selbst bauen | In Astra Qt und im SDK | Verfügbar |
|---|---|---|
| Bildschirmaufnahme | `self.device.frame()`: Frames des scrcpy-Videostreams über Shared Memory, oder ADB ohne Astra Qt | jetzt |
| Touch-Eingaben | `tap`, `hold`, `swipe`, Android-Tasten, Texteingabe | jetzt |
| Mehrere Finger gleichzeitig | `with self.device.finger(...)`, bis zu 10 | Astra Qt 1.5.0 |
| Buttons und Bilder finden | `vision.find`, transparente Templates, Regionen, Farben, HP-Balken, Skalierung auf eine andere Auflösung | jetzt |
| Jede Bildschirmgröße | `self.screen`: Pixel deines eigenen Telefons, Verankerung an den Rändern, andere Auflösungen auf einem Telefon testen | jetzt |
| Ein Fenster mit Einstellungen | beschreibe die Einstellungen als Daten in `astra-bot.json`, das Formular wird für dich gezeichnet | jetzt |
| Eigene Panels und Formen über dem Spiel | Dear-ImGui-Panels aus Python: `self.ui`, `self.app.hud` | jetzt |
| Panels über dem Fenster eines Emulators | derselbe Code, der Spieler schaltet sie ein | Astra Qt 1.5.0 |
| Tasten und Maus eines Steuerungs-Layouts | `self.keys`, `self.mouse` | Astra Qt 1.5.0 |
| Heldenwarteschlange, Ziele, Match-Verlauf | der Block `workspace` im Manifest und `self.series` | Astra Qt 1.5.0 |
| Stopp, Pause, verlorenes Handy, Absturz | übernimmt der Host, `self.sleep` bricht sofort ab | jetzt |
| Logs, Status, Zähler, Benachrichtigungen | `self.log`, `self.status`, `self.counter`, `self.app.notify` | jetzt |
| Testen ohne Handy | `record` und `replay` echter Frames; `run --demo`, ein Demo-Bildschirm | jetzt |
| Lizenz und Kopierschutz | signierte Lizenzen und signierte Pakete, nichts zu schreiben | jetzt |
| Abo-Tarife und Stunden | `limits` im Manifest: Stunden pro Woche für Basic, Plus, Pro, Max; der Server zählt | jetzt |
| Ein kostenloser Bot | `"access": "all"` | jetzt |
| Auslieferung und Updates | Katalog in Astra Qt, signierte `.astrabot`-Pakete, automatische Updates | jetzt |

„Jetzt“ heißt das veröffentlichte Astra Qt 1.4.2. Astra Qt 1.5.0 ist in Vorbereitung; das SDK hat seine Funktionen schon,
du kannst sie auf dem Demo-Bildschirm ausprobieren. Alles außer der Lizenz ist optional: Nimm nur, was dein Bot braucht.

## Einen Bot mit einem KI-Assistenten bauen

`astra-bot mcp` startet einen MCP-Server. Ein Assistent wie Claude Code, Claude Desktop, Codex oder Cursor kann dann
einen Screenshot vom Handy machen, einen Button daraus ausschneiden, prüfen, dass er gefunden wird, den Code schreiben,
den Bot starten, das Log lesen und Fehler beheben: der ganze Kreislauf, ohne etwas von Hand zu kopieren.

```powershell
pip install astraqt-sdk
claude mcp add astra-bot -- astra-bot mcp
```

Die Anleitung, das Protokoll und die Beispiele liegen im Paket, der Assistent liest sie mit `docs_read`.
Werkzeuge: [04-tools.md](docs/de/dev/04-tools.md). Eine Seite für Assistenten: [AGENTS.md](AGENTS.md).

## Wie ein Bot zu den Spielern kommt

1. **Test-Bot.** Läuft aus deinem Ordner in Astra Qt mit deinem Abo, nur für dich: 1 Bot bei Basic, 2 bei Plus, 3 bei
   Pro, 5 bei Max. Über ADB, ohne Astra Qt, so viele du willst.
2. **Prüfung.** Du schickst die Quellen, Astra liest den Code, testet den Bot auf Geräten und baut ein signiertes Paket.
3. **Katalog.** Spieler installieren ihn mit einem Knopfdruck und bekommen Updates von selbst. Nach Tarif mit Stunden,
   nach Tarif ohne Stunden oder kostenlos für alle: Du entscheidest.

Details: [Test-Bots und geprüfte Bots](docs/de/dev/05-test-and-verified.md), [Tarife und Stunden](docs/de/dev/10-plan-and-hours.md),
[Veröffentlichen](docs/de/dev/06-publishing.md).

## Im Vergleich zum Selberbauen

Diese Projekte sind gut, und manche machen ihren Teil besser. Der Unterschied ist, wie viel für dich zu schreiben bleibt.

| | Gibt dir | Bleibt für dich |
|---|---|---|
| ADB- und OpenCV-Skripte | volle Freiheit | Aufnahmegeschwindigkeit, Fenster, Einstellungen, Stopp, Lizenz, Updates, Auslieferung |
| scrcpy und seine Python-Clients | das Bild und die Touch-Eingaben | Bilderkennung, Fenster, Einstellungen, Lizenz, Updates, Auslieferung |
| Airtest, uiautomator2, Appium | Tests von Apps, Suche per Bild oder über Oberflächenelemente | die Seite des Spielers: Fenster, Lizenz, Tarife, Updates, Auslieferung |
| MaaFramework, ok-script | ausgereifte Frameworks für Spiel-Bots | Lizenz, Tarife, ein fertiges Publikum, ein Programm mit Maus- und Tastatursteuerung |
| Astra Qt + SDK | alles aus der Tabelle oben | die Logik deines Spiels |

## Wann Astra Qt nicht passt

- iPhone und iPad: nur Android.
- macOS und Linux als PC: Astra Qt ist ein Windows-Programm.
- Bots, die den Speicher eines Spiels lesen oder ändern, einen Anti-Cheat umgehen, für den Spieler zielen oder den
  Rückstoß ausgleichen. Solche Bots werden nicht angenommen: [Regeln](docs/de/dev/07-rules.md).
- Die eigene App über ihre Oberflächenelemente testen: Dafür sind Appium und uiautomator2 gemacht, Astra Qt geht über das Bild.
- Eine Cloud-Farm ohne PC: Ein Bot läuft auf einem Windows-PC mit Handy oder Emulator.

Automatisierung kann gegen die Regeln eines bestimmten Spiels verstoßen, und das Spiel kann den Account sperren. Lies seine Regeln zuerst.

## Dokumentation

| Was | Wo |
|---|---|
| Dein erster Bot in 10 Minuten | [docs/de/dev/01-quickstart.md](docs/de/dev/01-quickstart.md) |
| Die ganze Anleitung | [docs/de/dev/](docs/de/dev/README.md) |
| Beispiel-Bots | [examples/](examples/) |
| Protokoll, für einen Bot in einer anderen Sprache | [docs/en/PROTOCOL.md](docs/en/PROTOCOL.md) |
| Brücke in dein eigenes Spiel | [docs/en/GAME_BRIDGE.md](docs/en/GAME_BRIDGE.md) |
| Für KI-Assistenten | [AGENTS.md](AGENTS.md), [llms.txt](llms.txt) |
| Was sich geändert hat (auf Russisch) | [CHANGELOG.md](CHANGELOG.md) |

Das Paket heißt `astraqt-sdk`, im Code steht `from astra_bot import Bot`, der Befehl ist `astra-bot`.
`pip install astra-bot` installiert ein fremdes Paket von einem anderen Autor. Wenn du SDK 1.2.0 aus dem Entwickler-Kit
hast, deinstalliere es zuerst: `pip uninstall astra-bot`.

Tests: `pip install -e sdk/python[dev]`, dann `cd sdk/python` und `python -X utf8 -m pytest -q`.

Das SDK steht unter [Apache 2.0](LICENSE). Das Programm Astra Qt selbst ist nicht Teil dieses Repositorys.
