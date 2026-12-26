# L'espace de travail : les héros, la file d'attente, l'historique, les enregistrements

Il vous faut **Astra Qt 1.5.0** et le **SDK 1.3.0**. Vous décrivez le bot avec des données dans `astra-bot.json`, et
l'utilisateur le pilote dans Astra Qt : un bot n'a ni fenêtre, ni page web, ni serveur à lui. Les règles exactes du
protocole sont dans [WORKSPACE.md](../../en/WORKSPACE.md), et un exemple tout prêt est `examples/workspace-demo`.

## Ce que l'utilisateur obtient

| Onglet | D'où ça vient |
|---|---|
| Overview (« Aperçu ») | tout le monde l'a : la progression, les images, la latence, l'aperçu avec vos zones, les champs de `status_fields` |
| Heroes (« Héros », ou le nom que vous lui donnez) | `workspace.collections` + `self.collections[...].update()` |
| Queue (« File d'attente ») | `workspace.series` + `self.series` |
| Settings (« Réglages ») | `settings`, tout le monde l'a |
| Images | `icon`, `cover`, les images des héros et des modes ; l'utilisateur peut remplacer n'importe laquelle |
| History (« Historique ») | tout le monde a les sessions, les parties viennent de `self.series` |
| Journal, Recordings (« Journal, Enregistrements ») | tout le monde les a, pas besoin de code |

## Le plus petit bot avec une file d'attente

```python
from astra_bot import Bot, run

class Arena(Bot):
    def loop(self):
        job = self.series.next()              # attend pendant la pause ; None — l'objectif est atteint ou la file est vide
        if job is None:
            return False
        self.open_hero(job.hero)              # votre code : choisir job.hero et le mode job.mode
        self.find_match()                     # la recherche ; elle a été annulée — faites simplement return, la partie n'a pas commencé
        with self.series.match(job, id=self.read_match_id()) as match:
            while (result := self.see_result()) is None:
                self.play_step(job)
            match.result(result, trophies=self.see_trophies())

if __name__ == "__main__":
    run(Arena)
```

```json
"workspace": {
  "version": 1,
  "collections": [ { "id": "heroes", "title": "Héros", "singular": "héros", "source": "data/heroes.json",
    "fields": [ { "key": "level", "label": "Niveau", "type": "int", "role": "level" },
                { "key": "trophies", "label": "Trophées", "type": "int", "role": "trophies" } ] } ],
  "series": { "collection": "heroes", "goals": ["matches", "wins", "trophies", "time"] }
}
```

## L'application compte les parties

- `self.series.next()` — « avec qui jouer ensuite ». Il contrôle l'objectif, la file, la pause après la partie et la vérification.
- `with self.series.match(job, id=...)` — le début et la fin d'une partie. L'`id` doit être propre à chaque partie : le
  numéro du combat venu du jeu, ou `session-numéro`. Sans `id`, le SDK en invente un, mais alors cette partie-là ne peut
  pas être reprise après un plantage du bot.
- `match.result("win" | "loss" | "draw" | "unknown", trophies=8)`. L'écran du résultat est visible sur beaucoup
  d'images : envoyez-le autant de fois que vous voulez, il ne compte qu'une fois. Pas reconnu — dites honnêtement
  `"unknown"` : la série s'arrête, et l'utilisateur indique l'issue lui-même.
- `match.result(...)` et `report(...)` renvoient la réponse de l'application : `counted`, `duplicate`, `conflict` (une
  autre issue est déjà enregistrée), `goal_reached`, `hold`, `progress`.
- `match.cancel("device_lost")` — la partie est tombée à l'eau et ne compte pas. Si vous quittez le `with` par une erreur
  ou par "Stop" (« Arrêter »), le SDK l'annule tout seul.
- Quitter le `with` sans résultat et sans annulation revient à `"unknown"`.
- `self.series.report(id, result)` — envoyer un résultat plus tard, par exemple pour une partie interrompue lors de la
  session précédente (`self.series.open_match`).

## Les héros

```python
self.collections["heroes"].update({"ember": {"level": 9, "trophies": 512}}, source="screen")
```

N'envoyez que ce que vous avez lu. Un champ dont on ne sait rien est montré par l'application comme un tiret, pas comme
un zéro. Le nombre de parties et le taux de victoires sont calculés par l'application à partir de l'historique.

## Les profils de comportement

```python
class Arena(Bot):
    profiles = {"calm": CalmStyle, "bold": BoldStyle}   # des classes ordinaires du bot
    def play_step(self, job):
        self.behaviour().step(self)                     # l'objet du profil choisi pour cette partie
```

L'objet est créé une fois par session : `CalmStyle()`, ou `CalmStyle(bot)` si le constructeur a besoin du bot. Dans le
manifeste, `workspace.profiles` porte les mêmes `id`. L'application ne passe que l'`id` : il ne peut pas servir à
charger ou à exécuter le code de quelqu'un d'autre.

