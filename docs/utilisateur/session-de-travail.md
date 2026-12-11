# Session de travail

> Public : **utilisateurs** d'opencode-boilersuit — ceux qui pilotent des
> projets et des sessions de travail. Vocabulaire partagé :
> [../concepts.md](../concepts.md). Première rédaction : 2026-12-03.

## En bref

Une session de travail a **un projet et un sujet**. Elle s'ouvre sur la
lecture des settings (état annoncé, jamais bloquant) et sur la **question
du profil de travail**, posée une seule fois ; la **branche de travail**
se déclare et se confirme quand le travail va modifier du code. La
session se conduit visiblement (annonces, validation des commits,
rapport de vérification) et se ferme en **sauvegardant** ce qui doit
l'être : contexte de session, knowledge, frictions. Le travail concret
s'organise en **lots** portés par des worktrees : le détail dans
[lots-et-fenetres.md](lots-et-fenetres.md).

Les gestes nommés dans ce guide sont des **skills** : demandez-les à
l'agent, qui ne les lance jamais de lui-même sans votre choix.

## En détail

### 1. Ouverture de session

Deux choses marquent l'ouverture ; la troisième est une règle permanente :

- **Les settings du projet** — l'agent les **lit** et annonce leur état
  (complet ou incomplet) : il n'y a rien à confirmer. Des settings
  incomplets ne bloquent rien : ils signalent seulement les informations
  absentes ([settings-projet.md](settings-projet.md)).
- **Le profil de travail** — la question du profil est posée **une seule
  fois**, sauf si la demande nomme déjà un choix (« pas de profil »
  compris) : il décide ce que la session charge (règles, skills, modules)
  selon le travail du jour ([assets.md](assets.md), § profils). Une reprise
  de session conserve le profil actif ; seul un changement explicite
  relance la question.
- **Le périmètre** — règle permanente, pas une étape : la session
  travaille sur **un projet** (celui de son répertoire de travail) et
  **un sujet**. Un sujet qui concerne un autre projet ne s'y traite pas :
  il se signale, et c'est une session ouverte sur le bon projet qui le
  reçoit.

### 2. Le ticket

Un **ticket** (issue GitLab ou GitHub) porte le travail. Il est
facultatif, mais sans lui la sauvegarde du contexte de session est
impossible.

- En début de session suivante, le contexte sauvegardé du ticket est
  **rechargé** : la session repart où la précédente s'est arrêtée.
- Le ticket appartient au projet de la session ; un ticket d'un autre
  projet se signale et ne se traite pas ici.
- Toute référence à un ticket est un lien vers l'issue :
  `[#<numéro>|<titre>](<url>)` — titre exact de la forge, lien jamais
  facultatif.

### 3. La branche de travail

Elle n'entre en jeu que quand le travail va **modifier du code** — pas de
code, pas de question. Quand elle entre en jeu, elle ne se devine pas :
**elle se déclare et se confirme** (skill `demarrer-session`). C'est la
base des worktrees et l'état restauré à la libération des fenêtres.

Si vous l'avez déjà exprimée dans la session, elle n'est pas redemandée :
l'agent confirme simplement (branche + SHA + propreté).

1. Elle est déclarée dans les settings du projet
   (`conventions.default_branch`, `conventions.main_branches`) ; à défaut,
   c'est la branche courante qui est proposée, avec les branches récentes
   détectées.
2. L'état est contrôlé : branche courante, SHA, **propreté** de l'arbre.
   Un arbre non propre se traite avant d'aller plus loin — `stash`,
   `commit` ou abandon des modifications — jamais rien laisser d'ambigu.
   L'agent propose aussi de rechercher les sessions ayant produit les
   fichiers concernés : leur provenance (reste d'une session voisine,
   brouillon oublié) éclaire la décision.
3. La retenue se confirme en une ligne : branche + SHA + propreté.

Ensuite, le travail s'écrit dans des **worktrees** (un par lot), pas dans
la branche de travail elle-même — sauf deux exceptions, jamais proposées
par l'agent de lui-même : le **merge de livraison** (non couvert par le
verrou) et une **demande explicite** de votre part (ex. hotfix direct).
Voir [lots-et-fenetres.md](lots-et-fenetres.md). Changer de branche de
travail en cours de session, c'est fermer la fenêtre (si ouverte) et en
rouvrir une autre : la restauration doit rester sans ambiguïté.

### 4. Conduite du travail

- **Visibilité** — pas de travail long en silence : avant une phase
  longue ou multi-étapes, l'agent annonce ce qu'il fait et pourquoi, avec
  un ordre de grandeur, et attend votre accord ; puis donne un point
  d'étape à chaque jalon.
- **Décisions** — ce qui engage la suite (choix d'approche, périmètre,
  commit) se décide avec vous. En cas de doute sur le sens d'une demande,
  l'agent confirme avant d'agir plutôt que d'interpréter à votre place.
