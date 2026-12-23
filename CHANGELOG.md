# CHANGELOG.md — Évolutions réalisées

Journal des évolutions d'opencode-boilersuit. Les idées d'évolution et les
points restant à faire sont portés par les issues GitHub du dépôt ; ce fichier
archive les entrées abouties — réalisées ou abandonnées — avec leur note de
réalisation.

## Utilisation

- Une entrée est archivée ici quand son issue GitHub est aboutie : elle y
  garde son identifiant `IDEA-xxx` (unique dans ce fichier, ordre d'arrivée
  conservé).
- Statuts : `faite` / `abandonnée`.
- Le numéro de l'issue GitHub d'origine se note dans l'entrée (champ
  **Ticket**), comme tout ticket qui en découle.

## Gabarit

```markdown
### IDEA-0NN — Titre court
- **Statut** : faite | abandonnée
- **Catégorie** : ergonomie | MCP | multi-projets | docs | autre
- **Contexte** : pourquoi cette idée, quel problème elle adresse.
- **Piste** : comment on pourrait l'implémenter. Réalisé : …
- **Ticket** : —
```

## Historique

### IDEA-001 — Documentation utilisateur et procédure d'installation
- **Statut** : faite
- **Catégorie** : docs
- **Contexte** : rendre opencode-boilersuit réutilisable par des collègues qui le souhaiteraient.
- **Piste** : rédiger une documentation utilisateur avec une procédure d'installation pas à pas (prérequis, configuration, premier lancement). Réalisé via `INSTALL.md`.
- **Ticket** : —

### IDEA-006 — Profils d'activation groupée (meta-configuration)
- **Statut** : faite
- **Catégorie** : multi-projets
- **Contexte** : modules, skills et règles s'activaient un par un (`opencode-project-py module|skill|rule enable|disable`), ce qui rendait la configuration d'un projet répétitive et incohérente d'un projet à l'autre.
- **Piste** : regrouper ces éléments activables dans une configuration nommée (« profil »), applicable en une seule opération. Réalisé sous forme de **profils de session** : catalogue `profiles.yaml` (description, `default`, `includes` : modules, skills, rules, contexts), plugin `profiles` (`profile_list` / `profile_activate`), dépendances transitives tirées par le moteur `tools/deps/`, contrôle via `./boilersuit profile list`. Périmètre ajusté : le profil ouvre le contexte de session, sans aligner l'état projet (reste porté par `boilersuit asset enable|disable`) ; l'héritage est remplacé par le socle (`default: true`) et le tirage automatique des dépendances.
- **Ticket** : —

### IDEA-007 — Règles activables/désactivables par projet
- **Statut** : faite
- **Catégorie** : multi-projets
- **Contexte** : modules et skills étaient des éléments activables/désactivables par projet, mais pas les règles : les règles du noyau étaient toujours copiées et toujours listées dans `instructions` du opencode.jsonc, seules les règles de modules l'étaient indirectement (via `module enable/disable`).
- **Piste** : faire des règles des éléments de première classe comme les skills. Réalisé (session des 11-12 nov. 2026) : catalogue `rules/` avec frontmatter (description, `default`, `depends`), commande `opencode-project-py rule list|info|enable|disable|generate <projet>`, manifeste `rules.yaml`, région générée « rules » du champ `instructions`, migration des instances existantes. Périmètre élargi par rapport à l'idée initiale : vocabulaire de dépendances unifié `depends` (modules, skills, règles) et sémantique `--cascade` commune à `enable|disable` des trois types — voir `agent/knowledge/project/systeme-dependances.md`. Dans la même foulée, `./opencode-project-py` est devenue la commande de référence (ancien script bash `./opencode-project` déprécié). S'articule avec IDEA-006 comme prévu.
- **Ticket** : —