## Les zones de reconnaissance et les actions

```python
self.regions([{"label": "balle", "x": .41, "y": .30, "w": .05, "h": .08, "score": .93}])   # visible dans "Overview"

def on_action(self, action):                 # un bouton de workspace.actions
    if action.id == "scan_heroes":
        return f"Héros lus : {self.scan()}"   # l'utilisateur verra ce texte
```

Les cadres disparaissent tout seuls après 1,5 s (`ttl_ms`). `regions()` renvoie `False` quand ce jeu de zones a été
sauté : trop par seconde.

## Deux doigts à la fois

```python
with self.device.finger(0, (0.2, 0.75)) as move, self.device.finger(1, (0.85, 0.75)) as aim:
    move.move((0.25, 0.70))
    aim.move((0.80, 0.60))
```

Quitter le `with` relâche le doigt même en cas d'erreur, et en pause, sur "Stop" et quand l'appareil est perdu,
l'application le fait elle-même. Une pause au milieu : le SDK attend et repose le doigt au `move` suivant. Il vous faut
un téléphone ou un émulateur ouvert dans Astra Qt, ou l'écran de démonstration ; par ADB tout nu, un seul doigt
fonctionne. Mouvements : jusqu'à 120 par seconde pour tous ensemble.

Si une autre application couvre le jeu (un appel, une notification), le SDK attend son retour et n'appuie sur rien.

Les images et les doigts peuvent vivre dans des fils différents : une image lente ne retient pas les appuis.

## Plus de quatre images par seconde

`"screen": { "max_fps": 15 }` dans le manifeste, jusqu'à 30. Demandez-en autant que vous pouvez en traiter. Le débit réel
et la latence sont affichés dans "Overview". Sur un écran immobile, le téléphone n'envoie pas de nouvelles images : la
dernière image arrive 150 à 500 ms plus tard.

## Sans téléphone : l'écran de démonstration

Choisissez l'appareil "Demo screen" (« Écran de démonstration ») ou lancez `astra-bot run . --demo --goal matches:10`.
Avec un scénario à vous (`workspace.demo`), c'est un petit jeu tout simple : écrans, boutons, sticks, issues de parties.
Vérifiez dessus tout ce qui est difficile à attraper en vrai : `"results": ["win", "unknown", "lost", "cancel"]`, les
boutons "Minimise the game" (« Réduire le jeu ») et "Disconnect" (« Déconnecter »), les tailles 1600×900, 1600×896,
1920×1080.

## Un réseau de neurones dans votre propre .venv

Astra Qt démarre le bot depuis le `.venv` de son dossier quand il y en a un. Le Python intégré (3.12, numpy, OpenCV, le
SDK) n'y prend alors aucune part.

```powershell
py -3.12 -m venv .venv
.venv\Scripts\python -m pip install astraqt-sdk onnxruntime-directml
```

| Python | onnxruntime-directml |
|---|---|
| 3.11, 3.12, 3.13, 3.14 | 1.24.4 |
| 3.10 | 1.23.0 |

- N'installez **qu'un seul** paquet : `onnxruntime-directml` et `onnxruntime` s'écrasent l'un l'autre. Le CPU est dans
  les deux.
- `import onnxruntime` avant `numpy`, `cv2` et `astra_bot` : la bibliothèque cherche sa propre `DirectML.dll` à côté
  d'elle.
- DirectML a besoin de `enable_mem_pattern = False` et du mode séquentiel.
- La solution de repli, c'est le même code avec un autre fournisseur :

```python
import onnxruntime as ort

def session(path):
    options = ort.SessionOptions()
    options.enable_mem_pattern = False
    options.execution_mode = ort.ExecutionMode.ORT_SEQUENTIAL
    for providers in (["DmlExecutionProvider", "CPUExecutionProvider"], ["CPUExecutionProvider"]):
        try:
            return ort.InferenceSession(path, options, providers=providers)
        except Exception:                      # pas de carte graphique avec DirectX 12, ou la mémoire est occupée
            continue
    raise RuntimeError("le modèle ne s'est chargé ni sur la carte graphique ni sur le processeur")
```

Chargez le modèle dans `on_start` : le bot a 20 secondes pour `ready`, donc pas au niveau du module. Un `.venv` ne
convient pas au catalogue : les bots vérifiés tournent sur le Python intégré, mettez-vous donc d'accord avec nous à
l'avance sur les bibliothèques.

## Où vivent les données

- `self.data_dir` — le dossier du bot, écrivez-y ce que vous voulez.
- L'historique, la file, les images remplacées, le journal et la liste des enregistrements appartiennent à l'application
  et vivent à part ; le bot ne les voit pas. Une mise à jour du bot n'y touche pas. Rien de tout cela n'est envoyé où
  que ce soit.
- Les valeurs `secret` sont stockées chiffrées, et le journal affiche `•••` à leur place.
