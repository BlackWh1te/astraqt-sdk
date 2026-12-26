# Publier dans le catalogue

## 1. Se préparer

```powershell
astra-bot check --strict        # il ne doit pas y avoir d'erreurs ; expliquez les avertissements dans la demande
astra-bot pack                  # dist\<id>-<version>.astrabot
```

Ce que le dossier doit contenir :

- tout le code source (nous n'acceptons pas un exe ou une dll sans les sources — nous construisons l'exe nous-mêmes) ;
- `README.md` : ce que fait le bot, dans quel jeu, depuis quel écran il faut le lancer, ce que veulent dire les réglages ;
- les modèles et tous les fichiers que le bot lit ;
- `requirements.txt`, s'il vous faut d'autres bibliothèques que numpy, opencv et cryptography.

## 2. Ce qui a changé : l'historique des versions

Le champ `changelog` d'`astra-bot.json` : une entrée par version, la plus récente en premier. Le champ est facultatif :
sans lui, le bot tourne, est vérifié et est empaqueté tout pareil.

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

Une entrée contient `version` comme dans le manifeste, `date` sous la forme `2026-12-26` (vous pouvez l'omettre) et les
lignes par langue : `ru`, `en`, `de`, `es`, `pt_BR`. Le russe ou l'anglais tout seul suffit : un joueur avec une autre
langue voit celle-là. Jusqu'à 20 lignes, chacune jusqu'à 300 caractères.

Le joueur lit ces lignes avant de mettre le bot à jour, et sur la carte du bot, sous "What's new" (« Quoi de neuf »).
Si vous tenez un `changelog`, `astra-bot check` vous rappelle l'entrée de la version actuelle et `astra-bot pack` la met
dans la carte du catalogue. Gardez les anciennes entrées dans la liste : un joueur qui n'a pas mis à jour depuis
longtemps voit les changements de chaque version après la sienne.

Comment les écrire :

- ce qui a changé pour le joueur, pas les noms des fichiers, des fonctions et des bibliothèques ;
- une ligne par changement, une phrase courte ;
- formulez une correction de façon qu'on comprenne ce qui ne gêne plus.

## 3. La demande sur le site

Remplissez la [demande](https://astraqt.tech/en/developers/submit) sur le site d'Astra Qt (il faut un compte). Vous pouvez envoyer les sources :

- sous forme de lien vers un dépôt GitHub public, avec une branche ou un tag ;
- sous forme de lien vers une archive dans le cloud : Google Drive, Yandex Disk et d'autres (accès « par lien »), y compris pour un projet privé.

Dans la demande : la description pour le catalogue, 2 à 5 captures d'écran, les conditions (gratuit ou payant), un
contact pour vous joindre.

## 4. La vérification

Nous téléchargeons les sources dans un environnement isolé, lançons `astra-bot check --strict`, lisons le code,
vérifions comment il marche sur des appareils et construisons l'exe. La réponse arrive sur la
page d'assistance du site, et aussi dans Telegram s'il est lié à votre compte : ce qu'il faut changer, que le bot est
accepté, ou pourquoi il est refusé.

## 5. Les mises à jour

Une nouvelle version veut dire une nouvelle demande avec le même `id`, une `version` plus grande et, si vous voulez, une
nouvelle entrée dans `changelog`. Une fois la vérification passée, le joueur reçoit la mise à jour tout seul : les mises
à jour automatiques sont activées par défaut. Il peut aussi la lancer à la main, avec le bouton "Update" (« Mettre à
jour ») dans le catalogue ou dans la question avant un lancement, où il voit ce qui a changé dans chaque version entre la
sienne et la nouvelle.

## Ce qui accélère la vérification

- seulement les permissions dont vous avez vraiment besoin ;
- du code clair, sans obfuscation et sans téléchargement de code depuis internet ;
- un README avec les étapes pour lancer le bot ;
- un enregistrement (`astra-bot record`) des écrans sur lesquels le bot travaille : nous le ferons tourner dessus.