### IDEA-010 — Valider le contexte projet par un schéma standard (JSON Schema)
- **Statut** : faite
- **Catégorie** : autre
- **Contexte** : la validation du contexte projet était custom : une liste de chemins required/recommended contrôlée par du code maison, seule la présence était vérifiée — pas de types, formats (URL, email), énumérations, ni structure des sous-éléments.
- **Piste** : décrire le contexte projet en vrai JSON Schema, validé par une bibliothèque standard. Réalisé : schéma JSON Schema **draft 2020-12** assemblé depuis des fragments (`settings/`, manifeste `settings.yaml`, activation par `boilersuit asset`), validé par la bibliothèque `jsonschema` avec contrôle des formats (`jsonschema[format]`), sémantique required/recommended conservée via les extensions `x-required` / `x-recommended`, référence `$schema` dans `project-settings.yaml` pour yaml-language-server (autocomplétion, validation à la saisie). L'alternative CUE n'a pas été retenue. Vocabulaire devenu « settings du projet » (ex-« contexte projet »).
- **Ticket** : —

### IDEA-014 — Commandes hôtes pré-déclarées dans project-runner
- **Statut** : faite (module `host-runner`, sous forme d'un runner dédié plutôt que d'une extension de project-runner)
- **Catégorie** : MCP
- **Contexte** : project-runner n'exécute des commandes que dans le conteneur `app` (`run`, relayé par le runner sur l'hôte). Certaines opérations doivent pourtant se faire sur l'hôte lui-même (outillage git des worktrees, `opencode-project`, etc.) et échappent au runner. Un accès hôte en clair serait risqué : l'agent ne doit pas pouvoir lancer n'importe quelle commande sur l'hôte, ni avec n'importe quels arguments.
- **Piste** : ouvrir l'accès hôte uniquement via un catalogue de commandes pré-déclarées (allowlist), porté par le projet ou le module : chaque entrée nomme une commande (binaire + gabarit d'arguments) et déclare ses paramètres et options autorisés, dont les valeurs sont validées par liste littérale (énumération) ou regexp ; l'agent invoque une entrée par son nom avec des paramètres nommés — jamais une ligne de commande libre — et toute valeur non conforme est refusée avant exécution. Garde-fous : passage en argv sans interprétation shell, regexps ancrées, journalisation des exécutions ; certaines entrées pourraient exiger le verrou de test, comme `run`. Points ouverts : emplacement du catalogue (config projet, config module, ou les deux), exposition à l'agent (outil dédié `host_run(name, params)` ou extension de `run`), validation du catalogue par l'administrateur de l'instance.
- **Réalisation** : module `host-runner` (README § « Host-runner : commandes hôtes pré-déclarées ») — outil `host_run(name, params)`, catalogue `host-commands.yaml` par projet, tier embarqué `boilersuit.*`, exécution sans shell, journalisation, `boilersuit hostcheck` pour le contrôle administrateur. Les points ouverts sont tranchés : catalogue = fichier YAML dédié par projet, outil dédié `host_run` (pas d'extension de `run`), validation par `hostcheck`.
- **Ticket** : —

### IDEA-015 — MCP d'accès à un sous-ensemble de commandes `opencode-project-py`
- **Statut** : faite — absorbée par IDEA-014 (famille `worktree` exposée par le tier embarqué `boilersuit.*` du module `host-runner`)
- **Catégorie** : MCP
- **Contexte** : les sessions de projets gérés n'ont pas accès à la CLI `opencode-project-py` (le checkout opencode-boilersuit n'est pas monté dans le conteneur OpenCode) : elles gèrent les worktrees par `git` direct et le verrou par `project-runner.webtest`. Les commandes qui échappent à ces deux canaux sont donc inatteignables depuis ces sessions — c'est le cas des nouvelles commandes `worktree close` / `worktree prune` (purge des lots livrés, commit `1143f26`). Par ailleurs, le runner `project-runner` est perçu comme fait pour invoquer des commandes vers le conteneur applicatif : y accumuler l'accès aux commandes hôtes brouillerait sa responsabilité.
- **Piste** : un MCP dédié exposant un sous-ensemble de commandes de `opencode-project-py`, en délégation à la CLI depuis l'hôte via la tuyauterie socket existante (proxy → socket → runner hôte) — la CLI reste la référence, zéro duplication de logique. Portée décidée : la famille `worktree` seule (`add`, `list`, `remove`, `close`, `prune`, `reserve`, `activate`, `restore`, `release`, `status`, `force`). Points ouverts : nom du module/MCP, outils typés vs commande unique à sous-commandes autorisées, sort de `project-runner.webtest` (compatibilité ou migration, les règles et skills suivant dans le même mouvement). À articuler avec IDEA-014 : cette idée en est un cas spécifique (catalogue de commandes hôtes pré-déclarées) — voir si les deux coexistent ou si IDEA-014 l'absorbe.
- **Réalisation** : absorbée par IDEA-014 → module `host-runner`. La famille `worktree` y est le tier embarqué `boilersuit.worktree.*` (délégation à la CLI `boilersuit`, référence unique) ; `project-runner.webtest` est conservé pour compatibilité — les deux valident le jeton par `webtest.py`, aucune duplication de logique.
- **Ticket** : —

