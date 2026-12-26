# Le manifeste astra-bot.json

Un fichier à la racine du dossier du bot. À partir de lui, Astra Qt montre la carte du bot, dessine le formulaire de
réglages, demande les permissions et démarre le processus. Vérifiez-le avec `astra-bot check`.

```json
{
  "format": "astra-bot",
  "format_version": 1,
  "id": "nick.coin-farm",
  "name": "Coin Farm",
  "version": "1.2.0",
  "author": { "name": "nick", "contact": "@nick" },
  "description": "Collecte les pièces en mode course.",
  "game": { "title": "Example Game", "packages": ["com.example.game"], "require_foreground": true },
  "entry": { "python": "main.py" },
  "sdk": ">=1.0",
  "permissions": ["app.macros"],
  "screen": { "base_width": 2340, "base_height": 1080, "orientation": "landscape" },
  "modes": [
    { "id": "run", "title": "Course", "sub": "Court et collecte les pièces" },
    { "id": "daily", "title": "Quotidiennes", "sub": "Prend les récompenses et sort" }
  ],
  "settings": [
    { "key": "rounds", "type": "int", "label": "Courses", "default": 10, "min": 1, "max": 500 },
    { "key": "delay", "type": "float", "label": "Pause, s", "default": 0.8, "min": 0.1, "max": 10 },
    { "key": "boost", "type": "bool", "label": "Prendre le boost", "default": false },
    { "key": "route", "type": "choice", "label": "Itinéraire", "default": "left",
      "options": [{ "value": "left", "label": "Gauche" }, { "value": "right", "label": "Droite" }] },
    { "key": "note", "type": "text", "label": "Note", "default": "", "max_length": 40 }
  ],
  "status_fields": [ { "key": "coins", "label": "Pièces" }, { "key": "runs", "label": "Courses" } ],
  "changelog": [
    { "version": "1.2.0", "date": "2026-12-26", "ru": ["Бот сам забирает награды"],
      "en": ["The bot collects rewards by itself"] }
  ]
}
```

## Champs

