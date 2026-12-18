# Glossaire des règles et skills

> Première rédaction : 2026-12-11. Glossaire du vocabulaire de travail
> porté par les assets (règles, skills, modules) d'opencode-boilersuit.

## En bref

Ce glossaire fixe le sens des mots que les **règles et skills** emploient
pour donner des consignes à l'agent : *rapatriement*, *péremption*,
*distillation*, *friction*, *phase longue*… Ces termes reviennent d'un asset
à l'autre ; mal compris, ils font appliquer la mauvaise conduite.

Il ne recoupe pas [docs/concepts.md](docs/concepts.md) — le glossaire des
**notions du projet** (poste de travail, assets, profils, settings,
worktrees). Les notions déjà documentées là-bas n'apparaissent ici qu'en
**renvoi** ; un contenu, un endroit.

## En détail

Les entrées sont classées par ordre alphabétique. Chaque définition cite le
fichier où le terme est employé.

| Terme | Définition |
|---|---|
| **Amendement** | Choix explicite de l'utilisateur tracé pendant une distillation (cible, contenu, conséquence), par opposition au marqueur `[ref]` qui rattache un point à une source. *Source : `modules/s-lavielle/skill-distiller/rules/session-distillation.md`.* |
| **Asset** | Renvoi : notion définie dans [docs/concepts.md](docs/concepts.md) §2 (module, skill, règle, fragment de settings ; socle, activation, dépendances). |
| **Balayage** | Suppression automatique des worktrees de **lots livrés**, déclenchée aux moments d'action (`worktree add`, `worktree close`, `worktree release`) ; jamais pendant une fenêtre ni avec un verrou tenu. *Source : `skills/worktrees-modele/SKILL.md`.* |
| **Bascule (du code servi)** | Faire pointer le webroot servi sur un worktree pour y tester du code (`webtest activate`), puis revenir à l'état initial (`restore`). *Sources : `README.md`, `rules/pilotage-session.md`.* |
| **Branche de travail** | Renvoi : [docs/concepts.md](docs/concepts.md) §6. Le clone git principal du projet et la branche extraite : base des worktrees, **pas un lieu de travail** (sauf fenêtre ou exception déclarée). Elle se **déclare** (jamais déduite) et se contrôle au démarrage de session (propreté de l'arbre). *Sources : `modules/boilersuit/project-runner/rules/worktrees.md`, `skills/worktrees-modele/SKILL.md`, `rules/provenance-branches.md`.* |
| **Branche source** | Dans une fusion, la branche qui est **apportée** dans une autre — le `<source>` de `Merge branch '<source>' into '<cible>'` — par opposition à la **branche cible** (ou branche de destination), qui reçoit le travail. Sur une MR ou une PR : la branche source porte le lot, la cible est celle qu'on met à jour. Ne pas confondre avec la **provenance** (local / origin) : source/cible dit le sens de la fusion, provenance dit où la ref vit. *Source : `skills/tickets-non-livres/SKILL.md`.* |
| **Bundle** (`bundle: true`) | Marque d'une règle d'ouverture ou de conduite de session, livrée en permanence par le champ `instructions` du `opencode.jsonc` — indépendamment des profils, et jamais deux fois. Une règle ni `bundle: true` ni portée par un profil n'est chargée nulle part. *Sources : `README.md`, `rules/profils-session.md`.* |
| **Découpage (des commits)** | Répartition du travail en commits cohérents. Découpage **et** contenu sont validés par l'utilisateur avant tout commit ; une demande générale (« livre », « mets à jour ») ne vaut jamais approbation. *Source : `rules/commits.md`.* |
| **Distillation (de sources)** | Production d'un skill nouveau par digestion de sources — jamais de copie — en cinq étapes validées par l'humain, avec traçabilité de chaque point (source `[ref]` ou amendement). *Source : `modules/s-lavielle/skill-distiller/rules/session-distillation.md`.* |
| **Distiller (une friction)** | Promouvoir un problème récurrent en règle, test ou check : le même problème deux fois, ou 2 à 3 déblocages humains sur le même thème. Ne pas confondre avec la **distillation de skills**. *Source : `rules/frictions.md`.* |
| **Errata** | Correction d'un cas particulier dans les guides. Un principe général, lui, n'est promu qu'après **ratification**. *Sources : `rules/frictions.md`, `skills/maj-knowledge/SKILL.md`.* |
| **Étiquette** | Mot-clé court attaché à un objet, selon le contexte : étiquette de **friction** (`doc-gap`, `human-correction`, `brittle-test`, `missing-test`, `inconsistent-impl`, `stale-todo`, `principle-violation`, `duplication`) ; étiquette de **rendu** skill-distiller (`fiche`, `synthese-brute`…) ; ou tag d'**avancement** d'un ticket. *Sources : `rules/frictions.md`, `modules/s-lavielle/skill-distiller/rules/session-distillation.md`, `modules/zereight/mcp-gitlab/rules/session-gitlab.md`.* |
| **Fenêtre (de travail)** | Renvoi : [docs/concepts.md](docs/concepts.md) §6. Période où le worktree est rapatrié dans la branche de travail, sous verrou. À ne pas confondre avec le worktree lui-même. Skills : `ouvrir-fenetre` / `liberer-fenetre`. |
| **Fermeture (de dépendances)** | Ensemble des assets tirés par un profil ou un asset, dépendances comprises : « la charge d'un profil est la fermeture de dépendances de ses assets ». *Sources : [docs/concepts.md](docs/concepts.md) §3, `docs/developpeur/activation-assets.md`.* |
| **Fiche d'usage** | Documentation d'un **outil inhabituel** (commande qu'on ne peut pas deviner) dans `agent/knowledge/project/` : à quoi il sert, quand l'utiliser, un exemple sûr à copier-coller, l'aide, et où il s'exécute (conteneur `app`, verrou…). *Source : `rules/outils-inhabituels.md`.* |
| **Fichiers d'échange** | Fichiers éphémères d'échange (briefs, patches, exports, captures) déposés dans le **répertoire d'échange** du projet, un sous-répertoire par jour (`<répertoire d'échange>/<AAAA-MM-JJ>/`, défaut `tmp`) ; signalés avec leur chemin complet, jamais promus en contenu projet. *Source : `rules/fichiers-echange.md`.* |
| **Friction** | Renvoi : [docs/concepts.md](docs/concepts.md) §5. Frottement de session (abstraction confuse, hypothèse fausse, test fragile, correction humaine) capturé dans la sauvegarde de contexte, puis **distillé** quand il revient. *Source : `rules/frictions.md`.* |
| **Jeton** | Chaîne retournée par la réserve du verrou (`webtest reserve`), exigée par toute commande verrouillée ; à conserver jusqu'à la libération. *Sources : `modules/boilersuit/project-runner/rules/worktrees.md`, `skills/ouvrir-fenetre/SKILL.md`.* |
| **Libération** | Renvoi : [docs/concepts.md](docs/concepts.md) §6. Fin de la fenêtre : remontée des fichiers non commités, restauration de la branche de travail (branche + SHA enregistrés), relâche du verrou. Skill : `liberer-fenetre`. |
| **Lieu de travail** | Où la session édite : le **worktree du lot** par défaut. La branche de travail n'est un lieu de travail que sous fenêtre, ou par exception déclarée (livraison, demande explicite de l'utilisateur) — jamais proposée spontanément. *Sources : `modules/boilersuit/project-runner/rules/worktrees.md`, `skills/worktrees-modele/SKILL.md`.* |
| **Livraison** | Deux sens voisins : (1) le **push** de la branche qui clôt un lot — le commit seul ne suffit pas, WIP et fixup ne sont pas des fins de travail ; (2) l'exception déclarée pour travailler dans la branche de travail hors fenêtre (merge du lot). *Sources : `skills/worktrees-modele/SKILL.md`, `modules/boilersuit/project-runner/rules/worktrees.md`.* |
| **Lot (de travail)** | Renvoi : [docs/concepts.md](docs/concepts.md) §6. Ce qu'un worktree porte : un worktree = un lot, un lot = une branche = un push. Le lot suivant démarre dans un nouveau worktree. |
| **Manœuvre** | Opération de gestion des worktrees — créer, fermer ou nettoyer un worktree, livrer un lot, choisir ou changer de branche de travail — par opposition à la conduite quotidienne. Référence dédiée : `worktrees-modele`. *Source : `skills/worktrees-modele/SKILL.md`.* |
| **Péremption (du verrou)** | Au-delà de 30 min, un verrou est **PÉRIMÉ** : `force` reprend la main sur lui — jamais sur un verrou actif. *Sources : `modules/boilersuit/project-runner/rules/worktrees.md`, `skills/consulter-etat/SKILL.md`.* |
| **Phase longue (ou multi-étapes)** | Morceau de travail qui demande du temps ou se déroule en plusieurs temps : annonce de ce qui va être fait, ordre de grandeur, **accord avant de lancer**, points d'étape pendant. *Source : `rules/pilotage-session.md`.* |
| **Point d'étape** | Nouvelle courte pendant une phase longue : ce qui est fait, ce qui vient, tout imprévu. Jamais longtemps sans rien dire. *Source : `rules/pilotage-session.md`.* |
| **Point de contrôle** | Moment où une question est posée par le dispositif (fin de session) plutôt que laissée à l'auto-déclaration, jugée peu fiable ; vaut pour la capture des frictions. *Source : `rules/frictions.md`.* |
| **Pourquoi (documenter le)** | Le code montre le quoi, pas le pourquoi : corps des messages de commit, docstrings des tests de non-régression, artefact durable après un incident — la raison des choix s'écrit. *Source : `rules/pourquoi.md`.* |
| **Provenance (de branche)** | Renvoi : [docs/concepts.md](docs/concepts.md) §6. Une branche nommée l'est avec son origine — `main(local)`, `main(origin)` — jamais de nom nu. *Source : `rules/provenance-branches.md`.* |
| **Question d'ouverture** | Question posée **une seule fois** en début de session et qui engage la suite (choix du profil, lien à un ticket) ; une reprise de session ne la relance pas, seul un changement explicite la rouvre. *Sources : [docs/concepts.md](docs/concepts.md) §3 (choix du profil), `rules/profils-session.md`, `modules/zereight/mcp-gitlab/rules/session-gitlab.md` (ticket).* |
| **Rapatriement** | Faire descendre le contenu d'un worktree dans la branche de travail (sous verrou). « Récupérer », « remonter » : même intention — le vocabulaire est souple, c'est l'intention qui compte. *Sources : `modules/boilersuit/project-runner/rules/worktrees.md`, `rules/pilotage-session.md`.* |
| **Rapport de vérification** | En fin de tâche : ce qui a été vérifié et le résultat, ainsi que ce qui n'a pas pu l'être et pourquoi. Une tâche ne se déclare pas terminée sans lui. *Source : `rules/pilotage-session.md`.* |
| **Ratification** | Validation humaine exigée pour promouvoir un principe général : l'agent propose, l'humain ratifie. Les corrections de cas particuliers vont à l'**errata**, sans ratification. *Source : `rules/frictions.md`.* |
| **Répertoire d'échange** | Emplacement des fichiers d'échange, lu dans `conventions.exchange_dir` (défaut `tmp`) ; exclu du versionné, un sous-répertoire daté par jour. *Source : `rules/fichiers-echange.md`.* |
| **Sauvegarde de contexte** | Renvoi : [docs/concepts.md](docs/concepts.md) §5. Fichier `agent/context/<iid>.md` écrit par le skill `sauve-context`, rattaché à un ticket, cumulatif d'une session à l'autre. |
| **Socle** | Renvoi : [docs/concepts.md](docs/concepts.md) §2. Asset `default: true`, installé d'office sur toute instance. |
| **Trois états (du modèle de worktrees)** | Le cycle de vie d'un worktree : **worktree libre** (chacun dans le sien) → **fenêtre** (échange de places avec la branche de travail, sous verrou) → **libération** (retour à l'état enregistré). *Sources : `modules/boilersuit/project-runner/rules/worktrees.md`, `skills/worktrees-modele/SKILL.md`.* |
| **Verrou (d'essai)** | Renvoi : [docs/concepts.md](docs/concepts.md) §6. Arbitrage `.worktrees/.webtest.lock` : un seul utilisateur de la branche de travail à la fois. Voir **Jeton**, **Péremption**. |
| **Vocabulaire souple** | Les mots de l'utilisateur (« rapatrier », « récupérer », « remonter »…) traduisent une intention ; comprendre l'intention plutôt que se cramponner au mot exact, et demander confirmation en cas de doute sur une action qui engage. *Source : `rules/pilotage-session.md`.* |
| **Webtest** | Outillage du verrou et de la bascule du code servi : `reserve` (jeton) → `activate` → tests → `restore` → `release`. *Sources : `README.md`, `modules/boilersuit/project-runner/rules/worktrees.md`.* |
| **Worktree** | Renvoi : [docs/concepts.md](docs/concepts.md) §6. Copie git parallèle du lot, sous `<projet>/.worktrees/<répertoire>`. Voir **Manœuvre**, **Trois états**. |

## Pour aller plus loin

- **Notions du projet** : [docs/concepts.md](docs/concepts.md) — le glossaire
  des notions (poste de travail, assets, profils, settings, worktrees).
- **Règles** : [rules/](rules/) — les consignes permanentes citées ici.
- **Skills** : [skills/](skills/) — les procédures citées ici.