### IDEA-016 — Alléger le contexte de démarrage des sessions
- **Statut** : faite
- **Catégorie** : ergonomie
- **Contexte** : mesure du contexte de démarrage (session du 2026-11-28, `opencode.db` : 14 720 tokens en préfixe stable) : les règles du bundle y entraient **deux fois** (assemblage `loaded-rules` du AGENTS.md + champ `instructions`), les serveurs MCP des modules (github, mail-imap, host-runner, project-runner) y exposaient outils et guides même sans profil actif, et le guide du serveur `github` (6 730 caractères) y déversait un tutoriel Projects rarement utile.
- **Piste** : trois leviers. Réalisé : (1) **fin de la double injection** — la région `loaded-rules` est retirée à la génération (`remove_loaded_rules`), `instructions` reste le seul canal (voir errata : le champ est bel et bien chargé par OpenCode) ; le plugin `profiles` saute en plus les règles `bundle` à l'injection des profils (clé `bundle` du `data.json`). (2) **Profil `minimal` par défaut** (socle, aucun module, règle `perimetre-projet`) activé silencieusement au premier prompt tant que l'utilisateur n'a pas choisi : masquage des modules dès le premier tour, « pas de profil » le conserve, la question d'ouverture reste posée (clé `chosen:<sid>` distingue le choix de l'utilisateur). (3) **Guides MCP condensés** — convention `guide-mcp.md` à la racine d'un module : le texte de présentation du serveur est remplacé par ce condensé (clé `guidance` du `data.json`, `replaceServerInstructions`), le détail (Projects, requêtage) partant dans le skill `github-requetage` chargé à la demande. Gain attendu : ≈ 14 720 → 8 600 tokens en ouverture (−40 %), ≈ −1 200 tokens de plus quand un profil forge est actif. Smoke test du plugin TS ajouté (`tools/tests/test_profiles_plugin.py`, extraction des fonctions pures + `node`).
- **Ticket** : —

### IDEA-017 — Définitions MCP sans règles de session
- **Statut** : faite
- **Catégorie** : MCP
- **Contexte** : constat en session de test (`ses_ddb97b907ffeuuO8s6TYbTCaN5`, 2026-11-28) : les définitions MCP « dont la définition embarque une règle de session » restaient systématiquement présentes dans toute session — les présentations de `github` (6 730 caractères, workflow de revue, tutoriel Projects) et `mail-imap` (consignes de rédaction) entrent dans l'assemblage de chaque session principale (`core/mcp-guidance` mesuré à 7 253 car.), indépendamment du profil. Le masquage par profil filtre à chaque requête mais la définition reste dans la session.
- **Piste** : exploiter la règle de profil — la définition ne porte **jamais** de règle de session. Réalisé : convention `guide-mcp.md` à deux états (contenu = remplacement de la présentation du serveur ; frontmatter seul = suppression), implémentée par `profile_config/sync.py` (clé `guidance`) et `replaceServerInstructions` dans le plugin `profiles`. Contenu migré : la conduite de `github` descend dans la règle de module `rules/guide-mcp.md` (chargée avec le profil), celle de `mail-imap` était déjà portée par `rules/session-mail.md` — les deux présentations sont supprimées. Aucune session ne porte plus de règle dans une définition MCP ; le détail (Projects, requêtage) reste à la demande via le skill `github-requetage`. Aucun impact sur l'architecture (un projet = une instance, granularité par profil). Limite connue, inchangée : le registre MCP est par instance — deux sessions concurrentes à profils disjoints partagent les connexions (le masquage par requête reste le garde-fou).
- **Ticket** : —

### IDEA-018 — L'annuaire de découverte devient par session (permissions de session)
- **Statut** : faite
- **Catégorie** : MCP
- **Contexte** : suite à IDEA-017, une session de test (`ses_dd6fd89a4ffec0S27h8WCEPggx`) a montré que les outils des modules restaient **découvrables** hors profil : `search` (annuaire du registre Code Mode) listait les outils `github`, et `opencode_list_mcp_resources` énumérait ses resources. Le registre paraissait par instance — granularité incompatible avec le profil de session — et les correctifs envisagés (déconnexion pilotée, refus ciblés, bascule hors Code Mode) étaient soit des palliatifs, soit des régressions de coût.
- **Piste** : les **règles de permissions par session** (`ctx.session.update`) sont précisément le découpage par session du registre. Réalisé : à chaque activation de profil, le plugin `profiles` pose les refus des serveurs MCP absents du profil — `<ns>_*` (outils), `opencode_list_mcp_resources` (ressource = nom du serveur), `opencode_read_mcp_resource` (`<ns>:*`). OpenCode omet alors lui-même les présentations de ces serveurs, rend leurs outils **invisibles** (carte d'outils, catalogue Code Mode **et `search`**) et refuse le listing des resources. Constaté en sessions de test : `search('github')` = 0 en profil `minimal` / 92 en profil `developpement`, outil « Unknown tool » plutôt que refusé, aucun `<mcp_instructions>`, appel `github.list_tags` fonctionnel en profil developpement. **Code Mode conservé**, coût de contexte nul (règles hors prompt), aucun changement d'architecture. Nuance : le listing des resources est refusé dès qu'un serveur est hors profil (« tout refus = refus de l'opération ») — la lecture reste ouverte pour les serveurs du profil. Corrige la limite annoncée en IDEA-017 : deux sessions concurrentes à profils disjoints ne voient plus rien l'une de l'autre.
- **Ticket** : —

### IDEA-019 — Outils de confort par profil (hide_tools)
- **Statut** : faite
- **Catégorie** : ergonomie
- **Contexte** : le catalogue résiduel (Code Mode + outils de confort du harnais) pesait ≈ 1 900 tokens dans chaque session, alors que l'usage observé (120 sessions, toutes du projet) montrait des outils **jamais** utilisés (génération d'images, `models`, resources MCP, `worktree_list`/`worktree_remove`) et un usage concentré (`session_move`, `worktree_create`, `set_session_title` : uniquement en `developpement`).
- **Piste** : clé **`hide_tools`** dans `profiles.yaml` — motifs d'actions refusés (= cachés, carte d'outils comme annuaire `search`) par les permissions de session (mécanisme d'IDEA-018). Décisions utilisateur actées : `subagent`, `websearch`, `set_session_title` et `session_rename` conservés partout ; génération d'images (les deux nommages `generate_image`/`experimental_image_generate`), `opencode_models` et resources MCP masqués partout ; `opencode_session_move` et worktrees réservés à `developpement`. Gain mesuré : session `minimal` **10 450 → 8 895 tokens** (catalogue 6 586 → 1 592 car.), `developpement` ≈ −1 350 tok. Depuis le début du chantier contexte : **14 800 → 8 895 (−40 %)**. Limite : `opencode.worktree_remove` échappe au système de permissions d'OpenCode (jamais évalué — constaté au journal du hook et au motif générique `*worktree_remove*`) : reste listé et invocable partout, à signaler en amont ; usage réel nul, fermeture des worktrees par `boilersuit worktree`.
- **Ticket** : —

### IDEA-020 — Titre de session : marquer la fin de sujet
- **Statut** : faite
- **Catégorie** : ergonomie
- **Contexte** : rien ne distinguait, dans la liste des onglets, une session où un sujet restait en cours d'une session où tout était traité : il fallait l'ouvrir pour le savoir. Besoin exprimé : quand la session n'a plus de sujet en cours, le titre change et se préfixe d'une checkmark.
- **Piste** : la règle **`titre-session.md`** (catalogue `rules/`, livrée par le profil `developpement`) — au moment `fin-session` (demande achevée ou refusée), renommer la session `✓ <titre courant>` via `opencode.session_rename` ; dès qu'un nouveau sujet démarre, le préfixe disparaît (le titre reprend celui du sujet, `set_session_title` ou `opencode.session_rename`). Arbitrages actés : déclencheur = demande achevée (fin-session), retrait du préfixe au nouveau sujet, caractère `✓` (cohérent avec les messages existants). Réalisé avec l'assouplissement de la garde anti-écrasement de `ticket-question` : un titre `✓ …` (ou posé après un titre `✓ …`) est un **renommage volontaire**, adopté comme titre souhaité au lieu d'être ré-imposé — sinon la garde écrasait la checkmark dans les sessions à ticket. Limite : un auto-titre tardif après la fin de sujet serait adopté (l'auto-titre d'OpenCode ne se déclenche qu'en ouverture de session).
- **Ticket** : —

