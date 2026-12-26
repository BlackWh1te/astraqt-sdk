# Des bots pour Astra Qt — guide du développeur

English: [English version](../../en/dev/README.md)

Astra Qt est une application pour jouer aux jeux de téléphone sur un PC, et c'est aussi une **boîte à outils pour les
développeurs de bots**. Tout ce que l'application sait faire (flux d'écran rapide, appuis, profils de touches,
enregistrement, vos propres panneaux) est ouvert à votre bot par le moteur. Vous n'écrivez que la logique : quoi chercher
sur l'écran et où appuyer.

## Par où commencer

1. [Démarrage rapide](01-quickstart.md) — votre premier bot en 10 minutes.
2. [Le manifeste astra-bot.json](02-manifest.md) — nom, réglages, modes, permissions.
3. [API du bot](03-api.md) — `self.device`, `vision`, `self.app`, le statut, les événements, l'arrêt.
4. [Outils](04-tools.md) — captures d'écran, modèles, enregistrements, lancement sans téléphone, MCP pour les modèles d'IA.
5. [Bots de test et bots vérifiés](05-test-and-verified.md) — licences, limites des formules.
6. [Publication](06-publishing.md) — comment entrer dans le catalogue et gagner de l'argent.
7. [Règles](07-rules.md) — ce qui est autorisé et ce qui ne l'est pas.
8. [Erreurs des outils](08-errors.md) — codes d'erreur MCP : ce qu'ils veulent dire et quoi faire.
9. [Panneaux de bot](09-ui.md) — votre propre fenêtre avec des interrupteurs et un journal dans Astra Qt, plus des formes de débogage.
10. [L'abonnement du joueur](10-plan-and-hours.md) — formule, heures et niveaux : quoi donner sur Basic, Plus, Pro et Max.
11. [L'espace de travail](11-workspace.md) — les héros, la file d'attente, les objectifs, l'historique, deux doigts, l'écran de démonstration, un réseau de neurones dans un `.venv`.
12. [Passer au SDK 1.3.0](12-migration-1.3.md) — depuis l'ancien SDK et depuis votre propre contrôleur.
13. [Un seul bot pour tous les écrans](13-any-screen.md) — `self.screen` : les coordonnées de votre téléphone sur l'écran de n'importe quel joueur.

Si vous faites votre propre jeu, il y a [Astra Game Bridge](../../en/GAME_BRIDGE.md) : le bot reçoit l'état du monde
directement depuis le jeu. Le protocole pour les bots écrits dans d'autres langages est [PROTOCOL.md](../../en/PROTOCOL.md) et
[WORKSPACE.md](../../en/WORKSPACE.md).

## Comment ça marche

```
 Votre bot (Python + SDK)  ⇄  Astra Qt (ou astra-bot run)  ⇄  téléphone / émulateur
        logique               images, appuis, licence,        jeu
                              réglages, journal, statut
```

Un bot est un processus séparé. Astra Qt le démarre, lui donne les images de l'écran et effectue les appuis, affiche le
formulaire de réglages, le journal et le statut, et arrête le bot quand on appuie sur le bouton. Le bot ne voit jamais
vos mots de passe ni vos jetons Astra.

## État actuel

| Partie | Prêt |
|---|---|
| le SDK `astra_bot`, la commande `astra-bot`, le lancement via ADB, les enregistrements, le MCP | oui |
| la page "Bots" dans Astra Qt (bots de test et bots vérifiés) | oui, Astra Qt 1.3.0 et plus récent ; les panneaux de bot — 1.3.1 et plus récent ; l'espace de travail — 1.5.0 |
| le catalogue dans Astra Qt | oui, Astra Qt 1.4.2 et plus récent |
| [les demandes sur le site](https://astraqt.tech/en/developers/submit) | oui |

Vous pouvez aussi développer et vérifier un bot sans Astra Qt, avec `astra-bot run` : il se comporte exactement comme
Astra Qt (même protocole, même licence de test, mêmes contrôles sur les appuis).