| Champ | Oblig. | Description |
|---|---|---|
| `format`, `format_version` | oui | `"astra-bot"` et `1` |
| `id` | oui | 3 à 64 caractères parmi `a-z 0-9 . - _`, de préférence `auteur.nom`. Il ne doit jamais changer : le catalogue, les mises à jour et les licences passent tous par lui |
| `name` | oui | jusqu'à 60 caractères |
| `version` | oui | `1.0.0` ; chaque nouvelle build pour le catalogue demande une nouvelle version |
| `author` | oui | `{"name", "contact"}` ou une chaîne |
| `description` | non | jusqu'à 500 caractères |
| `game.packages` | non | les paquets Android dans lesquels le bot travaille |
| `game.require_foreground` | non | `true` par défaut quand `packages` est renseigné : Astra Qt ne laissera pas le bot appuyer pendant qu'une autre application est à l'écran |
| `entry` | oui | `{"python": "main.py"}` ; pour le catalogue, nous construisons l'exe nous-mêmes |
| `sdk` | non | la version du SDK avec laquelle le bot a été vérifié |
| `permissions` | non | voir plus bas |
| `screen` | non | la taille de la capture dont les modèles ont été découpés, l'orientation, et `max_fps` — combien d'images par seconde il faut au bot (1 à 30, 4 par défaut). Facultatifs, `scale` et `aspect` : [un seul bot pour tous les écrans](13-any-screen.md) |
| `icon`, `cover` | non | les images du bot : un fichier PNG, JPEG ou WebP dans le dossier du bot |
| `min_host` | non | le plus ancien Astra Qt sur lequel le bot fonctionne, `"1.5.0"` par exemple. Astra Qt le vérifie à partir de 1.5.0 ; 1.4.2 et plus ancien ne connaissent pas le champ et démarrent le bot |
| `access` | non | qui reçoit le bot dans le catalogue : `"paid"` — par formule (pareil que sans le champ), `"all"` — gratuit pour tout le monde, sans heures : [formules et heures](10-plan-and-hours.md#payant-ou-gratuit-pour-tout-le-monde) |
| `layout` | non | la disposition des boutons pour `self.keys` et `self.mouse`, demande la permission `app.profile` : [touches et souris](03-api.md) |
| `workspace` | non | les héros, la file d'attente, les profils, les actions, l'écran de démonstration : [l'espace de travail](11-workspace.md) |
| `i18n` | non | les traductions des libellés : `{"en": {"Герои": "Heroes"}}` |
| `modes` | non | les modes de lancement ; le premier est celui par défaut ; dans le code c'est `self.mode` |
| `settings` | non | jusqu'à 120 réglages (Astra Qt avant 1.5.0 — 40), le formulaire dans Astra Qt ; dans le code c'est `self.settings["key"]` |
| `status_fields` | non | les libellés des champs de `self.status(...)` sur la carte |
| `changelog` | non | ce qui a changé dans chaque version, la plus récente en premier : `{"version", "date", "ru": [...], "en": [...]}`. Facultatif : [historique des versions](06-publishing.md#2-ce-qui-a-changé--lhistorique-des-versions) |

## Réglages

| `type` | Champs | Dans le code |
|---|---|---|
| `bool` | `default` | `True` / `False` |
| `int` | `default`, `min`, `max`, `step` | `int`, toujours dans `min..max` |
| `float` | `default`, `min`, `max`, `step` | `float` |
| `choice` | `options` (`[{value, label}]` ou une liste de valeurs), `default` | la `value` |
| `text` | `default`, `max_length` (jusqu'à 2000) | `str` |

Tous prennent `key` (lettres latines, chiffres, `_`), `label` (jusqu'à 60 caractères) et `help` (une astuce, jusqu'à
300 caractères). Tous prennent aussi `group` (le groupe dans le formulaire), `unit` (l'unité), `depends_on` (quand le
réglage est disponible), `scopes` (`hero`, `device`), `restart` (un redémarrage est nécessaire), `secret` sur `text`, et
`image` sur les options de `choice`. Les détails : [WORKSPACE.md](../../en/WORKSPACE.md#settings-the-new-fields).
Le schéma complet du fichier pour votre éditeur : `docs/astra-bot.schema.json` (`"$schema"` en haut du manifeste).

Les valeurs arrivent déjà vérifiées : le SDK convertit le type et garde les nombres dans leur intervalle.
L'utilisateur peut changer les réglages pendant que le bot tourne : `self.settings` est mis à jour et
`on_settings(changed)` est appelé.

## Permissions

| Permission | Ce qu'elle donne | Ce que l'utilisateur voit |
|---|---|---|
| `app.profile` | les touches et la souris selon une disposition de boutons (`self.keys`, `self.mouse`, `self.app.press_key`) | la liste avant le premier lancement |
| `app.macros` | le lancement des macros de l'utilisateur | — " — |
| `app.record` | l'enregistrement vidéo et la relecture des dernières secondes | — " — |
| `app.ai` | des questions sur l'image à sa propre IA (pas encore disponible) | que la question est payée depuis son compte chez le fournisseur |
| `app.ui` | ses propres panneaux et formes de débogage dans la fenêtre d'Astra Qt ([panneaux](09-ui.md)) | — " — |
| `files` | l'envoi de fichiers du dossier du bot vers le téléphone | — " — |
| `bridge` | la connexion à la passerelle de votre jeu | — " — |
| `adb` | le chemin vers adb et le numéro de série de l'appareil : le bot pilote le téléphone lui-même | **un avertissement** |
| `network` | l'accès à internet (expliquez où et pourquoi pendant la vérification) | — " — |

Sans la permission, la méthode renvoie une erreur `not_permitted`. Ne prenez que ce dont vous avez besoin : chaque
permission en trop ralentit la vérification pour le catalogue.
