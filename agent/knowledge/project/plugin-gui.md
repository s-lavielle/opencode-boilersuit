# Plugins GUI : volets de l'interface (panneaux, slots, pills)

> Fiche de knowledge — mécanisme d'extension de l'UI OpenCode par les
> plugins, ses deux hôtes (Desktop / UI web) et l'apport du patch maison.
> Source : enquête de session (analyse du bundle web servi par l'instance,
> doc officielle `opencode.ai/docs/build/plugins/gui`, sources upstream
> `anomalyco/opencode` tag `v2.3.2`).

## Deux mécanismes d'UI, à ne pas confondre

- **Vues internes** : « Revue », « Terminal », « Ouvrir un fichier »…
  sont des vues **compilées dans l'app** (`windowEntry` natifs :
  `terminal`, `file`, `review`, `details`, `browser`…). Elles s'inscrivent
  dans le même registre de panneaux que les plugins, mais leur code voyage
  avec le produit.
- **Contributions de plugins** (API GUI expérimentale
  `@opencode/plugin/gui`, `./gui-experimental`) : `Panel`
  (`region: "side"` = volet latéral), `Slot` (`session.header`,
  `window.bottom`, `session.location.menu`, `session.panel.end`),
  `ComposerPill`, `Command`, `MenuItem`, `SettingsPage`, `CodeBlock`,
  `Theme`. Le bundle est un **CommonJS précompilé** (preset
  `@opencode/plugin/gui/vite`, Solid JSX, un seul fichier — l'app ne
  charge pas de second chunk).

## Où les bundles GUI sont hébergés

- **OpenCode Desktop** : le processus principal liste les plugins du
  serveur et lit les bundles (`GET /api/plugin/gui?id=`), avec un
  credential qu'il est seul à détenir ; il les pousse aux fenêtres par le
  pont `Bridge` (`bridge.pluginGuis()`, `bridge.on()`).
- **UI web (onglet navigateur), OpenCode ≤ 2.3.2 sans notre patch** : le
  chargeur de l'app (`packages/app/src/runtime/plugin/plugins`) ne se
  monte **que si `Platform.plugins` (le pont) existe** — et la fabrique
  d'hôte web (`packages/app/src/runtime/platform/web.ts`) ne le fournit
  pas. Aucun volet, slot ou pill de plugin ne s'affiche : les registres et
  l'évaluateur de bundles sont pourtant déjà dans le bundle web. C'est le
  seul maillon manquant.

## Le patch maison (validé localement, pas encore soumis upstream)

`patches/opencode-web-plugin-bridge.patch` (appliqué au tag `v<version>`
lors du build de l'image, voir INSTALL-dev « Version d'OpenCode Server »)
:

- `packages/app/src/runtime/plugin/web-bridge.ts` (nouveau) : pont web
  implémentant `pluginGuis()` (lecture `/api/plugin` +
  `/api/plugin/gui?id=`, filtre `shipsPluginGui`), `on()` (relevé
  périodique de l'inventaire, faute d'événement poussé), `configure()`
  (l'app y transmet les endpoints et mots de passe — l'auth est du Basic
  `opencode:<mot de passe>`), et des stubs inertes pour les parties
  natives (Ipc, embeds, menus).
- `packages/app/src/runtime/platform/web.ts` : `plugins:
  createWebPluginBridge()` dans la plateforme.
- `packages/cli/src/services/web-ui.ts` : ajout de `'unsafe-eval'` au
  `script-src` de la CSP — l'évaluation des bundles GUI passe par
  `Function()` (host `@opencode/plugin/gui`), bloquée par la politique par
  défaut dans un onglet navigateur (constat : `EvalError: call to
  Function() blocked by CSP`). C'est la même latitude qu'Electron accorde
  déjà à ces bundles ; arbitrage assumé sur une origine locale
  (127.0.0.1, authentifiée).

Points de vigilance :

- **Auth** : les requêtes du pont utilisent d'abord les identifiants
  ambiants de la page (cookies de session) ; le mot de passe reçu par
  `configure` (protocole du pont) n'est envoyé qu'en repli après un
  refus — un Basic erroné ferait échouer une requête que le cookie
  autorise (constat : le jeton d'appairage est refusé en Basic alors que
  le cookie authentifie).
- **Build découplé** : le binaire patché est pré-construit dans l'image
  artefact `opencode-patched:<version>` (`Dockerfile.opencode`, voir
  INSTALL-dev) — les rebuilds courants de l'image d'une instance ne
  rebâtissent pas les sources d'opencode.
- **Montée de version** : revalider le patch
  (`git apply --check`) sur le nouveau tag ; le rebaser sur
  `packages/app/src/runtime/` s'il ne s'applique plus. L'API GUI est
  marquée *expérimentale* côté upstream.
