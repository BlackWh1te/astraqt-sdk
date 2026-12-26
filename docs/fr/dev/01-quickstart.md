# Démarrage rapide

## 1. Installation

Il vous faut Python 3.10 ou plus récent et un téléphone avec le débogage USB activé (ou un émulateur : BlueStacks, LDPlayer, MuMu…).

```powershell
py -m venv .venv
.venv\Scripts\activate
pip install astraqt-sdk          # hors ligne : le fichier .whl du kit développeur (dossier sdk)
astra-bot info                   # version, adb a-t-il été trouvé
astra-bot devices                # votre téléphone doit être à l'état device
```

Le SDK trouve `adb` tout seul : à côté d'Astra Qt, dans le SDK Android, dans le PATH. S'il n'en a pas trouvé,
indiquez-le avec `--adb chemin\vers\adb.exe`.

## 2. Un nouveau bot

```powershell
astra-bot new nick.coin-farm --game com.example.game
```

Vous obtenez un dossier `coin-farm` :

```
coin-farm/
  astra-bot.json   manifeste : nom, réglages, modes, permissions
  main.py          le code du bot
  README.md        description pour les utilisateurs
  templates/       images des boutons à chercher sur l'écran
```

`id` (`nick.coin-farm`) est le nom unique du bot : `auteur.nom`, lettres latines, chiffres, `. - _`.
Le paquet du jeu (`com.example.game`) se voit dans l'adresse de la page du jeu sur Google Play.

## 3. Un modèle de bouton

```powershell
astra-bot shot -o shots\game.png                                   # capture d'écran
astra-bot crop shots\game.png 840 1630 400 120 -o coin-farm\templates\button.png
```

`X Y W H`, c'est le coin supérieur gauche, la largeur et la hauteur du bouton en pixels de la capture.
Paint est pratique pour les lire : posez la souris sur un coin et les coordonnées s'affichent en bas de la fenêtre.
`crop` vous dira la taille de base de la capture : écrivez-la dans `screen` du manifeste et les modèles
s'adapteront alors aux téléphones d'une autre résolution.

## 4. Le code

```python
from astra_bot import Bot, run, vision

class CoinFarm(Bot):
    def loop(self):
        frame = self.device.frame()                       # une image fraîche
        button = vision.find(frame, "templates/button.png")
        if button:
            self.device.tap(button)                       # appuyer au centre de ce qui a été trouvé
            self.status("Appuis", done=self.counter("done", 1))
        self.sleep(self.settings["delay"])                # une pause ; "Stop" l'interrompt aussitôt

if __name__ == "__main__":
    run(CoinFarm)
```

## 5. Le lancer

```powershell
astra-bot run coin-farm                         # Ctrl+C pour arrêter
astra-bot run coin-farm --set delay=0.5 -v      # un réglage et un journal détaillé (print() se voit aussi)
```

## 6. Dans Astra Qt

"Bots" → "My bots" (« Mes bots ») → "+ Add bot" (« + Ajouter un bot ») → choisissez le dossier `coin-farm`. Le bot reçoit
un badge "TEST", le formulaire de réglages du manifeste, le journal et le statut. Bots de test par formule : Basic 1,
Plus 2, Pro 3, Max 5.

## Ensuite

- Ne pas toucher au téléphone et faire tourner le bot sur un enregistrement : [outils](04-tools.md).
- Déboguer avec un modèle d'IA via MCP : [outils → MCP](04-tools.md#mcp).
- Le publier : [publication](06-publishing.md).
