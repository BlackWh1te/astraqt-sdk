# Passer au SDK 1.3.0

## Depuis le SDK 1.2.0

Vous n'avez pas à changer le code : un bot sans le champ `workspace` fonctionne comme avant. Vérifiez ces points.

| Avant | Maintenant |
|---|---|
| `device.touch` répondait `unsupported` | il fonctionne : 10 doigts sur un téléphone dans Astra Qt et sur l'écran de démonstration, 1 via ADB |
| jusqu'à 40 réglages | jusqu'à 120 ; au-dessus de 40 — mettez `"min_host": "1.5.0"` |
| les modèles grandissaient avec le grand côté de l'écran | ils grandissent avec le petit côté, comme l'interface du jeu ; si rien n'est trouvé, l'ancienne méthode est essayée aussi |
| les appuis fonctionnaient dans `on_stop` | ils fonctionnent encore tant que le bot n'a pas de `workspace`. Avec un `workspace`, "Stop" (« Arrêter ») ferme l'entrée aussitôt, et `on_stop` ne sert plus qu'à sauvegarder les données |

Le paquet s'appelle maintenant `astraqt-sdk` ; le code dit toujours `from astra_bot import ...` et la commande est
toujours `astra-bot`. Enlevez d'abord l'ancien : les deux mettent leurs fichiers dans le même dossier, et enlever
l'ancien après casse le nouveau.

```powershell
pip uninstall astra-bot
pip install astraqt-sdk
```

L'ordre du passage : le nouveau SDK → `astra-bot check .` → ajouter `workspace` → le vérifier sur l'écran de
démonstration → le vérifier sur un téléphone. Mettez `"min_host": "1.5.0"` si le bot n'a aucun sens sans les nouveaux
onglets.

Astra Qt 1.4.2 et plus ancien ne connaissent ni `workspace` ni `min_host` : ils démarrent le bot. Vérifiez-le donc aussi
dans le bot (un exemple pour un bot avec une file d'attente, `workspace.series`) :

```python
def on_start(self):
    if not self.series.available:
        self.log.error("Il faut Astra Qt 1.5.0 ou plus récent")
        self.stop()
```

## Depuis un contrôleur externe (votre propre fenêtre ou un panneau web)

| Dans le contrôleur | Dans Astra Qt |
|---|---|
| une page web avec les boutons « Démarrer » et « Arrêter » | l'en-tête de l'espace de travail, pas besoin de code |
| une liste de personnages et leurs portraits | `workspace.collections`, les images dans le paquet ; l'utilisateur peut les remplacer par les siennes |
| des compteurs de victoires et de défaites | jetez-les : avec `self.series`, l'application tient le score |
| un fichier avec les statistiques | "History" → "Import…" (« Historique → Importer… ») : un JSON avec une liste de `matches` (`id`, `result`, `hero`, `started_at`) ; le réimporter ne crée pas de doublons |
| des réglages dans un fichier à vous | `settings` avec `group`, `unit`, `depends_on`, `scopes` |
| un choix de stratégie | `workspace.profiles` + `profiles = {...}` dans la classe du bot |
| votre propre ADB et `minitouch` | `self.device.finger()`, la permission `adb` n'est pas nécessaire |
| l'enregistrement de l'écran | l'onglet "Recordings" (« Enregistrements »), pas besoin de code |
| la capture de fenêtre ou scrcpy | `self.device.frame()`, `screen.max_fps` jusqu'à 30 |
| un journal dans un fichier | `self.log` |

Ce qui n'existe pas encore :

- vos propres onglets avec la disposition que vous voulez : seulement les collections, les champs, les images et les
  boutons du schéma ;
- plus de 30 images par seconde, et des images directement dans la mémoire de la carte graphique ;
- le son du jeu, le presse-papiers, les macros et les questions à l'IA depuis le bot ;
- plusieurs appareils pour un seul bot de test ;
- un enregistrement précis à mieux que 2 secondes : si une autre application couvre le jeu et s'en va en moins de 2 s,
  ces images peuvent se retrouver dans la vidéo ;
- plusieurs doigts par ADB tout nu ;
- travailler en arrière-plan pendant qu'Astra Qt est fermé.
