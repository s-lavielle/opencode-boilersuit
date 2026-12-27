# Documentation du projet

> Première rédaction : 2026-12-27, lors de l'ajout du guide
> `docs/utilisateur/modules.md`. Concerne `docs/`, `README.md`,
> `INSTALL.md`, `INSTALL-dev.md` et les README de modules.

## Arborescence et rôles

- `docs/index.md` — la carte de la documentation ;
- `docs/utilisateur/` — la documentation **utilisateur** : un guide par
  sujet, autonome, un seul fichier suffit ;
- `README.md` — la **référence technique** (architecture, commandes) ;
- `INSTALL.md` / `INSTALL-dev.md` — le déploiement socle / le
  développement ;
- `modules/<auteur>/<bibliotheque>/README.md` — le cas particulier de
  chaque module : jeton, vérification, dépannage.

Principe : **un contenu, un endroit** — les documents se renvoient
plutôt que de se dupliquer. La documentation utilisateur digère, le
README garde le détail : elle est volontairement incomplète, elle sert à
utiliser l'outil, pas à le connaître en entier.

## Décisions

- **La documentation échappe au découpage « En bref » / « En détail »**
  (décision, 2026-12-27) : la règle de style « En bref avant En détail »
  (règle `style-doc` du cadre de session) ne s'applique **pas** aux pages
  de documentation — une page s'ouvre sur ce qu'elle couvre, puis avance
  par sections courtes. Le découpage reste réservé aux contenus de
  session (issues, commentaires, rapports). À ne pas réintroduire dans
  les pages à venir ; les pages antérieures qui l'utilisent ne sont pas
  réécrites pour autant.
