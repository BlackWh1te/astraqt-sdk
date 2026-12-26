# L'abonnement du joueur : formule et heures

Le bot sait quel abonnement Astra Qt le joueur a et décide quoi lui donner avec. Les heures de parties sont comptées par
le **serveur Astra**, vous n'avez pas à écrire de compteur.

## Payant, ou gratuit pour tout le monde

Seule la licence est obligatoire : un bot vérifié démarre avec l'autorisation du serveur Astra, et le SDK s'en occupe
tout seul. Le reste dépend de vous :

| Comment | Ce qu'il faut écrire dans `astra-bot.json` | Qui peut le lancer |
|---|---|---|
| par formule, avec des heures | `limits`, voir plus bas | les formules de `limits.plans` tant qu'il reste des heures |
| par formule, sans heures | rien | n'importe quelle formule payante |
| gratuit pour tout le monde | `"access": "all"` | tous ceux dont Astra Qt est actif, l'essai compris |

`access`, c'est ce que vous demandez dans le catalogue : quand le bot est publié, nous le copions sur le serveur, comme
`limits`.

## Des valeurs différentes pour des formules différentes

```python
steps = self.plan.choose({"basic": 10, "plus": 25, "pro": 50, "max": 1000})
```

Les formules sont `basic`, `plus`, `pro`, `max`. S'il en manque une, la formule juste en dessous est utilisée. Quand la
formule est inconnue ou qu'il n'y en a pas encore (un Astra Qt plus ancien, un lancement de test), c'est la **plus
petite** des valeurs listées qui est utilisée : le bot ne promet jamais plus qu'il ne peut donner.

## Les heures et les niveaux

Les limites vivent dans `astra-bot.json`. Quand le bot est publié, nous les copions sur le serveur ; après ça, elles
peuvent être changées sans mise à jour du bot.

```json
"limits": {
  "levels": [{"id": "high", "title": "High"}, {"id": "xhigh", "title": "X-High"}, {"id": "max", "title": "Max"}],
  "plans": {
    "basic": {"hours": 48, "level": "high", "extra_level": "xhigh", "extra_hours": 10},
    "plus":  {"hours": 84, "level": "xhigh", "extra_level": "max", "extra_hours": 10},
    "max":   {"hours": null, "level": "max"}
  }
}
```

| Champ | Ce que ça veut dire |
|---|---|
| `levels` | les niveaux du plus faible au plus fort. Omettez-le si vous n'en avez pas, alors `level` n'est pas nécessaire non plus |
| `hours` | heures par semaine sur `level` et en dessous, `null` veut dire sans limite |
| `extra_level`, `extra_hours` | des heures sur un niveau au-dessus. Un compteur à part, **en plus** de `hours` |
| `unit` | `match` (les heures ne sont comptées que pendant une partie) ou `time` (tout le temps où le bot travaille). `match` si omis |

Une formule qui n'est pas dans `plans` ne reçoit pas le bot. La semaine compte à partir du début de l'abonnement, rien
n'est reporté.

## Une partie

```python
from astra_bot import NoHours

def loop(self):
    table = self.find_table()               # l'attente n'est pas comptée
    with self.play(self.settings["level"]) as game:
        self.play_match(table, game.level)  # le niveau que la formule donne
```

- `self.play(level)` demande un laissez-passer au serveur et attend la réponse. Les heures sont comptées jusqu'à la fin
  du bloc `with`.
- `game.level` peut être plus bas que ce que le joueur a demandé : jouez dessus.
- Si les heures s'épuisent pendant une partie, finissez-la. Le serveur n'autorisera pas la suivante.
- Demandez le laissez-passer **avant** de vous asseoir à la table : sinon le bot prend une place et ne peut pas jouer.

Quand il n'y aura plus de nouvelle partie, `self.play()` lève `NoHours`. Vous pouvez l'ignorer : le bot s'arrête tout
seul et montre la raison au joueur. S'il faut finir quelque chose d'abord :

```python
try:
    game = self.play("max")
except NoHours as stop:
    self.log.info(stop.message)   # un texte pour le joueur
    self.leave_lobby()
    raise
```

`stop.code` : `no_hours` veut dire que les heures sont épuisées, `refused` que le serveur a fermé l'accès (l'abonnement
est fini, par exemple), `offline` que le serveur n'a pas répondu en une minute.

## Ce qu'il reste

`self.plan.left` et `self.plan.extra_left` sont les secondes d'heures ordinaires et celles du niveau au-dessus, `None`
veut dire sans limite. `self.plan.week_ends` est le moment où de nouvelles heures arrivent, `self.plan.until` est la fin
de l'abonnement.

## L'essayer sur votre propre PC

Vous n'avez pas besoin d'abonnement pour cela, le SDK joue le rôle du serveur :

```
astra-bot run --plan basic              comme un joueur avec Basic
astra-bot run --plan basic --left 5     il reste 5 minutes : voyez comment le bot s'arrête
```

Une build vérifiée ne peut pas être lancée comme ça : elle n'écoute que le serveur Astra.
