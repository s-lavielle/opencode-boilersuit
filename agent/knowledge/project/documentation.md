# Documentation du projet

> Première rédaction : 2026-12-27, lors de l'ajout du guide
> `docs/utilisateur/modules.md`. Concerne `docs/`, `README.md`,
> `INSTALL.md`, `INSTALL-dev.md` et les README de modules.

## Arborescence et rôles

- `README.md` — l'**entrée** : philosophie de l'outil, carte des guides
  (parcours de lecture, sommaire) et **référence technique**
  (architecture, configuration, modules) ;
- `docs/index.md` — l'entrée du répertoire `docs/` ;
- `docs/commandes.md` — la **référence des commandes** `boilersuit` :
  syntaxe, familles, exemples ;
- `docs/utilisateur/` — la documentation **utilisateur** : un guide par
  sujet, autonome, un seul fichier suffit (`index.md` pour la carte) ;
- `INSTALL.md` / `INSTALL-dev.md` — le déploiement socle / le
  développement ;
- `modules/<auteur>/<bibliotheque>/README.md` — le cas particulier de
  chaque module : jeton, vérification, dépannage.

Principe : **un contenu, un endroit** — les documents se renvoient
plutôt que de se dupliquer. La documentation utilisateur digère, le
README garde le détail : elle est volontairement incomplète, elle sert à
utiliser l'outil, pas à le connaître en entier.

## Décisions

- **Un seul `README.md`, à la racine** (décision, 2026-12-28) :
  `docs/utilisateur/README.md` disparaît, remplacé par un `index.md` de
  navigation ; sa philosophie de l'outil et sa carte des guides sont
  réintégrées dans le `README.md` de la racine. Le détail des commandes
  quitte le README pour `docs/commandes.md`, pour garder le README
  compact : les concepts restent au README, la syntaxe et les exemples
  vivent dans la page des commandes.
- **La documentation échappe au découpage « En bref » / « En détail »**
  (décision, 2026-12-27) : la règle de style « En bref avant En détail »
  (règle `style-doc` du cadre de session) ne s'applique **pas** aux pages
  de documentation — une page s'ouvre sur ce qu'elle couvre, puis avance
  par sections courtes. Le découpage reste réservé aux contenus de
  session (issues, commentaires, rapports). À ne pas réintroduire dans
  les pages à venir ; les pages antérieures qui l'utilisent ne sont pas
  réécrites pour autant.