### IDEA-021 — Titre de session : marquer l'interaction attendue
- **Statut** : faite
- **Catégorie** : ergonomie
- **Contexte** : suite à IDEA-020, la checkmark disait « plus rien à reprendre » mais rien ne signalait l'inverse actif : une session qui attend une réponse de l'utilisateur (question posée, validation de commit, arbitrage) se lit comme un travail en cours — la question reste invisible dans la liste des onglets.
- **Piste** : étendre la règle **`titre-session.md`** à un second marqueur d'état, le point d'interrogation : `? <titre>` posé dès qu'une interaction explicite est attendue de l'utilisateur, retiré dès sa réponse ; `✓` l'emporte en fin de sujet, les deux ne cohabitent pas. Arbitrages actés : caractère `?` (sobre, demandé tel quel), règle unique à deux marqueurs (un seul propriétaire du préfixe, transitions cohérentes), pose et retrait explicites, pas de marqueur à chaque fin de tour. Réalisé avec la même adaptation de la garde anti-écrasement de `ticket-question` (les renommages préfixés `?`, comme les `✓`, sont des renommages volontaires) — sinon la garde écrasait le marqueur dans les sessions à ticket. Doc utilisateur (conduite du travail, fin de session) et knowledge (`titres-session.md`) alignées. Limite : le pose/retrait repose sur la discipline de l'agent, comme la checkmark.
- **Ticket** : —

