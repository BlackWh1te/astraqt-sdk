# Un seul bot pour tous les écrans

Vous avez un téléphone et les joueurs en ont beaucoup : 19,5:9, 20:9, 16:9, tablettes, émulateurs. `self.screen`
transforme vos coordonnées et vos modèles vers l'écran du joueur. C'est facultatif : `self.device` et `vision`
fonctionnent comme avant.

Il vous faut le SDK 1.3.0. Il marche aussi dans l'Astra Qt 1.4.2 publié, mais celui-ci porte le SDK 1.2.0 à l'intérieur :
installez le nouveau dans le dossier du bot, `py -m venv .venv` et `.venv\Scripts\pip install astraqt-sdk`.

## Pourquoi un bot casse

Un jeu n'étire pas l'image. Un bouton garde sa taille et se tient à son propre bord : "Play" (« Jouer ») dans le coin en
bas à droite, la table au centre. Sur un écran plus long, la distance entre eux est différente, et les coordonnées de
votre téléphone tombent à côté.

## Comment s'en servir

1. Notez la taille de **votre** capture d'écran (`astra-bot shot` l'affiche) :

```json
"screen": { "base_width": 1440, "base_height": 3120, "orientation": "portrait" }
```

2. Découpez les modèles. `crop` retient à côté d'eux, dans `templates/places.json`, d'où vient chacun :

```powershell
astra-bot crop shots\game.png 1040 2800 340 220 -o templates\play.png
```

3. Dans le code, utilisez `self.screen` au lieu de `vision` et `self.device` :

```python
def loop(self):
    if self.screen.tap_template("templates/play.png"):       # le SDK connaît l'échelle et l'endroit
        self.status("En jeu")
    self.screen.tap(1290, 2950, anchor="bottom right")       # pixels de votre capture
    self.screen.swipe((200, 2900), (720, 1560))              # une carte de la main vers la table
    self.sleep(0.5)
```

| Appel | Ce qu'il fait |
|---|---|
| `find(template, threshold=0.85, region=None)` | trouver un modèle : d'abord là où il a été découpé, puis sur tout l'écran ; `Match` ou `None` |
| `wait_for(template, timeout=10)`, `tap_template(template, timeout=0)` | l'attendre ; le trouver et appuyer |
| `tap(x, y)`, `hold(x, y, ms=600)`, `swipe(from, to, ms=300)` | les nombres sont des pixels de votre capture, `Match` et `Point` sont des endroits déjà trouvés |
| `frame()` | l'image en pixels de votre capture : 1080×2400 avec une base de 1440×3120 ressemble à 1440×3200 |
| `region(x, y, w, h)`, `point(x, y)` | où cette zone ou ce point se trouvent sur l'écran du joueur, pour `frame().crop(...)` |
| `to_device(x, y)` | des fractions pour `self.device`, par exemple `with self.device.finger(0, self.screen.to_device(300, 2700)):` |
| `size` | la taille de l'écran du joueur dans vos pixels |

Ce que `self.screen` a trouvé, appuyez dessus avec `self.screen.tap`, et ce que `vision` a trouvé sur une image
ordinaire, avec `self.device.tap`.

## Les ancres

`anchor` dit à quel bord le bouton se tient : `left`, `right`, `top`, `bottom`, `center` et `stretch` (une place en
pourcentage), par exemple `"bottom right"`. Sans lui, le SDK prend le bord le plus proche et compte le tiers du milieu de
l'écran depuis le centre. C'est une supposition, le plus souvent la bonne. Si un bouton est décalé sur un autre écran,
écrivez `anchor` vous-même : dans l'appel, ou au découpage, `astra-bot crop ... --anchor "bottom right"`.

## L'échelle du jeu : screen.scale

| Valeur | Quand |
|---|---|
| `"short"` (pareil que sans le champ) | la taille des boutons suit le côté court ; convient à la plupart des jeux |
| `"width"`, `"height"` | elle suit la largeur ou la hauteur : se voit sur les tablettes |
| un nombre de 0 à 1 | entre les deux, comme Match dans Unity : 0 c'est la largeur, 1 c'est la hauteur |
| `"auto"` | le SDK mesure l'échelle sur le premier modèle qu'il trouve et la retient pour cet écran |

## Comment vérifier d'autres écrans

**Sur votre propre téléphone.** Le téléphone montre un écran d'une autre taille pour un moment, et le jeu dispose ses
boutons comme le joueur les voit :

```powershell
astra-bot shot --screen 1080x2400 -o shots\20x9.png
astra-bot run . --screen 720x1600
```

`astra-bot` demande avant de changer quoi que ce soit et remet l'ancien écran à la fin. Si le câble s'est débranché
avant, le lancement suivant avec `--screen` ou `astra-bot screen reset` le remet. Les écrans les plus courants sont
`1080x2400`, `1080x2340`, `720x1600`, `1440x3120`, les émulateurs `1080x1920` et `720x1280`, la tablette `1600x2560`.

Sur realme, OPPO et OnePlus, activez d'abord "Disable permission monitoring" (« Désactiver la surveillance des
permissions ») dans les options pour les développeurs, sur Xiaomi "USB debugging (Security settings)" (« Débogage USB
(réglages de sécurité) »).

**Avec des captures d'écran.** Rassemblez dans un dossier des captures venues de différents téléphones, par exemple de
joueurs :

```powershell
astra-bot screens shots .
```

La commande montre quel modèle a été trouvé sur quelle capture, et où. Une capture étirée à une autre taille dans un
éditeur d'images ne convient pas : le vrai jeu disposerait les boutons autrement.

## Si un écran ne convient pas du tout

Écrivez les proportions que le bot sait faire, le côté long sur le côté court :

```json
"screen": { "base_width": 1440, "base_height": 3120, "aspect": [1.77, 2.4] }
```

Sur un autre écran, le bot ne démarre pas et dit pourquoi tout de suite, au lieu de s'arrêter au milieu d'une partie.

## Faire passer un bot écrit pour un seul téléphone

1. Écrivez `base_width` et `base_height` de votre téléphone.
2. Du code qui lit les pixels lui-même : utilisez `frame = self.screen.frame()`. Sur votre téléphone, l'image reste la même.
3. Les appuis par numéros : `self.device.tap(x, y)` → `self.screen.tap(x, y)`. Les zones : `self.screen.region(x, y, w, h)`.
4. Vérifiez `--screen 1080x2400` et `--screen 720x1600`, et mettez `anchor` là où ça tombait à côté.
5. Votre propre `wm size` dans le bot n'est plus nécessaire : l'écran du joueur reste tel quel.

## Ce que self.screen ne sait pas faire

- Une autre disposition : si le jeu montre d'autres boutons sur une tablette, il vous faut des modèles à eux.
- Les toutes petites images : sur 720×1600, un chiffre fait la moitié de la taille qu'il a sur 1440×3120 et peut être
  illisible. Vérifiez sur `720x1600`.
- La rotation : un bot pour un écran en portrait ne fonctionne pas sur un écran en paysage.

Exemple : [examples/any-screen](../../../examples/any-screen/).
