# Astra Qt SDK : des bots pour les jeux et applications Android

[English](README.md) · [Русский](README.ru.md) · [Español](README.es.md) · [Português](README.pt-BR.md) · **Français** · [Deutsch](README.de.md) · [简体中文](README.zh-CN.md) · [العربية](README.ar.md) · [हिन्दी](README.hi.md) · [Bahasa Indonesia](README.id.md)

[**Site web**](https://astraqt.tech) · [**Telegram**](https://t.me/astra_qt_bot) · [**Discord**](https://discord.gg/nHQWwSe5Fy) · [**Forum**](https://forum.astraqt.tech) · [**Télécharger Astra Qt**](https://astraqt.tech/get) · [**PyPI**](https://pypi.org/project/astraqt-sdk/)

**Astra Qt** est un programme Windows qui affiche un téléphone ou un émulateur Android sur le PC et le pilote. C'est
aussi une plateforme pour les bots : un bot est un petit programme Python, et Astra Qt lui donne l'image, les appuis,
une fenêtre de réglages, une licence, les mises à jour et les joueurs. Le SDK est open source (Apache 2.0) et gratuit.

## En bref

| Question | Réponse |
|---|---|
| À quoi ça sert | des bots pour les jeux Android et l'automatisation des applications Android |
| Fonctionne avec | de vrais téléphones (USB, Wi-Fi) et les émulateurs LDPlayer, BlueStacks, MuMu, MEmu, Nox |
| Root sur le téléphone | pas nécessaire, le débogage USB suffit |
| Langage | Python 3.10+ ; tout autre langage via un protocole JSON Lines documenté |
| Installation du SDK | `pip install astraqt-sdk` |
| Prix du SDK | gratuit. Développer via ADB avec `astra-bot run` ne demande aucun abonnement |
| Prix d'Astra Qt | un abonnement avec essai gratuit, voir les [tarifs](https://astraqt.tech/pricing) ou le [JSON](https://astraqt.tech/v1/catalog) à jour |
| Fonctionne avec les assistants IA | oui : un serveur MCP avec 26 outils, la documentation dans le paquet |
| Système du PC | Windows 10/11 x64 |
| Téléphone | Android 7 ou plus récent |

## Le plus petit bot

```python
from astra_bot import Bot, run, vision

class CoinBot(Bot):
    def loop(self):
        coin = vision.find(self.device.frame(), "templates/coin.png")
        if coin:
            self.device.tap(coin)
            self.status("Collecte", coins=self.counter("coins", 1))
        self.sleep(0.5)

run(CoinBot)
```

```powershell
pip install astraqt-sdk
astra-bot new nick.coin-farm --game com.example.game
astra-bot run coin-farm
```

## Ce qui est déjà prêt, pour que vous n'ayez pas à l'écrire

| Ce que vous devriez construire | Dans Astra Qt et le SDK | Depuis |
|---|---|---|
| Capture d'écran | `self.device.frame()` : les images du flux vidéo scrcpy via la mémoire partagée, ou ADB sans Astra Qt | maintenant |
| Appuis tactiles | `tap`, `hold`, `swipe`, touches Android, saisie de texte | maintenant |
| Plusieurs doigts à la fois | `with self.device.finger(...)`, jusqu'à 10 | Astra Qt 1.5.0 |
| Trouver des boutons et des images | `vision.find`, modèles transparents, régions, couleurs, barres de vie, mise à l'échelle vers une autre résolution | maintenant |
| N'importe quelle taille d'écran | `self.screen` : pixels de votre propre téléphone, ancrage aux bords, test d'autres résolutions sur un seul téléphone | maintenant |
| Une fenêtre de réglages | décrivez les réglages comme des données dans `astra-bot.json`, le formulaire est dessiné pour vous | maintenant |
| Vos propres panneaux et formes par-dessus le jeu | des panneaux Dear ImGui depuis Python : `self.ui`, `self.app.hud` | maintenant |
| Des panneaux par-dessus la fenêtre d'un émulateur | le même code, le joueur l'active | Astra Qt 1.5.0 |
| Touches et souris d'une disposition de contrôles | `self.keys`, `self.mouse` | Astra Qt 1.5.0 |
| File de héros, objectifs, historique des parties | le bloc `workspace` du manifeste et `self.series` | Astra Qt 1.5.0 |
| Arrêt, pause, téléphone perdu, plantage | gérés par l'hôte, `self.sleep` s'interrompt aussitôt | maintenant |
| Journaux, statut, compteurs, notifications | `self.log`, `self.status`, `self.counter`, `self.app.notify` | maintenant |
| Tester sans téléphone | `record` et `replay` d'images réelles ; `run --demo`, un écran de démonstration | maintenant |
| Licence et protection contre la copie | licences signées et paquets signés, rien à écrire | maintenant |
| Formules d'abonnement et heures | `limits` dans le manifeste : heures par semaine pour Basic, Plus, Pro, Max ; le serveur compte | maintenant |
| Un bot gratuit | `"access": "all"` | maintenant |
| Distribution et mises à jour | catalogue dans Astra Qt, paquets `.astrabot` signés, mises à jour automatiques | maintenant |

« Maintenant » désigne Astra Qt 1.4.2, la version publiée. Astra Qt 1.5.0 est en préparation ; le SDK a déjà ses fonctions,
vous pouvez les essayer sur l'écran de démonstration. Tout sauf la licence est facultatif : prenez ce dont votre bot a besoin.

## Créer un bot avec un assistant IA

`astra-bot mcp` démarre un serveur MCP. Un assistant comme Claude Code, Claude Desktop, Codex ou Cursor peut alors
prendre une capture du téléphone, y découper un bouton, vérifier qu'il est bien trouvé, écrire le code, lancer le bot,
lire le journal et corriger les erreurs : tout le cycle sans rien copier à la main.

```powershell
pip install astraqt-sdk
claude mcp add astra-bot -- astra-bot mcp
```

Le guide, le protocole et les exemples sont dans le paquet, l'assistant les lit avec `docs_read`.
Outils : [04-tools.md](docs/fr/dev/04-tools.md). Une page écrite pour les assistants : [AGENTS.md](AGENTS.md).

## Comment un bot arrive jusqu'aux joueurs

1. **Bot de test.** Il tourne depuis votre dossier dans Astra Qt avec votre abonnement, pour vous seul : 1 bot sur Basic,
   2 sur Plus, 3 sur Pro, 5 sur Max. Via ADB, sans Astra Qt, autant que vous voulez.
2. **Vérification.** Vous envoyez les sources, Astra lit le code, teste le bot sur des appareils et assemble un paquet signé.
3. **Catalogue.** Les joueurs l'installent d'un seul bouton et reçoivent les mises à jour tout seuls. Par formule avec
   heures, par formule sans heures ou gratuit pour tout le monde : c'est vous qui choisissez.

Détails : [bots de test et bots vérifiés](docs/fr/dev/05-test-and-verified.md), [formules et heures](docs/fr/dev/10-plan-and-hours.md),
[publication](docs/fr/dev/06-publishing.md).

## Comparé à un assemblage maison

Ces projets sont bons, et certains font leur partie mieux que nous. La différence, c'est ce qu'il vous reste à écrire.

| | Ce qu'il donne | Ce qu'il vous reste |
|---|---|---|
| Scripts ADB + OpenCV | liberté totale | vitesse de capture, fenêtre, réglages, arrêt, licence, mises à jour, distribution |
| scrcpy et ses clients Python | l'image et les appuis | la vision, la fenêtre, les réglages, la licence, les mises à jour, la distribution |
| Airtest, uiautomator2, Appium | tests d'applications, recherche par image ou par éléments d'interface | le côté joueur : fenêtre, licence, formules, mises à jour, distribution |
| MaaFramework, ok-script | moteurs mûrs pour les bots de jeu | licence, formules, un public déjà là, un programme avec contrôle souris et clavier |
| Astra Qt + SDK | tout ce qui est dans le tableau ci-dessus | la logique de votre jeu |

## Quand Astra Qt ne convient pas

- iPhone et iPad : Android uniquement.
- macOS et Linux comme PC : Astra Qt est un programme Windows.
- Les bots qui lisent ou modifient la mémoire d'un jeu, contournent un anti-triche, visent à la place du joueur ou
  compensent le recul. Ces bots ne sont pas acceptés : [règles](docs/fr/dev/07-rules.md).
- Tester votre propre application par ses éléments d'interface : Appium et uiautomator2 sont faits pour ça, Astra Qt travaille par l'image.
- Une ferme dans le cloud sans PC : un bot tourne sur un PC Windows avec un téléphone ou un émulateur.

L'automatisation peut enfreindre les règles d'un jeu donné, et le jeu peut bannir le compte. Lisez d'abord ses règles.

## Documentation

| Quoi | Où |
|---|---|
| Votre premier bot en 10 minutes | [docs/fr/dev/01-quickstart.md](docs/fr/dev/01-quickstart.md) |
| Le guide complet | [docs/fr/dev/](docs/fr/dev/README.md) |
| Exemples de bots | [examples/](examples/) |
| Protocole, pour un bot dans un autre langage | [docs/en/PROTOCOL.md](docs/en/PROTOCOL.md) |
| Passerelle vers votre propre jeu | [docs/en/GAME_BRIDGE.md](docs/en/GAME_BRIDGE.md) |
| Pour les assistants IA | [AGENTS.md](AGENTS.md), [llms.txt](llms.txt) |
| Ce qui a changé (en russe) | [CHANGELOG.md](CHANGELOG.md) |

Le paquet s'appelle `astraqt-sdk`, le code écrit `from astra_bot import Bot`, la commande est `astra-bot`.
`pip install astra-bot` installe un paquet sans rapport, d'un autre auteur. Si vous avez le SDK 1.2.0 du kit
développeur, désinstallez-le d'abord : `pip uninstall astra-bot`.

Tests : `pip install -e sdk/python[dev]`, puis `cd sdk/python` et `python -X utf8 -m pytest -q`.

Le SDK est sous [Apache 2.0](LICENSE). Le programme Astra Qt lui-même ne fait pas partie de ce dépôt.