### IDEA-022 — Titre de session : marquer le travail en cours et l'avancement
- **Statut** : faite
- **Catégorie** : ergonomie
- **Contexte** : suite à IDEA-021, les marqueurs « ? » et « ✓ » disaient l'attente et la fin, mais le travail qui se poursuit restait le cas muet (pas de préfixe) : dans la liste des onglets, rien ne disait qu'une session travaille encore, ni où en est le travail entrepris.
- **Piste** : étendre la règle **`titre-session.md`** à un troisième marqueur d'état, le travail en cours, et à un compteur d'avancement : `▶ [2/5] <titre>` posé au lancement d'une séance de travail (étapes envisagées évaluées, `[1/1]` pour une étape unique), tenu à jour à chaque étape franchie et à chaque réévaluation du total (`[2/5]` → `[2/6]`). Arbitrages actés : caractère `▶` (sobre, lisible comme « exécution »), compteur **décorrélé** du marqueur — il suit n'importe lequel des trois (`▶ [2/5] …`, `? [2/5] …`, `✓ [5/5] …`), ne change pas quand le marqueur change et tombe avec le sujet (nouveau sujet : préfixe entier retiré, nouvelle évaluation). Réalisé avec la même adaptation de la garde anti-écrasement de `ticket-question` (les renommages préfixés `▶` et les titres au compteur `[n/m]`, comme les `✓` et `?`, sont des renommages volontaires) — sinon la garde écrasait le marqueur dans les sessions à ticket. Ce troisième passage sur la garde a laissé un test de non-régression (`tools/tests/test_title_guard.py`, regex lue dans la source du plugin) : l'écueil silencieux de IDEA-020/021 (marqueur écrasé, aucune suite de tests qui le voyait) est désormais couvert. Doc utilisateur (conduite du travail, fin de session) et knowledge (`titres-session.md`) alignées. Limite : pose, retrait et tenue du compteur reposent sur la discipline de l'agent, comme les autres marqueurs.
- **Ticket** : —

