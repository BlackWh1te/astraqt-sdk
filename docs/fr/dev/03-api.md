# API du bot

```python
from astra_bot import Bot, run, vision, Frame, Match, Point, CallError, Stopped
```

## Le cycle de vie

```python
class MyBot(Bot):
    def on_start(self): ...            # une fois, avant le premier loop()
    def loop(self): ...                # encore et encore ; renvoyez False pour finir la session
    def on_stop(self, reason): ...     # une fois à la fin ; les appuis marchent ici tant que le bot n'a pas de workspace
    def on_series(self, state): ...    # la file, l'objectif ou la pause ont changé (l'espace de travail)
    def on_action(self, action): ...   # l'utilisateur a appuyé sur un bouton de workspace.actions
    def on_clip(self, clip): ...       # un enregistrement a commencé ou a été sauvegardé
    def on_settings(self, changed): ...# l'utilisateur a changé les réglages pendant que le bot tourne
    def on_ui(self, event): ...        # l'utilisateur a touché quelque chose dans votre panneau (self.ui)
    def on_pause(self): ...            # l'utilisateur a pris le téléphone en main
    def on_resume(self): ...           # et l'a rendu

if __name__ == "__main__":
    run(MyBot)
```

`reason` dans `on_stop` :

| `reason` | Quand |
|---|---|
| `finished` | `loop()` a renvoyé False, ou `self.stop()` sans raison particulière |
| `user` | l'utilisateur a appuyé sur "Stop" (« Arrêter ») |
| `licence` | la licence a expiré ou l'application l'a retirée |
| `no_hours` / `refused` / `offline` | les heures de la formule sont épuisées / le serveur a refusé / le serveur n'a pas répondu (`NoHours`) |
| `device_lost` | le téléphone ou l'émulateur a été déconnecté |
| `app_exit` | Astra Qt se ferme |
| `host_gone` | l'application a disparu : le `stdin` du bot a été fermé |
| `stop` | l'hôte a fermé l'entrée (`stopping`) : un bot avec un `workspace` est déjà en train de s'arrêter |
| `replay_end` | l'enregistrement est terminé (`astra-bot replay`) |
| `call_failed:<code>` | un appel à l'hôte a échoué (`CallError`), par exemple `call_failed:timeout` |
| `error:<Exception>` | le bot a planté |

`on_stop` n'est pas atteint du tout quand la session n'a jamais commencé : `bad_manifest`, `no_hello`, `bad_protocol`,
`wrong_bot`, `bad_run_kind`, `no_licence`. Ils apparaissent dans le journal et dans le code de sortie (`stopped.reason`
dans docs/en/PROTOCOL.md).

`on_stop` a 15 secondes, et `self.sleep()` n'y attend que 2 secondes à la fois. Les appuis ne marchent que dans les bots
sans `workspace` : avec un `workspace`, l'entrée est fermée dès la première seconde de l'arrêt et le SDK les ignore.
Une exception venue de `on_stop` (`self.stop()` compris) ne casse plus la fin de la session : le SDK écrit une ligne
dans le journal et termine proprement.

Pendant que l'utilisateur tient le téléphone (en pause), les appuis attendent et `self.sleep()` ne finit pas — le bot
repartira du même endroit. Vous n'avez rien à faire pour ça.

## Ce que self vous donne

| | |
|---|---|
| `self.device` | l'écran et les entrées |
| `self.screen` | les coordonnées et les modèles de votre téléphone sur n'importe quel écran ([écrans](13-any-screen.md)) |
| `self.app` | les outils d'Astra Qt : profils, macros, enregistrement, IA, HUD |
| `self.ui` | vos propres panneaux dans la fenêtre d'Astra Qt ([panneaux](09-ui.md)) |
| `self.bridge` | la passerelle vers votre jeu ([GAME_BRIDGE](../../en/GAME_BRIDGE.md)) |
| `self.settings` | les réglages (en lecture seule), `self.settings["rounds"]` |
| `self.mode` | l'id du mode de lancement |
| `self.log` | le journal : `self.log.info(...)`, `.warning`, `.error` ; visible dans Astra Qt |
| `self.data_dir` | un dossier pour les fichiers du bot (état, cache), gardé entre les sessions |
| `self.manifest` | le manifeste analysé |
| `self.run_kind` | `"test"` ou `"verified"` |
| `self.stopping`, `self.paused` | des drapeaux |

## Attendre et arrêter

