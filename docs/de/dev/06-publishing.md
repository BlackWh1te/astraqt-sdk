# Veröffentlichen im Katalog

## 1. Vorbereiten

```powershell
astra-bot check --strict        # es darf keine Fehler geben; erklär die Warnungen im Antrag
astra-bot pack                  # dist\<id>-<version>.astrabot
```

Was der Ordner enthalten muss:

- den ganzen Quellcode (eine exe oder eine dll ohne Quellen nehmen wir nicht an — die exe bauen wir selbst);
- `README.md`: was der Bot tut, in welchem Spiel, von welchem Bildschirm aus er gestartet werden soll, was die Einstellungen bedeuten;
- die Templates und jede Datei, die der Bot liest;
- `requirements.txt`, wenn du andere Bibliotheken als numpy, opencv und cryptography brauchst.

## 2. Was sich geändert hat: die Versionshistorie

Das Feld `changelog` in `astra-bot.json`: ein Eintrag pro Version, der neueste zuerst. Das Feld ist
optional: Ohne es läuft, prüft und packt sich der Bot genauso.

```json
"changelog": [
  { "version": "1.2.0", "date": "2026-12-26",
    "ru": ["Бот сам забирает награды", "Меньше промахов на 2400×1080"],
    "en": ["The bot collects rewards by itself", "Fewer misses at 2400×1080"] },
  { "version": "1.1.0", "date": "2026-12-10",
    "ru": ["Новый режим «Ежедневки»"],
    "en": ["New mode: dailies"] }
]
```

Ein Eintrag hält `version` wie im Manifest, `date` als `2026-12-26` (du darfst es weglassen) und die Zeilen pro
Sprache: `ru`, `en`, `de`, `es`, `pt_BR`. Russisch oder Englisch allein genügt: Ein Spieler mit einer anderen Sprache sieht diese.
Bis zu 20 Zeilen, jede bis 300 Zeichen.

Der Spieler liest diese Zeilen, bevor er den Bot aktualisiert, und auf der Karte des Bots unter „Neuigkeiten“.
Wenn du einen `changelog` führst, erinnert dich `astra-bot check` an den Eintrag für die aktuelle Version und
`astra-bot pack` legt ihn in die Karte des Katalogs. Behalte die alten Einträge in der Liste: Ein Spieler, der
eine Weile nicht aktualisiert hat, sieht die Änderungen jeder Version nach seiner eigenen.

Wie du sie schreibst:

- was sich für den Spieler geändert hat, nicht die Namen von Dateien, Funktionen und Bibliotheken;
- eine Zeile pro Änderung, ein kurzer Satz;
- nenn eine Korrektur so, dass klar ist, was nicht mehr im Weg steht.

## 3. Der Antrag auf der Website

Fülle den [Antrag](https://astraqt.tech/en/developers/submit) auf der Website von Astra Qt aus (du brauchst ein Konto). Die Quellen kannst du schicken:

- als Link auf ein öffentliches GitHub-Repository, mit einem Branch oder einem Tag;
- als Link auf ein Archiv in der Cloud: Google Drive, Yandex Disk und andere (Zugang „per Link“), auch bei einem privaten Projekt.

Im Antrag: die Beschreibung für den Katalog, 2–5 Screenshots, die Bedingungen (kostenlos oder bezahlt), ein Kontakt, um dich zu erreichen.

## 4. Die Prüfung

Wir laden die Quellen in eine isolierte Umgebung, starten `astra-bot check --strict`, lesen den Code, prüfen, wie
er auf Geräten läuft, und bauen die exe. Die Antwort kommt auf die
Support-Seite der Website und auch in Telegram, wenn es mit deinem Konto verknüpft ist: was zu ändern ist, dass der Bot
genehmigt ist oder warum er abgelehnt wurde.

## 5. Updates

Eine neue Version heißt: ein neuer Antrag mit derselben `id`, einer größeren `version` und, wenn du magst, einem neuen Eintrag im `changelog`.
Sobald er die Prüfung bestanden hat, bekommt der Spieler das Update von selbst: Automatische Updates sind standardmäßig an.
Er kann es auch von Hand starten, mit dem Knopf „Aktualisieren“ im Katalog oder in der Frage vor einem Start,
wo er sieht, was sich in jeder Version zwischen seiner eigenen und der neuen geändert hat.

## Was die Prüfung beschleunigt

- nur die Berechtigungen, die du wirklich brauchst;
- klarer Code ohne Obfuskation und ohne Nachladen von Code aus dem Internet;
- eine README mit den Schritten zum Start des Bots;
- eine Aufnahme (`astra-bot record`) der Bildschirme, auf denen der Bot arbeitet: Wir lassen ihn dagegen laufen.
