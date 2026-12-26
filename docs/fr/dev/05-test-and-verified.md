# Bots de test et bots vérifiés

| | De test | Vérifié |
|---|---|---|
| Comment il apparaît | "Bots → My bots → + Add bot" (« Bots → Mes bots → + Ajouter un bot ») | depuis le catalogue Astra, après la vérification |
| Qui peut le lancer | seulement la personne qui l'a ajouté, sur ce PC | tous ceux qui ont accès au bot dans le catalogue |
| Licence | une licence de test, faite sur votre PC, sans le serveur Astra | depuis le serveur Astra |
| Appareils en même temps | 1 | autant que les conditions du bot le permettent |
| Dans l'application | un badge "TEST", un avertissement avant le premier lancement | la marque "Verified by Astra" (« Vérifié par Astra ») |
| Peut être vendu | non | oui |

## Combien de bots de test

| Formule | Bots de test |
|---|---|
| sans abonnement | les bots de test ne tournent pas |
| Basic | 1 |
| Plus | 2 |
| Pro | 3 |
| Max | 5 |

Un bot de test est lié à votre compte et à votre PC. Sur un autre PC, il faut l'ajouter de nouveau, et il y prendra une
place dans la limite. `astra-bot run` ne vérifie pas la formule : c'est un outil de développement.

## La licence dans le code

Il n'y a rien à faire : le SDK accepte et vérifie la licence tout seul. Sans licence valable, le bot s'arrête avec le
code de sortie 2 (`no_licence`). Pour vérifier ce comportement : `astra-bot run --no-ticket`.

La build vérifiée, nous la construisons nous-mêmes à partir de vos sources. Elle n'accepte que les licences du serveur
Astra, elle ne peut donc pas être lancée comme un bot de test pour contourner les conditions du catalogue.