### IDEA-023 — Titre de session : marqueurs posés par le plugin
- **Statut** : faite
- **Catégorie** : ergonomie
- **Contexte** : les marqueurs IDEA-020/021/022 reposaient sur la discipline de l'agent — et ça ne tenait pas : « ? » n'était pas systématique quand une question était posée (outil `question` ou prose), les marqueurs sautaient, l'auto-titre d'OpenCode les écrasait (la garde les adoptait comme « renommage volontaire »), la garde anti-écrasement était **inerte dans les sessions sans ticket** (`desiredTitle` vide), sa regex rejetait les formes compactes (`▶[1/5] …` sans espace), et le compteur `[n/m]` ne se tenait jamais. S'y ajoutait une dérive de livraison : la charge du plugin `profiles` (`data/rules/`) n'était pas régénérée à chaque mise à jour des règles, et les sessions recevaient une règle périmée sans le savoir.
- **Piste** : automatiser les marqueurs dans le plugin de titre (ex `ticket-question`, renommé `session-status-to-title` le 2026-12-12 — son périmètre, titre et marqueurs d'état compris, débordait du nom ; propriétaire du titre), sur événements : `?` posé à l'appel de l'outil `question` (hook `tool.execute.before`) et retiré à sa réponse (`execute.after`, retour au marqueur précédent), `▶` posé au premier outil de travail après un prompt, `✓` posé à l'invocation de `fin-session` (événement `session.skill.activated`), retrait automatique au nouveau sujet (prompt après `✓`). La garde anti-écrasement distingue désormais le renommage **par outil** (`session_rename` : volontaire — l'intitulé change, le marqueur est préservé ; un titre marqué change d'état) de l'**auto-titre** (titre nu non volontaire : l'intitulé change, le marqueur est ré-imposé) — la limite « auto-titre tardif adopté » d'IDEA-020 est levée. Arbitrages actés : périmètre « fiable » — les questions posées en prose et le compteur `[n/m]` (sémantique) sont hors périmètre, le compteur est **retiré de la règle** (reconnu seulement pour normaliser les vieux titres) ; espace optionnel après le marqueur (les formes compactes sont des renommages d'état) ; `✓` hors skill reste un recours manuel. Tests de non-régression étendus (`tools/tests/test_title_guard.py` : regex lue dans la source, formes compactes, dégagement du préfixe, fils de déclencheurs). Règle `titre-session.md` réécrite (l'agent ne gère plus les marqueurs), knowledge (`titres-session.md`), doc utilisateur et `cloture-session-developpement.md` alignées. Limite : la question en prose ne porte pas de marqueur ; les hooks d'outils supposent la table `ToolHooks` d'OpenCode (vérifiée sur la version en place).
- **Ticket** : —

### IDEA-024 — Réduction du dépôt au socle minimal
- **Statut** : faite
- **Catégorie** : autre
- **Contexte** : le socle technique — conteneur OpenCode, runner-app (`project-runner`), runner-host (`host-runner`), conteneur python d'outillage et commandes de pilotage — devait pouvoir être partagé avec des collègues « en l'état », sans la couche profils/assets (catalogues, moteurs, profils de session) qui, elle, trouvera sa place dans un outil dédié (convergence ultérieure, deux outils travaillant ensemble).
- **Piste** : réduire `main` au socle et y faire vivre la version partageable. Réalisé sur le lot `feature/socle-minimal` : la couche assets/profils quitte le dépôt (catalogues `modules/ rules/ skills/ settings/ profiles/ entreprise/`, moteurs `tools/{assets,deps,…,plugin_config}`, commandes `asset/profile/plugin/capability/validate-settings`, plugin `profiles`, settings projet, worktrees/métriques et le verrou d'essai `webtest` qui en dépendait) ; les points de couplage sont coupés (sync ne régénère plus les assets, Compose ne fusionne plus que des drop-ins, diagnostics réduits aux deux runners attendus) ; les runners sont **câblés nativement** (fragments des ex-modules intégrés à `compose.yaml` et au template `opencode.jsonc`, alias host-runner réduits à `list`/`git.push`/`web.open`) ; `install.sh` automatise le premier démarrage, README/INSTALL réécrits autour du socle. Arbitrages actés : aucune settings projet dans le socle (surcharge `APP_SERVICE`/`APP_USER` préservée dans `.env.d`), plugins de session, patch de l'UI web et artefact OpenCode patché hors du socle (OpenCode **stock**, binaire tiré de `ghcr.io/anomalyco/opencode` — la montée de version devient un changement d'une ligne), worktrees et métriques hors socle ; deux **coutures d'extension** discrètes préparent la convergence — `compose.d/*.yaml` (fragments Compose) et `config.d/hooks/post-sync` (génération de config par un outil externe). L'ancien périmètre reste intact et exploitable sur la branche `wip/boilersuit-complet` (point de départ figé avant coupe) : la convergence fera de `main` le socle de l'outillage futur.
- **Ticket** : —

### IDEA-025 — Les modules font partie du socle
- **Statut** : faite
- **Catégorie** : autre
- **Contexte** : la réduction au socle minimal (IDEA-024) avait retiré les modules avec la couche assets/profils ; or les modules — serveurs MCP, sidecars, installations image, règles de session — relèvent de l'**infrastructure**, pas de la méthodologie de session : un collègue qui reçoit le socle doit pouvoir brancher le MCP GitLab, le mail ou Playwright sans attendre l'outil de profils.
- **Piste** : réintégrer le système de modules dans main, **tel qu'on vient de le modifier sur wip** (topologie `auteur/bibliotheque`, identifiant = chemin = `id:`, serveurs MCP alignés sur l'identité du module, purge des copies orphelines de l'instance). Réalisé : catalogue `modules/` et moteurs `module_config`/`assets`/`deps` ramenés de `wip/boilersuit-complet` puis découpés à la **seule famille module** (`depends.settings` toléré mais non évalué — les fragments de settings restent dans l'outillage complémentaire ; parseur YAML unique `common/yaml.py`) ; les runners **redeviennent les modules de socle** `boilersuit/project-runner` et `boilersuit/host-runner` (comportement wip, `default: true`, `disable` refusé sauf `--force`) ; les règles de modules sont livrées par le champ `instructions` du `opencode.jsonc` (région `module-rules`, copies dans le `HOME` d'instance) — le canal du plugin `profiles` n'existant pas dans le socle ; le binaire OpenCode devient la **release officielle glibc épinglée** (version + empreinte sha256, `OPENCODE_ARCH`) dans une base **Debian** choisie pour accueillir les `image/install.sh` des modules (l'image officielle Alpine, binaire musl, ne leur convient pas). Commandes `asset`/`capability` au socle, pré-check des dépendances et diagnostics par module (`check.sh`, prérequis, serveurs attendus) rétablis, coutures `compose.d/` et `config.d/hooks/post-sync` conservées. 313 tests verts.
- **Ticket** : —

### IDEA-026 — La commande `asset` devient `module`
- **Statut** : faite
- **Catégorie** : ergonomie
- **Contexte** : sur le socle, une seule famille d'assets vit — les modules. La commande `asset` et son option `--type` parlaient d'un choix de familles qui n'existe plus ici : « `boilersuit asset enable <projet> x --type module` » pour un monde à une famille.
- **Piste** : renommer la commande `asset` en `module` sur `main`, retire `--type`, et parler « modules » dans les messages et les tableaux (en-tête `ASSET` → `MODULE`, colonne `TYPE` retirée). Réalisé : commande `boilersuit module list|info|enable|disable|generate|check|active|servers|refresh-rules` (couche `cli/commands/modules.py`) ; alias hôtes `boilersuit.asset.list|info` → `boilersuit.module.list|info` (paramètre `type` retiré) ; marqueurs des régions générées portés à « généré par `boilersuit module` », les générations précédentes restant reconnues à la lecture (`LEGACY_BEGINS`) pour que les instances existantes se remettent à jour d'elles-mêmes ; vocabulaire aligné dans README, INSTALL, doc utilisateur, READMEs et `module.yaml` des modules. Le moteur `tools/assets` (protocole `Kind`, registre des familles) reste en place pour l'outillage complémentaire. Garde anti-renommage enrichie des jetons abandonnés (`test_rename_guard.py`). 317 tests verts.
- **Ticket** : —

### IDEA-027 — Providers d'inférence : vanilla par défaut, ajout par commande
- **Statut** : faite
- **Catégorie** : autre
- **Contexte** : le gabarit embarquait deux API d'inférence (MiMo, OVHcloud) et leurs modèles par défaut : toute installation héritait de choix de modèles qui ne la regardaient pas, et ajouter une API passait par l'édition manuelle du JSONC (commentaires, blocs de modèles, chemins de clés à refaire à la main).
- **Piste** : séparer le défaut de l'optionnel — le gabarit n'embarque plus aucun provider (configuration normale d'OpenCode : comptes reliés par `/connect` ou `opencode auth login`), et une commande les gère. Réalisé : `boilersuit provider list|add|remove` écrit la région générée `providers` de `config/opencode.jsonc` (presets `mimo`, `ovhcloud`, `openai-compatible` + saisie libre `--base-url`/`--api-key-env`/`--model`/`--default-model`), pose les défauts `model`/`agents.title.model` et les nettoie au retrait ; clés toujours par `{env:VAR}`, jamais de secret dans le gabarit (versionné). Les presets reproduisent à l'identique les blocs retirés, verrouillé par un test de fidélité. `INSTALL.md` § 1.3 suit : les clés ne sont exigées que par les providers ajoutés (les `env_file` Compose étaient déjà `required: false` — la pile Docker n'a pas bougé). Correctif en passant : `config_env_vars` comptait les commentaires comme des références (`{env:VAR}` cité dans la doc réclamait une variable au diagnostic). 380 tests verts.
- **Ticket** : —

### IDEA-028 — La configuration d'instance devient une surcharge résolue
- **Statut** : faite
- **Catégorie** : autre
- **Contexte** : l'`opencode.jsonc` d'une instance était copié du gabarit à l'initialisation puis jamais mis à jour (seules les régions marquées se régénéraient) : les instances dérivaient du gabarit sans que rien ne le dise, les réglages d'instance se noyaient dans le même fichier que le contenu géré, et la resynchronisation passait par une commande (`sync`) rarement lancée.
- **Piste** : remplacer la copie par une **résolution à la volée** — base du dépôt (lue à jour, jamais copiée) ⊕ modules actifs (calculés en mémoire) ⊕ surcharge d'instance (`opencode.surcharge.jsonc`, écrite à la main, jamais touchée) — rejouée à chaque amorçage (`start`/`restart`) et à chaque changement d'état (module, provider) : plus rien à lancer. Sémantique de fusion : objets fusionnés en profondeur, scalaires et tableaux remplacés par défaut, `$append` pour compléter une liste, grammaire `$…` réservée (`$remove` — suppression d'un réglage de base — viendra sans rupture, son usage lève une erreur explicite). Réalisé : moteur `tools/config_resolve` (fusion + traçage de la provenance par feuille), bascule de `module_config` (les régions ne servent plus qu'à l'édition ciblée de la base par `provider`), commande `config resolve|explain`, `provider add|remove` résolvent toutes les instances enregistrées, la commande `sync` disparaît, guide `docs/utilisateur/surcharges.md`. Attention : les réglages posés à la main dans un `opencode.jsonc` existant sont remplacés par la résolution — à reporter dans la surcharge.
- **Ticket** : —
