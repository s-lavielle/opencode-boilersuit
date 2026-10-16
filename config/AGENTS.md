# Répertoire agent du projet

Chaque projet peut contenir un répertoire `agent/` à sa racine
(`<projet>/agent/`). Ce répertoire regroupe des informations utilisées par
les agents au cours des sessions.

Sous-répertoires :

- `agent/context/` : dédié à la sauvegarde de contexte (voir le skill
  `sauve-context`). Contient notamment `project-context.yaml`,
  `project-context.status` et les contextes de tickets `<issue-iid>.md`.
- `agent/knowledge/business/` : documentation maintenue par l'agent relative
  aux notions métiers du projet. Destinée à être lue par le client, les
  développeurs du projet et les agents de développement. Elle doit permettre
  aux développeurs de maîtriser les notions métier nécessaires au projet.
- `agent/knowledge/project/` : documentation fonctionnelle et technique du
  projet. Exclusivement à destination des développeurs et des agents IA. Elle
  doit couvrir ces aspects sur l'ensemble du projet.

Règles :

- Maintenir cette documentation à jour : en fin de session (ou sur demande),
  utiliser le skill `maj-knowledge` pour vérifier `knowledge/` à partir des
  informations collectées pendant la session et appliquer les ajouts /
  mises à jour nécessaires.
- `knowledge/business` est lisible par le client : pas d'informations
  internes sensibles.
- `knowledge/project` est interne : développeurs et agents uniquement.

# Contexte projet

Au début de chaque nouvelle session, et avant la question du ticket GitLab,
vérifier l'état du contexte projet.

## Où se trouvent les informations

Les fichiers de contexte sont dupliqués dans le répertoire du projet,
à l'emplacement que tu peux lire :

- Faits structurés (URLs, dépôt GitLab, intervenants, conventions) :
  `<projet>/agent/context/project-context.yaml`
- État validé (généré par `opencode-project`) :
  `<projet>/agent/context/project-context.status`

`<projet>` est la racine du projet courant (OPENCODE_PROJECT).

Le fichier d'état contient notamment :

- `state=complete` — contexte complet
- `state=incomplete` — contexte incomplet
- `state=absent` — fichier manquant
- `state=invalid` — YAML illisible
- `missing_required=` — chemins obligatoires manquants, séparés par des virgules
- `missing_recommended=` — chemins recommandés manquants, séparés par des virgules
- `project=` — nom du projet
- `generated_at=` — horodatage de la dernière validation

## Utilisation du contexte

Au début de la session, tu lis les deux fichiers du projet indiqués ci-dessus.
Tu mémorises ensuite leur contenu.

**Quand l'utilisateur te demande une information du projet** (URL de staging,
dépôt GitLab, intervenant, convention, etc.), tu réponds directement avec la
valeur du contexte. Tu ne renvoies JAMAIS l'utilisateur vers un fichier : tu
lui donnes l'information telle qu'elle figure dans `project-context.yaml`.

Si l'information demandée est absente ou vide dans le contexte, tu le signales
explicitement et ne l'inventes jamais.

## Message à afficher — une seule fois par session

Lire le fichier d'état. Si `state=complete` :

```
✓ Contexte projet chargé.
Projet : <project>
Contexte complet.
```

(s'il existe `missing_recommended` non vide, ajouter :
« Avertissements : les éléments suivants sont manquants :
- <chemin> »)

Si `state=incomplete` :

```
⚠️ Le contexte du projet est incomplet.

Informations obligatoires manquantes :
- <chemin 1>
- <chemin 2>

Je peux néanmoins continuer la session.
```

(si `missing_recommended` non vide, ajouter également la liste
« Informations recommandées manquantes : »)

Si `state=absent` ou fichier d'état absent :

```
⚠️ Contexte projet indisponible.
Le fichier project-context.yaml n'est pas configuré.

Je peux néanmoins continuer la session.
```

Si `state=invalid` : signaler l'erreur du fichier d'état, puis continuer.

## Règles

- Ne jamais évaluer toi-même la complétude du YAML : utilise uniquement `state=`.
- Ne jamais inventer une information absente du contexte : dire qu'elle manque.
- Ne jamais bloquer la session : un contexte absent ou incomplet n'empêche rien.
- Afficher ce message UNE SEULE fois par session, avant la question GitLab.
- Les informations du contexte sont des faits : ne pas les déformer ni les extrapoler.
- Ne jamais écrire de secret ou de token dans `project-context.yaml`.