- **Titre d'onglet** — le titre dit où en est la session, sans l'ouvrir :
  « ▶ » quand le travail est en cours, « ? » quand l'agent attend une
  réponse de vous (question, choix, validation de commit, confirmation),
  « ✓ » quand plus rien n'est à reprendre. Un compteur d'étapes suit le
  marqueur, quel qu'il soit (« ▶ [2/5] … », « ? [2/5] … ») : il dit où en
  est le travail et évolue avec lui, y compris quand le total change en
  cours de route ([2/5] → [2/6]).
- **Problèmes** — 2 à 3 tentatives de correction autonome, puis arrêt :
  ce qui a été tenté, ce qui bloque, les options avec une recommandation.
  Rien ne se cache : pas de contournement silencieux, pas de test
  désactivé sans le dire.
- **Commits** — aucun commit sans votre validation du **découpage** et du
  **contenu** : les commits prévus dans l'ordre, leurs messages exacts,
  les fichiers concernés. Une demande générale (« livre », « mets à
  jour »…) ne vaut jamais approbation d'un commit. Un commit déjà créé
  n'est jamais défait de la propre initiative de l'agent.
- **Vérification** — faire, vérifier (test, commande, navigateur),
  observer, conclure. Toute tâche achevée se termine par un **rapport de
  vérification** : ce qui a été vérifié et le résultat, ce qui ne l'a pas
  été et pourquoi.

Pour savoir où en est le travail (verrou, fenêtre, worktrees) sans rien
modifier : skill `consulter-etat`.

### 5. Déléguer à d'autres sessions

Une session n'est pas seule : le travail parallèle et les changements de
sujet vont dans de **vraies sessions indépendantes** — chacune son onglet,
son historique, son contexte — jamais dans des sous-agents, jamais dans
une session courante alourdie de contexte.

- **Répartir des missions** (skill `repartir-missions`) — le découpage se
  valide avec vous : une session par mission, ouvertes dans leurs onglets.
  La session principale interroge les autres au besoin, sans compte rendu
  formalisé ; quand l'une d'elles vous pose une question, vous lui
  répondez dans son onglet, sans bloquer les autres.
- **Passer le relais** (skill `deleguer-session`) — une nouvelle demande
  s'écarte du sujet en cours : l'agent propose de la traiter dans une
  session dédiée, lui transmet les éléments utiles, puis clôt la session
  courante. La nouvelle session est autonome : aucune information ne
  revient en arrière.

### 6. Les fenêtres de travail

Pour visualiser le travail dans l'IDE ou le tester dans le navigateur, le
contenu du worktree est **rapatrié dans la branche de travail**, sous
**verrou d'essai** (un seul essai à la fois) : c'est la fenêtre de
travail. Elle se referme proprement — remontée des changements non
commités, restauration de la branche de travail, libération du verrou.

Gestes associés : skills `ouvrir-fenetre` / `liberer-fenetre`. Détails du
modèle : [lots-et-fenetres.md](lots-et-fenetres.md).

### 7. Fin de session

Quand la demande est traitée ou refusée et le rapport de vérification
donné, la session se clôt (skill `fin-session`) :

1. **Le titre** se préfixe d'une checkmark (« ✓ ») : c'est un état — la
   session n'a plus de sujet en cours, elle peut être rangée sans être
   ouverte. La checkmark remplace un éventuel « ▶ » de travail ou « ? »
   d'attente et disparaît dès qu'un nouveau sujet démarre (le compteur
   d'étapes avec elle).
2. La question **« autre demande ? »** est posée ; c'est la réponse
   « Non » qui déclenche la fin.
3. Les **sauvegardes** sont proposées — jamais supposées acquises — puis
   exécutées si vous les acceptez :
   - **contexte de session** (skill `sauve-context`) —
     `agent/context/<iid>.md`, rattaché au ticket, **cumulatif** d'une
     session à l'autre (« Résumé de l'avancement », « État actuel »,
     « Points restants ») ; impossible sans ticket ;
   - **knowledge du projet** (skill `maj-knowledge`) —
     `agent/knowledge/`, la documentation durable : notions métier
     (`business/`) et fonctionnel/technique (`project/`) ;
   - **frictions** — les frottements de la session (abstraction confuse,
     hypothèse fausse, test fragile, correction humaine…) se consignent
     au fil de l'eau ou au point de contrôle de fin ; s'ils reviennent,
     ils deviennent une règle, un test ou un check.
4. La fin n'est confirmée qu'après les sauvegardes.

## Pour aller plus loin

- Travailler en lots : [lots-et-fenetres.md](lots-et-fenetres.md).
- Équiper le projet et choisir un profil : [assets.md](assets.md).
- Les settings : [settings-projet.md](settings-projet.md).
- Quand ça ne va pas : [depannage.md](depannage.md).
- Référence technique : [README.md](../../README.md).
