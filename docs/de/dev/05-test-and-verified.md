# Test-Bots und geprüfte Bots

| | Test | Geprüft |
|---|---|---|
| Wie er erscheint | „Bots → Meine Bots → + Bot hinzufügen“ | aus dem Astra-Katalog, nach der Prüfung |
| Wer ihn starten darf | nur der, der ihn hinzugefügt hat, auf diesem PC | jeder, der im Katalog Zugang zu dem Bot hat |
| Lizenz | eine Testlizenz, auf deinem PC erstellt, ohne den Astra-Server | vom Astra-Server |
| Geräte gleichzeitig | 1 | so viele, wie die Bedingungen des Bots erlauben |
| Im Programm | das Abzeichen „TEST“, eine Warnung vor dem ersten Start | die Marke „Von Astra geprüft“ |
| Verkäuflich | nein | ja |

## Wie viele Test-Bots

| Tarif | Test-Bots |
|---|---|
| kein Abo | Test-Bots laufen nicht |
| Basic | 1 |
| Plus | 2 |
| Pro | 3 |
| Max | 5 |

Ein Test-Bot hängt an deinem Konto und deinem PC. Auf einem anderen PC musst du ihn erneut hinzufügen, und er belegt dort
einen Platz im Limit. `astra-bot run` prüft den Tarif nicht: Es ist ein Werkzeug für die Entwicklung.

## Die Lizenz im Code

Da ist nichts zu tun: Das SDK nimmt die Lizenz entgegen und prüft sie selbst. Ohne gültige Lizenz stoppt der Bot
mit Exit-Code 2 (`no_licence`). Um dieses Verhalten zu prüfen: `astra-bot run --no-ticket`.

Den geprüften Build bauen wir selbst aus deinen Quellen. Er nimmt nur die Lizenzen des Astra-Servers an, er lässt
sich also nicht als Test-Bot starten, um die Bedingungen des Katalogs zu umgehen.