| | |
|---|---|
| `self.sleep(seconds)` | une pause. Utilisez-la au lieu de `time.sleep` : "Stop" l'interrompt aussitôt |
| `self.wait_until(function, timeout, interval=0.25)` | attend que la fonction renvoie quelque chose de vrai ; `True`/`False` |
| `self.wait_for(template, timeout=10, threshold=0.85, region=None)` | attend qu'une image apparaisse ; `Match` ou `None` |
| `self.tap_template(template, timeout=0)` | trouver et appuyer ; `True` s'il a appuyé |
| `self.stop(reason="finished")` | finir la session depuis le code |
| `self.thread(function, *args, name=None)` | votre propre travail dans un fil séparé ; renvoie un `Thread` |

L'arrêt est construit sur l'exception `Stopped` : elle sort de `sleep` et des appuis quand l'utilisateur appuie sur
"Stop". Comme `KeyboardInterrupt`, elle n'hérite pas de `Exception`, donc un `try/except Exception` dans votre code ne
l'attrapera pas. N'écrivez pas de `except:` nu, et attrapez les erreurs de l'appareil avec `except CallError`.

### Vos propres fils

`self.thread(self.watch_chat)` démarre un fil en arrière-plan : "Stop" le traverse sans bruit (un `Stopped` à
l'intérieur termine simplement le fil), et toute autre erreur est écrite dans le journal avec sa trace sans finir la
session. Les hooks (`on_settings`, `on_ui`, `on_series`, `on_action`, ...) tournent toujours dans le fil de `loop()`,
vous n'avez donc rien à verrouiller vous-même ; dans un fil en arrière-plan, `self.sleep()` et les entrées marchent
comme d'habitude et sont interrompus par "Stop" de la même façon. `Connection.call` (n'importe quel appel à l'hôte) peut
attendre jusqu'à deux délais d'affilée : d'abord la file des appels, puis la réponse elle-même — avec `timeout=15`, cela
fait jusqu'à 30 secondes.

## Statut et historique

```python
self.status("En cours", coins=120, runs=3)    # la ligne d'état + les champs de la carte
self.event("drop", "Une épée est tombée", rarity="epic")   # une ligne dans l'historique
self.counter("coins", 5)                  # un compteur tout simple : +5, renvoie le total
self.preview(image)                       # une image sur la carte (une image avec vos propres cadres)
```

Vous pouvez appeler `status` souvent : le SDK ne l'envoie pas plus de 5 fois par seconde. `preview` ne coûte rien tant
que personne ne regarde la carte du bot.

## L'appareil : self.device

### Les images

```python
frame = self.device.frame()          # Frame : frame.image (numpy BGR), frame.width, frame.height
frame = self.device.frame(max_side=960)   # plus petite — la recherche est plus rapide
frame.pixel(100, 200)                # (B, G, R)
piece = frame.crop((x, y, w, h))     # une partie de l'image : ses coordonnées partent du coin de la région
frame.save("debug.png")
```

Une image découpée garde `piece.origin` — son coin supérieur gauche en pixels de l'image entière — et
`piece.to_full(hit)` ramène ce qui a été trouvé sur le morceau en coordonnées de l'image entière. `vision.find` sur un
morceau renvoie toujours les coordonnées de ce morceau : `self.device.tap(piece.to_full(hit))`.

Dans Astra Qt, une image arrive en 1 à 10 ms (le flux d'écran). Dans `astra-bot run` (ADB), cela prend de 0,3 à 1,5 s
selon la résolution de l'écran : sur les grands écrans, le SDK choisit tout seul une capture JPEG rapide
(`ASTRA_ADB_CAPTURE=raw` donne les pixels exacts mais est plus lent). Pour déboguer la vision, les enregistrements sont
plus pratiques (`astra-bot record` / `replay`).

### Les coordonnées

Partout, vous pouvez passer des **pixels de l'image** (nombres entiers), des **fractions de l'écran** (nombres
fractionnaires, de 0 à 1), un `Point` ou un `Match` :

```python
self.device.tap(540, 1650)       # pixels de la dernière image
self.device.tap(0.5, 0.85)       # fractions : le milieu en largeur, 85 % en hauteur
self.device.tap(match)           # le centre du modèle trouvé
```

### Les entrées

| | |
|---|---|
| `tap(point)` | un appui |
| `hold(point, ms=600)` | un appui long |
| `swipe(from, to, ms=300)` | un balayage |
| `touch("down"/"move"/"up", point, pointer=0)` | multi-touch, doigts 0 à 9 : un téléphone dans Astra Qt et l'écran de démonstration ; via ADB, seulement le doigt 0 |
| `with finger(0, point) as f: f.move(point)` | un doigt qui se relâche tout seul, même en cas d'erreur ([deux doigts](11-workspace.md#deux-doigts-à-la-fois)) |
| `release()` | relâcher tous les doigts |
| `key("back")` / `back()` / `home()` | les boutons Android : back, home, recents, enter, del, volume_up/down, power |
| `text("hello")` | saisir du texte (via ADB, lettres latines seulement) |

### Les applications et le reste

| | |
|---|---|
| `foreground()` | le paquet de l'application à l'écran |
| `game_open()` | le jeu du manifeste est-il à l'écran |
| `start_app()` / `stop_app()` | lancer/fermer le jeu (seulement les paquets de `game.packages`) |
| `clipboard(text=None)` | le presse-papiers (Astra Qt) |
| `push_file("data/save.json")` | un fichier du dossier du bot vers `/sdcard/Download` (la permission `files`) |

## La vision : vision

```python
hit = vision.find(frame, "templates/play.png", threshold=0.85, region=(0, 0.5, 1, 0.5))
hits = vision.find_all(frame, "templates/coin.png", 0.9, max_results=20)
best = vision.find_any(frame, ["templates/ok.png", "templates/ok_pressed.png"])
```

- `Match` : `x, y, w, h, score, name`, `match.center`.
- `region`, c'est `(x, y, w, h)` en pixels ou en fractions : la recherche n'a lieu que là (plus rapide et sans faux
  positifs). Les fractions sont une région dont les quatre nombres sont entre 0 et 1 et dont au moins un est
  fractionnaire : `(0, 0.5, 1, 0.5)` est la moitié basse de l'image. Les quatre en nombres entiers, ce sont des pixels :
  `(0, 0, 1, 1)` est une zone de 1×1 px. Les mélanger est refusé (`(0, 0.5, 1920, 0.5)` est une erreur).
- Un PNG transparent est cherché par sa partie opaque : découpez le fond dans un éditeur d'images.
- Les modèles se mettent à l'échelle tout seuls quand le manifeste a `screen.base_width/base_height`. Sinon, utilisez
  `scale=0.5`. L'échelle suit le côté **court** (la taille de l'interface du jeu suit la hauteur de l'écran) : une
  capture 2400×1080 sur une image 1920×1080 donne 1.0, et sur 2560×1440 elle donne 1.333. Quand l'image a un autre
  rapport d'aspect et que rien n'a été trouvé à cette échelle, le SDK fait un dernier passage avec l'ancienne échelle
  du côté long.
- `gray=True` cherche en nuances de gris (plus rapide, se moque de la couleur).

| Couleur et écran | |
|---|---|
| `find_color(frame, (B,G,R), tolerance=20, region=None)` | le centre des pixels de cette couleur, ou `None` |
| `count_color(...)` | combien il y a de pixels de ce genre |
| `color_near(frame, point, (B,G,R), tolerance)` | la couleur à ce point est-elle assez proche ? |
| `bar_fill(frame, region, (B,G,R))` | à quel point une barre de PV/PM est remplie : 0..1 |
| `diff(a, b, region)` / `changed(a, b)` | l'écran a-t-il changé |

Dans OpenCV, les couleurs sont **B, G, R**, pas RGB.

Pour le texte, branchez n'importe quelle bibliothèque OCR (`rapidocr`, par exemple).

## Les outils d'Astra Qt : self.app

| | Permission |
|---|---|
| `profile_keys()` | `app.profile` — les boutons du profil de contrôles du jeu |
| `press_key("Q")` | `app.profile` — appuyer dessus comme depuis le clavier |
| `macros()`, `run_macro(id)` | `app.macros` ; pas encore disponible : Astra Qt 1.3.1 répond `unsupported` |
| `record("save_replay", seconds=30)` | `app.record` — sauvegarder les dernières secondes de vidéo |
| `ai_ask("Qu'y a-t-il sur l'écran ?")` | `app.ai` ; pas encore disponible : Astra Qt 1.3.1 répond `unsupported` |
| `hud([{"kind": "box", "x":.., "y":.., "w":.., "h":.., "text": "mob"}])` | `app.ui` — des formes par-dessus la fenêtre du téléphone |
| `notify("Terminé", "100 collectés")` | — une notification dans la zone de notification |

Dans `astra-bot run`, tous (sauf `notify` et `hud`) répondent `CallError("unsupported")` : vérifiez-les dans Astra Qt.

## Les touches et la souris : self.keys, self.mouse

Un bot peut jouer avec les mêmes boutons qu'une personne : avec les touches et le mouvement de la souris au lieu des
coordonnées. L'endroit où se trouve chaque bouton à l'écran est écrit dans une **disposition** (layout). C'est un profil
de contrôles ordinaire d'Astra Qt : placez les boutons dans l'éditeur (Ctrl+Shift+K) et mettez le fichier du profil dans
le dossier du bot.

```json
"permissions": ["app.profile"],
"layout": "layout.json"
```

```python
self.keys.press("Q")                    # appuyer et relâcher
self.keys.hold("W", 1.5)                # maintenir une seconde et demie
with self.keys.held("W", "Shift"):      # maintenir pendant que le bloc tourne
    self.mouse.move(400, 0)             # et tourner la caméra vers la droite en même temps
    self.mouse.click("left")            # boutons de la souris : left, right, middle, back, forward
self.mouse.move(0, -150, ms=300)        # doucement vers le haut en 0,3 s
```

- Sans `layout`, c'est le profil que l'utilisateur a choisi sur la page “Controls” (« Contrôles ») qui est pris, mais
  seulement sur l'appareil “Phone in Astra Qt” (« Téléphone dans Astra Qt »). Avec sa propre disposition, le bot ne
  dépend pas de ce que l'utilisateur a assigné aux touches et fonctionne sur n'importe quel appareil.
- `self.keys.names` — les touches de la disposition et leurs libellés, `self.keys.source` — `"bot"` ou `"user"`,
  `self.keys.reload()` la relit.
- `mouse.move(dx, dy)` : `dx` vers la droite, `dy` vers le bas. L'unité est un pixel de mouvement de souris dans une
  fenêtre de téléphone large de 1920 pixels à la sensibilité 1.0. La sensibilité, le DPI, la taille de la fenêtre et le
  fait qu'elle soit active ou non n'ont aucune importance : une commande donne toujours exactement la même rotation.
  Sans `ms`, la vitesse est de 3750 unités par seconde.
- Les touches et la souris sont des appuis, donc tout ce qui vaut pour eux vaut aussi ici : la pause, “Stop”, une autre
  application à l'écran, la limite de 120 mouvements par seconde. Tout ce qui est maintenu est relâché à la fin du bloc,
  après une erreur et quand le bot s'arrête.
- Pris en charge : un bouton simple, un double appui et un appui multiple, un balayage, un joystick, le regard à la
  souris et une touche Android (sur le téléphone dans Astra Qt, seulement Back et Home). La visée (`KMT_AIM`) et les
  macros ne marchent que dans le profil de l'utilisateur.
- Sur un émulateur via ADB, il n'y a qu'un seul doigt : une touche et le regard en même temps donnent
  `CallError("busy")`.
- Une disposition n'est pas une permission de jouer malhonnêtement : l'auto-visée et l'anti-recul dans les modes
  compétitifs sont interdits par les [règles](07-rules.md), et un tel bot ne sera pas accepté dans le catalogue.

Un bot tout prêt, c'est `examples/keys-demo`, il n'a pas besoin de téléphone. L'ancien `self.app.press_key()` est resté
tel quel.

## Les panneaux : self.ui

```python
self.panel = (self.ui.panel("main", "Cliqueur")
              .toggle("farm", "Farm", True)
              .slider("speed", "Pause, s", 1.0, min=0.2, max=5.0, step=0.1)
              .button("reset", "Réinitialiser")
              .log("log", 6))
self.panel.show()                       # False — cet hôte ne dessine pas de panneaux, le bot continue
self.panel.append("log", "tour 12")     # une ligne dans le journal du panneau
self.sleep(self.panel["speed"])         # la valeur du curseur
```

Les appuis et les changements arrivent dans `on_ui(event)` : `event.panel`, `event.id`, `event.event` (`change` ou
`click`), `event.value`. Il faut la permission `app.ui`. Les détails : [panneaux de bot](09-ui.md).

## Les erreurs

`CallError.code` : `bad_params`, `not_permitted`, `not_foreground`, `rate_limited` (plus de 30 actions par seconde),
`paused`, `device_lost`, `timeout`, `unsupported`, `internal`. `DeviceLost` veut dire que le téléphone a été
déconnecté. Une exception non attrapée arrête le bot avec le code de sortie 1 et une trace complète dans le journal.
