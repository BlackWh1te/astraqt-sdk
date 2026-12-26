# Les erreurs des outils (MCP)

Chaque appel raté d'un outil d'`astra-bot mcp` répond de la même façon : `isError: true`, et exactement le même JSON dans
`structuredContent` et dans le texte.

```json
{
  "code": "edit_not_unique",
  "message": "Ce morceau apparaît 3 fois dans main.py.",
  "hint": "Prenez un morceau plus grand pour qu'il soit le seul, ou passez replace_all: true.",
  "next": "bot_read"
}
```

- `code` — pour le programme et pour le modèle d'IA, toujours en lettres latines ;
- `message` — ce qui s'est passé, en mots simples ;
- `hint` — quoi faire ;
- `next` — quel outil appeler ensuite (vide quand c'est un humain qui décide de la suite).

Il y a parfois des champs en plus à côté, par exemple `problems` — la liste des problèmes du manifeste.

Les codes viennent du protocole des bots (`docs/en/PROTOCOL.md`) plus les codes des outils eux-mêmes. Le tableau dans le
code est `sdk/python/astra_bot/mcp_errors.py` (`CODES`).

## Les codes du protocole

| `code` | Ce que ça veut dire | Quoi faire | `next` |
|---|---|---|---|
| `bad_params` | les paramètres de l'appel sont mauvais | vérifiez les noms et les valeurs : les coordonnées sont des fractions 0..1, une région est `[x, y, w, h]`, le temps est en ms | `docs_read` |
| `unknown_method` | cet outil n'existe pas | prenez le nom dans la liste des outils | — |
| `unsupported` | cette entrée ne sait pas faire ça | faites la même chose avec un autre outil, ou à la main dans Astra Qt | `astra_status` |
| `not_permitted` | il n'y a pas de permission pour cette action | ajoutez la permission à `astra-bot.json`, un humain la confirmera dans Astra Qt | `bot_read` |
| `paused` | le téléphone est dans les mains de l'humain | attendez et réessayez | `astra_status` |
| `not_foreground` | le jeu du bot n'est pas à l'écran | ouvrez le jeu sur le téléphone | `phone_screenshot` |
| `rate_limited` | trop d'actions d'affilée | faites une pause, appelez moins souvent | — |
| `device_lost` | le téléphone a été déconnecté | vérifiez le câble et le débogage USB | `astra_status` |
| `timeout` | l'appareil (ou Astra Qt) n'a pas répondu à temps | répétez l'appel | `astra_status` |
| `internal` | une erreur à l'intérieur d'Astra | répétez ; si cela se reproduit, montrez le texte au propriétaire | — |

## Les codes des outils

| `code` | Ce que ça veut dire | Quoi faire | `next` |
|---|---|---|---|
| `needs_plan` | une autre formule Astra est nécessaire : le MCP d'Astra Qt demande un abonnement Basic, les appuis sur le téléphone faits par l'IA demandent Pro | la formule est changée par un humain, pas par l'IA ; sans Pro, laissez le bot piloter le téléphone (`bot_start`) | `astra_status` |
| `needs_consent` | un humain doit l'autoriser dans la fenêtre d'Astra Qt | demandez à l'humain d'appuyer sur "Allow" (« Autoriser ») et réessayez | `astra_status` |
| `phone_busy` | le téléphone est déjà piloté par Astra Qt ou par un bot | travaillez à travers Astra Qt ; un bot peut être arrêté avec `bot_stop` | `astra_status` |
| `no_python` | aucun Python convenable n'a été trouvé pour le bot | il faut Python 3.10+ ; Astra Qt en a un intégré | `astra_status` |
| `sdk_missing` | ce Python n'a pas la bibliothèque `astra_bot` | `pip install astraqt-sdk`, ou lancez-le depuis Astra Qt | `astra_status` |
| `bot_not_found` | il n'y a pas de bot avec cet `id` | prenez l'`id` dans la liste des bots | `bot_list` |
| `bad_manifest` | `astra-bot.json` a des erreurs | corrigez les problèmes listés dans le champ `problems` | `bot_read` |
| `limit_reached` | la formule n'a plus de place pour des bots de test | arrêtez ou enlevez un autre bot dans Astra Qt | `bot_list` |
| `not_running` | le bot ne tourne pas | lancez-le avec `bot_start` | `bot_start` |
| `no_device` | le téléphone n'est pas connecté | connectez un téléphone avec le débogage USB, ou lancez Astra Qt | `astra_status` |
| `no_screenshot` | il n'y a pas encore de capture d'écran | prenez une capture d'écran | `phone_screenshot` |
| `file_not_allowed` | il ne faut pas toucher à ce fichier | seulement les fichiers dans le dossier du bot : `.py .json .md .txt .toml .yaml .yml .ini .cfg`, jusqu'à 256 Ko | `bot_files` |
| `edit_not_found` | ce morceau de texte n'existe pas dans le fichier | lisez le fichier et copiez le morceau mot pour mot, avec l'indentation | `bot_read` |
| `edit_not_unique` | le morceau apparaît plusieurs fois | prenez un morceau plus grand, ou `replace_all: true` | `bot_read` |

## Les cas fréquents

| Ce que vous voyez | Pourquoi | Quoi faire |
|---|---|---|
| `bot_logs` montre `ModuleNotFoundError: cv2` | le bot a son propre Python sans OpenCV | `pip install astraqt-sdk` dans son `.venv`, ou lancez-le depuis Astra Qt (le Python intégré) |
| `phone_tap` répond `bad_params` à propos des fractions | la coordonnée contient des pixels au lieu de fractions | des fractions 0..1 ou `"units": "px"` |
| `phone_text` répond `phone_busy` pendant qu'Astra Qt tourne | le texte ne peut pas être envoyé par ADB à un téléphone ouvert dans Astra Qt (cela casse les appuis) | saisissez le texte à la main dans Astra Qt |
| `cv_find` n'a rien trouvé et le score est 0.7 | le modèle a été découpé d'une image d'une autre taille | vérifiez `screen.base_width/base_height`, ou redécoupez le modèle avec `cv_crop` |
| `bot_start` répond `needs_consent` | le premier lancement d'un bot de test est confirmé par un humain | appuyez sur "Allow" dans Astra Qt |
