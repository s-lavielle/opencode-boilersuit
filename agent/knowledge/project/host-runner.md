# host-runner : commandes hôtes pré-déclarées

> Première rédaction : 2026-11-23. Mise à jour : 2026-11-30 — retours
> d'usage : rechargement du catalogue, alias de livraison git.
> Mise à jour : 2026-12-03 — fiabilisation du relais hôte (démon unique,
> réclamation atomique, jeton hôte). 2026-12-01 — relais hôte de commandes (git-push).
> Concerne `host-runner/`,
> `modules/boilersuit/host-runner/`, commande `hostcheck`. Procédures d'usage dans
> `modules/boilersuit/host-runner/rules/usage.md`, format du catalogue dans le
> README § « Host-runner : commandes hôtes pré-déclarées ».

## En bref

L'agent n'exécute **jamais** de commande libre sur l'hôte : `host_run`
invoque des **alias nommés** en ne fournissant que des valeurs de
paramètres, validées puis reconduites telles quelles dans une liste
d'arguments exécutée **sans shell**. Deux sources d'alias : le socle
`boilersuit.*` (code embarqué + commandes déclarées livrées) et les
commandes déclarées par le projet (`host-commands.yaml`,
`host-commands.d/`), éditées par l'humain. Le module absorbe les idées
IDEA-014 et IDEA-015 du CHANGELOG.

## En détail

### Pièces et tuyauterie

| Pièce | Rôle |
|---|---|
| `host-runner/src/catalog.py` | format des fichiers de commandes et validation (refus total si invalide) |
| `host-runner/src/builtin.py` | socle code `boilersuit.*` (lecture, worktrees — non modifiable par le projet) |
| `host-runner/src/sources.py` | fusion socle / projet, retraits (`disabled`), réserve du préfixe `boilersuit.` |
| `host-runner/commands/` | commandes relais livrées (un fichier par commande, ex. `git-push.yaml`, `open-url.yaml`) |
| `host-runner/relays/` | canaux de relais (`host`, `url`) — un canal ajouté devient référençable par `relay:` |
| `host-runner/src/hostrun.py` | construction d'argv, exécution sans shell, routage des relais, journal d'audit |
| `host-runner/src/server.py` | serveur MCP `host_list` / `host_run` (FastMCP) |
| `modules/boilersuit/host-runner/` | MCP, fragment Compose (socket dédié), règles d'usage de l'agent |
| `tools/` | hooks de cycle de vie (un relais socket par instance et par runner), commande `hostcheck` |
| `tools/hostrelay.py`, `tools/hostrelayd.sh` | relais hôte de commandes : client (mode container) et démon exécutant l'argv validé sur l'hôte — canal à jeton, réponse portant la sortie |

Sources uniques partagées (zéro duplication) : `project-runner/src/projects.py`
(résolution de la racine enregistrée), `project-runner/src/webtest.py`
(verrou de test), `project-runner/src/socket_server.py` (relais socket,
le chemin du serveur MCP est un argument), `tools/project_settings/yaml.py`
(parseur YAML sous-ensemble).

### Commandes déclaratives (2026-12-19)

