# Publishing in the catalogue

## 1. Getting ready

```powershell
astra-bot check --strict        # there must be no errors; explain the warnings in the application
astra-bot pack                  # dist\<id>-<version>.astrabot
```

What the folder must contain:

- the whole source code (we do not accept an exe or a dll without sources — we build the exe ourselves);
- `README.md`: what the bot does, in which game, from which screen it should be started, what the settings mean;
- the templates and every file the bot reads;
- `requirements.txt`, if you need libraries other than numpy, opencv and cryptography.

## 2. What changed: version history

The `changelog` field of `astra-bot.json`: one entry per version, the newest one first. The field is
optional: without it the bot runs, is checked and is packed just the same.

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

An entry holds `version` as in the manifest, `date` as `2026-12-26` (you may leave it out) and the lines per
language: `ru`, `en`, `de`, `es`, `pt_BR`. Russian or English alone is enough: a player with another language sees that one.
Up to 20 lines, each up to 300 characters.

The player reads these lines before he updates the bot, and on the bot card, under "What's new".
If you keep a `changelog`, `astra-bot check` reminds you of the entry for the current version and
`astra-bot pack` puts it into the card of the catalogue. Keep the old entries in the list: a player who
has not updated for a while sees the changes of every version after his own.

How to write them:

- what changed for the player, not the names of files, functions and libraries;
- one line per change, a short phrase;
- name a fix so that it is clear what stopped getting in the way.

## 3. The application on the website

The Astra website → "For developers" → "New bot" (you need an account). You can send the sources:

- as a link to a GitHub repository (public, or with access for `astra-review`), with a branch or a tag;
- as a link to an archive in the cloud: Google Drive, Yandex Disk and others (access "by link");
- by uploading the `.astrabot` or `.zip` file straight to the website.

In the application: the description for the catalogue, 2–5 screenshots, the terms (free or paid), a contact to reach you.

## 4. The review

We download the sources into an isolated environment, run `astra-bot check --strict`, read the code, check how
it works on devices and build the exe. The statuses of the application are visible on the website:
`received → in review → changes needed → approved → published` (or `rejected`, with a reason).

## 5. Updates

A new version means a new application with the same `id`, a bigger `version` and, if you like, a new entry in `changelog`.
Once it has passed the review the player gets the update on his own: automatic updates are on by default.
He can also start it by hand, with the "Update" button in the catalogue or in the question before a start,
where he sees what changed in every version between his own and the new one.

## What speeds the review up

- only the permissions you really need;
- clear code with no obfuscation and no downloading of code from the internet;
- a README with the steps to start the bot;
- a recording (`astra-bot record`) of the screens the bot works on: we will run it against that.
