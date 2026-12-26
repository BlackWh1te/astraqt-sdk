# Les outils du développeur

Tout passe par la commande `astra-bot`. Choisissez l'appareil avec `--device <serial>` quand plusieurs sont connectés.

| Commande | Pour quoi faire |
|---|---|
| `astra-bot devices` | la liste des téléphones et des émulateurs |
| `astra-bot shot [-o file.png]` | une capture d'écran pour les modèles |
| `astra-bot crop <screenshot> X Y W H -o templates/name.png` | découper un modèle ; vous prévient s'il ressemble à plusieurs endroits à la fois |
| `astra-bot record --seconds 30 --fps 2` | enregistrer des images dans `recordings/<time>` |
| `astra-bot replay recordings/<folder> <bot>` | faire tourner le bot sur un enregistrement, sans téléphone |
| `astra-bot run <bot> [--mode m] [--set k=v] [-v]` | le lancer sur l'appareil |
| `astra-bot run <bot> --screen 1080x2400` | le lancer (ou `shot`) avec un écran d'une autre taille sur votre téléphone ; `astra-bot screen reset` remet l'écran comme avant après la séance |
| `astra-bot screens <screenshots> <bot>` | quels modèles sont trouvés sur des captures venues de différents téléphones ([écrans](13-any-screen.md)) |
| `astra-bot run <bot> --no-ticket` | vérifier que le bot s'arrête tout seul sans licence |
| `astra-bot bench` | la vitesse des captures d'écran |
| `astra-bot check [--strict]` | le manifeste ; avec `--strict`, les contrôles de code utilisés pour le catalogue |
| `astra-bot pack` | construire le `.astrabot` pour une demande |
| `astra-bot mcp [--bot folder]` | le serveur MCP pour les modèles d'IA |
| `astra-bot info` | version, adb, la clé de test |

## Enregistrements et lancement sans téléphone

Un enregistrement est un dossier avec des images PNG et `frames.jsonl`. `replay` donne au bot une image après l'autre et
écrit les appuis dans `actions-<time>.jsonl` à côté des images (quelle action, sur quelle image). Cela permet facilement
de :

- déboguer la vision sur un seul et même jeu d'écrans ;
- vérifier qu'une modification n'a pas cassé le bot (comparez `actions-*.jsonl` avant et après) ;
- travailler sans téléphone entre les mains.

`--loop` rejoue l'enregistrement en boucle. Quand les images sont épuisées, le bot s'arrête normalement (`replay_end`).

## MCP

MCP permet à un modèle d'IA (Claude Desktop, Claude Code, Codex, Cursor et d'autres) de travailler sur le téléphone et
sur le bot avec vous : regarder l'écran, découper des modèles, écrire et corriger le code du bot, le lancer et lire le
journal.

```powershell
claude mcp add astra-bot -- astra-bot mcp --bot D:\bots\coin-farm
```

Claude Desktop et les autres clients stdio : la commande `astra-bot mcp` sans arguments. Si **Astra Qt tourne**, le
serveur le trouve tout seul (le fichier `%LOCALAPPDATA%\AstraQt\mcp.json`) et travaille à travers lui : images rapides,
le téléphone de cette session, sa licence et ses fenêtres de confirmation. Sinon — via ADB, comme avant. Tant que le
lien avec Astra Qt est vivant, le SDK n'envoie pas d'`adb input` à son téléphone (une double entrée casse les appuis).

### Les outils

| Groupe | Outils | Ce qu'ils font |
|---|---|---|
| Général | `astra_status` | Python, bibliothèques, adb, téléphones, Astra Qt, le dossier des bots, le bot qui tourne, une astuce |
| | `docs_read(topic)` | un document du guide : quickstart, manifest, api, tools, rules, errors, protocol, … |
| Téléphone | `phone_screenshot` | une capture d'écran (JPEG 1024 px + la taille complète de l'image dans le texte) |
| | `phone_tap`, `phone_swipe`, `phone_key`, `phone_text` | appuis, balayages, boutons système, saisie de texte |
| Vision | `cv_crop` | découper un modèle, vérifier qu'il est unique, noter la taille de base de l'image |
| | `cv_find` | trouver un modèle : les correspondances, le meilleur score, une image avec des cadres |
| | `cv_color` | la couleur d'un point (B, G, R et hex) |
| Projet | `bot_create`, `bot_add`, `bot_list` | créer un bot dans le dossier des bots, ajouter un dossier, lister les bots |
| | `bot_files`, `bot_read`, `bot_write`, `bot_edit`, `bot_undo` | les fichiers du bot (l'historique des modifications est dans `.astra-history/`) |
| | `bot_check` | le manifeste et le code |
| Lancement | `bot_start`, `bot_stop`, `bot_reload` | démarrer, arrêter, redémarrer après une modification |
| | `bot_status`, `bot_logs`, `bot_frame` | l'état (avec la fin de stderr après un plantage), le journal par le curseur `since`, l'image du bot |
| | `bot_settings` | sans `values` — les valeurs et le schéma, avec `values` — les changer (le reste est gardé) |

Les anciens noms `screenshot`, `tap`, `swipe`, `key`, `crop_template`, `find_template`, `devices` fonctionnent toujours
comme des alias des nouveaux.

### Les règles des appels

- **Les coordonnées sont des fractions 0..1** de la largeur et de la hauteur de l'écran (le milieu est `0.5, 0.5`) ; les
  nombres entiers `0` et `1` sont des fractions eux aussi. Les pixels seulement avec `"units": "px"`. Les régions sont
  `[x, y, w, h]` en fractions.
- **Un bot est désigné par son `id`** du manifeste ; le dossier n'est nécessaire que dans `bot_create` et `bot_add`.
- **Les erreurs** arrivent sous la forme `{code, message, hint, next}` — voir [08-errors.md](08-errors.md).
- Les fichiers du bot ne peuvent être modifiés que dans son propre dossier et seulement avec les extensions
  `.py .json .md .txt .toml .yaml .yml .ini .cfg`, jusqu'à 256 Ko ; avant chaque écriture, la version précédente part
  dans `.astra-history/` (`bot_undo` la ramène).

L'ordre de travail que le serveur propose de lui-même au modèle (`instructions`, les invites `new_bot` et `fix_bot`) :

```
astra_status → bot_create → phone_screenshot → cv_crop → cv_find → bot_write/bot_edit
             → bot_start  → bot_logs(since)  → bot_edit → bot_reload
```

La documentation et les exemples vivent à l'intérieur du serveur : les ressources `astra://docs/<topic>` et
`astra://examples/<name>/<file>` (et le même texte par `docs_read`).
Le guide en anglais y est aussi : `docs_read(topic, lang="en")` ou les ressources `astra://docs/en/<topic>`
(les invites `new_bot` et `fix_bot` prennent le même `lang`).

Un exemple de tâche pour le modèle : « Fais un bot qui prend la récompense quotidienne : prends une capture d'écran,
découpe le bouton, termine main.py, lance-le et vérifie le journal. »

Dans Astra Qt, les mêmes outils vivront dans son propre serveur MCP (Settings → MCP, les réglages d'Astra Qt) ; les
ensembles diffèrent encore.

## Le journal détaillé

`astra-bot run -v` montre `print()` et tout ce que le bot écrit dans stderr. La variable `ASTRA_BOT_DEBUG=1` active le
niveau `debug` de `self.log`.