Les commandes relais — `git.push` (livraison d'une branche), `web.open`
(ouverture d'URL) et celles que l'utilisateur ajoute — ne sont plus des
sous-commandes de la CLI `boilersuit` ni du code : elles sont
**déclarées** en YAML, un fichier par commande. Trois sources fusionnées
à chaque appel (la dernière définition d'un nom l'emporte) : le socle
code (`builtin.py`), le socle livré (`host-runner/commands/*.yaml`) et le
projet (`host-commands.yaml`, puis `host-commands.d/*.yaml`). Ajouter =
déposer un fichier ; retirer = `commands: {<nom>: {disabled: true}}` (y
compris pour une commande du socle) ; redéfinir = déclarer le même nom.
`relay: <canal>` route l'exécution par un canal
(`host-runner/relays/<canal>.py` : `host` exécute sur l'hôte, `url`
ouvre une URL) — un canal ajouté par simple dépôt de module devient
référençable. Le préfixe `boilersuit.` reste réservé au socle : un projet
redéfinit ou retire, il ne crée pas de commande à ce nom. Pourquoi : ces
commandes servent le host-runner, pas l'utilisateur ; codées en dur dans
le CLI, elles ne s'ajoutaient ni ne se retiraient qu'en touchant au code
— déclaratives, l'humain les gère au cas par cas, par projet.

### Pourquoi ces choix (validés le 2026-11-23)

- **Runner dédié, pas une extension de `project-runner`** : la
  responsabilité de chacun reste nette — `run` vise le conteneur
  applicatif, `host_run` l'hôte (argument déjà posé par IDEA-015).
- **Alias + paramètres nommés, jamais une ligne de commande libre** :
  c'est la contrainte d'isolation portée par la demande ; un placeholder
  `{param}` est un **élément entier** d'argv — la valeur devient un seul
  argument, aucune re-tokenisation possible.
- **Catalogue = fichier YAML dédié par projet** (`host-commands.yaml`) :
  versionné avec le projet, édité par l'humain ; l'agent ne le modifie
  jamais. Chaque paramètre déclare `enum` ou `pattern` (regexp ancrée) ;
  un catalogue invalide est **refusé en bloc** (jamais d'exécution
  partielle).
- **Tiers pour `boilersuit.*`** : lecture toujours autorisée
  (`list`, `validate-context`, `asset list|info`, `worktree list|status`),
  mutations bornées sur les worktrees (`add|remove|close|prune` + actions
  à jeton) ; **jamais** la vie de l'instance (`start`, `restart`, `sync`,
  `asset enable|disable`…) ni l'auto-modification de sa configuration —
  réservées à l'humain. Les commandes **relais** (`web.open` : ouverture
  d'une URL http(s) dans le navigateur de l'hôte, voir
  `ouverture-url.md` ; `git.push` : livraison d'une branche) sont
  déclaratives : socle livré dans `host-runner/commands/*.yaml`, canaux
  dans `host-runner/relays/` (voir « Commandes déclaratives »).
- **Relais hôte pour la livraison git** (2026-12-01, fiabilisé
  2026-12-03) : en mode container, l'image d'outillage n'a pas d'identité
  SSH — `ssh`
  y refuse de démarrer (aucune entrée passwd pour l'uid) — donc `git.push`
  (commande relais du socle, canal `host`) relaie son argv au démon hôte,
  qui l'exécute sans
  shell avec les droits de l'utilisateur : le push est signé de son
  identité SSH, comme depuis un terminal. Patron identique au relais
  d'ouverture d'URL (`ouverture-url.md`), plus un **jeton de canal**
  (fichier 0600 hors des montages des conteneurs de session) : la
  validation reste en amont (host-runner), le jeton fait que la file
  partagée n'est pas une porte d'exécution ouverte. Le démon reste un
  exécuteur : jamais de commande libre, seulement l'argv qu'un alias
  validé a produit. Trois règles de vie, apprises de l'incident du
  2026-12 (un démon né dans un conteneur, avec son propre jeton, avait
  pris la file : `git.push` répondait « jeton refusé » à chaque demande
  légitime, et deux démons exécutaient parfois le même push) :
  - **un seul démon par file** — verrou kernel `flock` (un pid fichier ne
    franchit ni les espaces de PID ni les montages, le verrou si) ;
  - **réclamation atomique** d'une demande (`mv` en `.run` avant
    traitement) : une commande s'exécute une fois, jamais deux ;
  - **hôte seulement** : le démon démarre et crée son jeton sur l'hôte ;
    dans un conteneur il s'arrête (identité SSH hors de portée) et le
    lanceur le signale au lieu d'annoncer une file servie. Forçage
    expert/tests : `HOSTRELAY_FORCE=host|container`.
  En cas de refus « jeton de relais refusé », le client nomme la source
  du jeton qu'il utilise : client et démon ne partagent pas le même —
  redémarrage depuis l'hôte (`boilersuit start`), jamais un jeton à
  fournir par l'agent.
- **Jetons** : les actions à jeton `boilersuit.worktree.*` délèguent la
  validation au `webtest.py` de la CLI (référence unique) ; les alias
  projet `requires_lock` exigent le jeton passé à `host_run`, comme
  `boilersuit/project-runner.run`.
- **Audit** : chaque exécution (alias, paramètres, code de sortie) est
  journalisée sur stderr, qui atterrit dans le log de l'instance
  (`opencode-home/<instance>/host-runner.log`).

### Points à connaître

- **Le module fait partie du socle** (`default: true`, avec
  `project-runner`) : activé d'office sur toute instance, et
  `asset disable` le refuse sauf `--force` (décision du 2026-11-23,
  voir README « Socle de modules »).
- **En mode container**, « l'hôte » désigne le périmètre hors conteneur
  OpenCode : les commandes sans `relay` s'exécutent dans l'image
  d'outillage et leurs binaires doivent y exister — le contrôle de
  chargement (et `hostcheck`) vérifie dans l'environnement d'exécution
  **réel**, donc le même catalogue peut être valide en mode classique et
  rejeté en mode container. Les commandes **relais** (`relay: host`)
  visent l'hôte : leur binaire y vit, sans contrôle local. Conséquence :
  une commande ne peut pas y ouvrir le navigateur de l'utilisateur —
  c'est le démon d'ouverture qui s'en charge (canal `url`, voir
  `ouverture-url.md`).
- **Parseur YAML** : le sous-ensemble de `tools/project_settings/yaml.py`
  supporte les **séquences en ligne** `[a, "b"]` (ajoutées pour ce
  module), pas les mappings en ligne `{...}`.
- **Tout est relu à chaque appel** : `host_list` / `host_run` rechargent
  les sources à chaque requête — socle (`host-runner/commands/`),
  `host-commands.yaml`, `host-commands.d/`, canaux de relais compris ;
  déposer, corriger ou supprimer un fichier suffit, aucun redémarrage ni
  rebuild. `hostcheck` valide avant, avec la même validation que le
  chargement (depuis l'hôte, voir `architecture-execution.md`).
- **Exécution toujours depuis la racine enregistrée du projet**, jamais
  depuis un worktree : un alias qui vise une branche git doit la prendre
  en **paramètre explicite**. Cas concret (2026-11-30, refonte-stgs) :
  alias `git-push` (argv fixe `git push <remote> <branche>`, `branche`
  obligatoire ; devenu la commande relais du socle `git.push`,
  `host-runner/commands/git-push.yaml`) — un `git push` nu pousserait la
  branche de travail de la racine, jamais la branche du lot en worktree.
- **Les alias git n'ajoutent aucun accès** : ils s'exécutent avec les
  droits git de l'utilisateur hôte ; ce qui échoue dans un terminal
  (credentials, clé SSH) échoue pareil via `host_run` — **en mode
  classique**. En mode container (constaté le 2026-12-01), l'exécution
  part de l'image d'outillage, où `ssh` refuse de démarrer faute
  d'entrée passwd : seul le relais hôte (`git.push`, voir « Pourquoi ces
  choix ») pousse avec l'identité SSH de l'utilisateur.
- **`boilersuit/project-runner.webtest` est conservé** pour compatibilité ; les
  skills existants ne sont pas migrés.
- **Installation** : venv propre par runner (`INSTALL-dev.md`, ancien
  mode `host`) —
  `host-runner/.venv` n'est nécessaire que si le module est actif.