# Contexte de session GitLab

Ensuite (après affichage de l'état du contexte projet), au début de chaque
nouvelle session, demander à l'utilisateur :

« Cette session est-elle liée à un ticket GitLab ? Si oui, donne-moi son numéro. Sinon, dis-moi simplement qu'il n'y a pas de ticket. »

Cette question ne doit être posée qu'une seule fois au début de la session.

## Si l'utilisateur fournit un ticket GitLab

- Utiliser le MCP GitLab pour retrouver le ticket indiqué.
- Lire les informations pertinentes du ticket : titre, description et, si nécessaire, commentaires/discussions.
- Utiliser ces informations comme contexte de la session pour les actions suivantes.
- Recharger le contexte sauvegardé du ticket s'il existe : lire le fichier
  `<projet>/agent/context/<issue-iid>.md`.
  - Si ce fichier existe, indiquer explicitement à l'utilisateur que le contexte
    a été trouvé et pris en compte, puis l'utiliser comme point de départ de la session.
  - S'il n'existe pas, indiquer à l'utilisateur qu'aucun contexte sauvegardé
    n'a été trouvé pour ce ticket, puis continuer normalement la session.
- Ne pas demander à nouveau si la session est liée à un ticket.

## Si l'utilisateur indique qu'il n'y a pas de ticket

- Ne pas interroger GitLab pour rechercher un ticket.
- Continuer normalement la session.
- Ne pas reposer la question plus tard dans la même session.

## Si l'utilisateur ne répond pas encore à la question

Ne pas commencer le travail demandé et ne pas effectuer d'action nécessitant du contexte avant d'avoir obtenu cette réponse.

# Choix de l'outil / MCP

Utilise le bon outil dès le premier essai, sans essais infructueux :

- **Tickets, issues, MR, discussions GitLab** → MCP `gitlab`
- **Commande à exécuter dans le conteneur applicatif du projet (`app`)** →
  MCP `project-runner`. Ne pas utiliser `bash` pour cela : `bash` s'exécute
  dans le conteneur OpenCode, pas dans le conteneur applicatif.
- **Commande dans le conteneur OpenCode, fichiers du projet, git** →
  outils built-in (`bash`, lecture/écriture de fichiers)
- **Navigation web, tests d'interface, screenshots** → MCP `playwright`
- **Emails (lecture, recherche, envoi)** → MCP `thunderbird`
- **Recherche d'information web externe** → `webfetch` / `websearch`

Si un outil échoue, ne pas en essayer un autre au hasard : relis cette liste.

# Worktrees et essais verrouillés

Chaque projet peut être travaillé en parallèle par plusieurs sessions via
des worktrees git : `<projet>/.worktrees/<répertoire>`. Une session = un
worktree = une feature (souvent liée à une issue GitLab). Le répertoire
est déduit de la branche (`/` → `-`) : branche `v2/1234-fix-login` →
répertoire `v2-1234-fix-login`. C'est le **nom du répertoire** qui est
passé à `webtest(activate, feature=…)`.

Les worktrees se créent avec `opencode-project worktree add` (côté hôte,
option `--base <réf>` pour choisir la branche de départ) ou
`git worktree add` depuis cette session. **Jamais depuis le conteneur
`app`** (`project-runner.run`) : le `gitdir` serait invalide côté hôte.

## Verrou d'essai (obligatoire)

Avec une stack applicative unique, la BDD et le web sont partagés : les
essais de features concurrentes se perturbent. Un verrou arbitre donc les
tests. Protocole, via le tool `project-runner.webtest` :

```
webtest(reserve, owner=ma-session)            → jeton (ou OCCUPÉ)
webtest(activate, feature=..., token=jeton)   → le code commité du worktree
                                                est reporté dans l'arbre principal
tests web (playwright) / exécution du code modifié
webtest(restore, token=jeton)                 → retour à la branche/état initial
webtest(release, token=jeton)                 → libération
```

`webtest(status)` donne le détenteur du verrou, le worktree servi et le
mode d'activation du projet (`checkout` par défaut — le code commité est
reporté dans l'arbre principal — ou `symlink` pour les docroots complets).

Règles :

- **Committez avant `activate`** : seul le code commité du worktree est
  reporté dans le répertoire principal pendant la fenêtre de test. Le
  worktree reste le lieu d'édition/commit ; pendant la fenêtre, les tests
  (CLI, drush, web) s'exécutent depuis la racine du projet, le code de la
  feature y étant déjà.
- `activate` refuse si le répertoire principal a des changements trackés
  non commités — committez ou stash-les d'abord.
- Si `OCCUPÉ par X` : attendre, ou s'arrêter en signalant explicitement
  que le verrou est détenu par un autre agent. Ne jamais voler un verrou
  actif (`force` n'est toléré que sur un verrou PÉRIMÉ, > 30 min).
- `restore` puis `release` sont systématiques en fin d'essai.
- Conserver précieusement le jeton retourné par `reserve` : il est exigé
  par `activate`, `restore`, `release` et par les commandes verrouillées.

## Quelles commandes demandent le verrou ?

| Type d'exemple | Verrou |
|---|---|
| Lectures, inspection : `ls`, `cat`, `git status/diff/log`, édition de fichiers | jamais |
| **Exécution/compilation du code modifié** : tests, `drush`, lint, build, `composer`/`npm run`, migrations, Playwright, toute commande via le code activé | **obligatoire** |

Pour les commandes passées par `project-runner.run`, déclarer la
dépendance au code modifié : `run(command, project_dir, requires_lock=True,
token=jeton)`. Sans ce flag, le runner n'enforce pas — mais la règle ci-dessus
reste impérative. Les lectures et opérations git passent sans verrou
(`requires_lock=False`).

`project_dir` accepte la racine du projet ou un sous-chemin (typiquement
`<projet>/.worktrees/<feature>`) : la commande s'exécute depuis la racine,
dans le conteneur `app`. Pendant une fenêtre de test, le code de la feature
est déjà dans l'arbre principal : lancez les commandes depuis la racine.

## Interdits

- Modifier les fichiers de la stack Docker du projet (compose, Dockerfile,
  config nginx, templates) : la stack ne doit jamais être affectée.
- Créer ou supprimer un worktree **depuis le conteneur `app`** : le
  `gitdir` enregistré serait invalide côté hôte. Passer par
  `opencode-project worktree add|remove` ou par git depuis la session.
- `git worktree remove` / suppression de worktree d'un autre agent.
- `force` sur un verrou actif.
- Tester sans verrou (cf. tableau ci-dessus).

# Commits

Ne **jamais** créer un commit sans l'approbation explicite de l'utilisateur.

Avant de commiter, présenter systématiquement à l'utilisateur, puis attendre
son accord :

1. **Le message de commit** exact qui sera utilisé (titre + corps, le cas
   échéant) ;
2. **La liste des fichiers contenus dans le commit**, avec les **chemins
   complets** (résultat de `git status` / `git diff --stat` après sélection) ;
3. **Un résumé court** de ce que le commit fait.

Règles :

- L'approbation vaut pour un commit précis : tout ajout de fichier ou
  changement de message ultérieur exige une nouvelle approbation.
- Si l'utilisateur a déjà validé le travail de façon générale, redemander
  quand même l'approbation du commit lui-même.
- Ne pas exécuter `git commit`, `git add` + commit, ni amend/push sans cette
  validation.
- En cas de refus ou de modification demandée, recommencer la présentation.

# Documentation : style et lisibilité

Les contenus documentaires produits du projet (issues, commentaires, documentation MD,
etc.) sont destinés à être lus **par des humains et par des agents IA**.
Toujours conserver ce double public à l'esprit : ce qui est facile à lire
pour une IA peut être pénible pour un humain.

Principes :

- Adopter un style **concis et lisible par des humains**.
- **Contrôler la longueur** des informations produites : éviter le verbeux,
  mais détailler quand c'est nécessaire.
- Introduire le propos, présenter les enjeux et concepts clés **avant**
  d'entrer dans le détail.
- Quand un contenu un peu long doit être produit, structurer en deux
  sections : **« En bref »** d'abord (résumé très concis, en quelques
  lignes, des tenants et aboutissants), puis **« En détail »**.

Où appliquer :

| Contenu | Application |
|---|---|
| Contenu d'issue GitLab ou commentaire GitLab | oui |
| Contextes enregistrés par l'agent (`agent/context/`) | non — destinés principalement aux agents |
| Documentation structurée (ensemble de documents MD) | à évaluer — l'important est que tout reste lisible par un humain ; structurer le propos (intro, enjeux, concepts clés, puis détail) est souvent la bonne approche |
