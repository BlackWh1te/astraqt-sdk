# Règles

Ces règles sont vérifiées quand vous publiez. Un bot de test, c'est votre propre code sur votre propre PC, mais il vaut
mieux suivre les règles dès le début : sinon, le bot ne sera pas accepté dans le catalogue.

## Interdit

- Lire ou modifier la mémoire des processus, s'injecter dans les jeux et les applications (injection, hooks),
  contourner les anti-triche et les protections des jeux.
- Donner un avantage injuste sur les autres joueurs dans un mode compétitif : aimbots, surlignage des adversaires,
  anti-recul et compagnie. Un bot qui joue tout le jeu à la place de l'utilisateur contre d'autres personnes (cartes,
  jeux de plateau) est accepté : sa carte indique que le jeu peut bannir le compte.
- Faire des achats avec de l'argent réel, confirmer des paiements, dépenser la monnaie premium sans que l'utilisateur
  l'ait explicitement autorisé.
- Écrire aux autres joueurs au nom de l'utilisateur, envoyer du spam.
- Lire les mots de passe, les cookies ou les fichiers de l'utilisateur hors du dossier du bot ; envoyer les données de
  l'utilisateur quelque part à son insu.
- Télécharger et exécuter du code depuis internet, cacher du code (obfuscation, morceaux chiffrés).
- Intercepter le clavier et la souris du PC (le bot a un téléphone — travaillez avec).

## Obligatoire

- Ne faire que ce que disent la description et le README.
- Ne prendre que les permissions dont vous avez besoin ; expliquer `adb` et `network` dans la demande.
- S'arrêter proprement : `self.sleep` au lieu de `time.sleep`, pas de boucles sans fin sans pauses.
- Se souvenir que l'automatisation peut enfreindre les règles d'un jeu donné. La responsabilité de l'usage d'un bot
  revient à la personne qui l'utilise, mais nous ne publions pas de bots qui nuisent aux autres joueurs.