- **Suite upstream** : notre issue
  [#69386](https://github.com/anomalyco/opencode/issues/69386) (2026-12-09)
  est clôturée en doublon de
  [#60976](https://github.com/anomalyco/opencode/issues/60976) — la demande
  canonique, ouverte depuis le 2026-10-31 et toujours suivie. Deux draft PR
  la traitent déjà, **sans `'unsafe-eval'`** :
  [#62608](https://github.com/anomalyco/opencode/pull/62608) (opt-in
  `experimental.plugin_gui_web`, évaluation par import `blob:`) et
  [#61950](https://github.com/anomalyco/opencode/pull/61950) (chargement par
  défaut, module same-origin à jetons à usage unique, CSP inchangée).
  Direction actée (2026-12-11) : opt-in admin + CSP plus étroite que
  `'unsafe-eval'` — **ne pas ouvrir de PR maison**, notre volet CSP n'est
  pas à porter upstream. Notre apport utile : notes d'implémentation sur
  #60976 (auth cookie-first avec liens d'appairage — le jeton d'appairage
  est refusé en Basic alors que le cookie authentifie ; polling 5 s faute
  de flux push, à comparer avec `plugin.updated`) et retour de test des PR
  sur notre stack (Docker auto-hébergé, liens d'appairage, Firefox) — elles
  n'ont été testées que sur Chromium/Edge. GitHub notifie l'auteur de
  l'issue à chaque commentaire : le relais est automatique. À la fusion
  d'une des PR : abandonner le volet CSP du patch pour l'option retenue et
  suivre la montée de version ci-dessus.

## Le volet « Session » du plugin `profiles`

- Partie serveur (`plugins/profiles/index.ts`) : pont RPC
  `profiles.activeProfile(sessionID)` (+ événement `changed`), exposant
  l'état du profil depuis le storage du plugin (`active:<sid>`) — seule
  source de vérité, insensible à la troncature d'historique.
- Partie GUI (`plugins/profiles/gui-src/` → `gui-experimental.cjs`) :
  panneau « Session » (profil actif, description, choisi ou par défaut).
  Chaîne de build : `npm install && npm run build` dans `gui-src/`
  (Vite + preset GUI) ; le bundle construit est versionné et copié dans
  l'instance par `plugin_config.install` (les sources `gui-src/` et
  `node_modules` sont exclus de la copie, cf. `COPY_IGNORE`).

## Le plugin `session-tabs` : ouvrir des onglets depuis une session

- **Constat (validé en session, 2026-12-10)** : `ctx.tabs.*` (ouvrir,
  focaliser, déplacer, fermer un onglet) n'existe que dans le processus
  du client ; **aucune route serveur** ne commande l'ouverture d'un
  onglet (`POST /api/session/{id}/view` est un accusé de lecture). Une
  session créée par l'API (`POST /api/session`) existe côté serveur mais
  ne s'ouvre pas seule dans le client — ni en Desktop, ni en UI web.
- Partie serveur (`plugins/session-tabs/index.ts`) : file de demandes
  (`request` / `pending` / `ack` + événement `changed`), dédupliquée par
  session, persistée dans le storage du plugin.
- Partie GUI (`plugins/session-tabs/gui-src/` →
  `gui-experimental.cjs`) : relecture périodique de la file (~1 s), puis
  `ctx.tabs.open({server, id}, {focus})` — idempotent, une session déjà
  ouverte garde son onglet — et acquittement. La clé de serveur vient
  d'une session déjà montée, en repli `sidecar`.
- **Patron réutilisable** : la route RPC
  `/api/rpc/<id-du-plugin>/<méthode>` (corps `{"input": …}`, réponse
  `{"output": …}`) est atteignable depuis une session par `opencode api
  post` — le même canal que le volet `profiles`
  (`/api/rpc/profiles/activeProfile`). C'est la passerelle des actions
  GUI demandées par un agent : côté serveur on décrit une intention,
  côté GUI on la consomme.
- **Chargement à chaud** : un plugin nouvellement installé (copie par
  `plugin_config.install` + région `plugins` régénérée) est chargé sans
  redémarrage d'instance — son bundle GUI étant servi
  (`GET /api/plugin/gui?id=`) et consommé par le client en quelques
  secondes. Constaté en ajoutant `session-tabs` à une instance en
  fonctionnement.

## La zone « Revue » : contrat fermé, elle suit la session

- La zone « Revue » du volet latéral est alimentée par le contrat GUI
  `review.changes` (`gui/review.d.ts`), **fourni par la vue de revue de
  l'app**. `ctx.provide()` refuse tout contrat dont l'identifiant n'est
  pas celui du plugin (`<id>.<name>`) : un autre plugin ne peut ni
  alimenter ni remplacer ce contrat ; `ctx.use(Changes)` reste lisible et
  appelable (`open`, `focus`, `watch`).
- Elle montre les changements de la **session routée** (son répertoire de
  travail), en trois modes : `working` (non commité), `branch` (commits
  de la branche contre une `base`), `committed` — servis par
  `GET /api/vcs/diff` (`location[directory]`, `mode`, `base`), qui
  accepte n'importe quel répertoire.
- Conséquence (constaté le 2026-12-15) : pour afficher la revue d'un
  worktree, il faut y router la session —
  `POST /api/session/{id}/move {"directory": <absolu>}` (équivalent
  agent : l'outil `opencode.session_move`).

## Limites connues

- Le relevé périodique du pont web (5 s) remplace l'événement poussé du
  Desktop : un changement de plugin GUI est vu « au plus tard dans les
  5 s ».
- `manager.enable/disable/reload` sont inertes côté web (pas de route
  serveur) : la page Extensions ne pilote pas les plugins depuis l'UI web.
- Les Ipc de plugin sont inactifs sur le web (comportement upstream).
