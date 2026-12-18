# Profils de session

> Première rédaction : 2026-11-17. Concerne `profiles.yaml`,
> `tools/profile_config/`, la commande `profile`, le plugin
> `plugins/profiles/` et la règle `rules/profils-session.md`. Modèle
> conceptuel : `business/assets-enfichables.md` (section « Profils de
> session »). Mise à jour : 2026-11-19 — contexte chargé vs skills
> disponibles ; 2026-11-20 — reprise de session : état du profil,
> clause anti re-demande, limites connues. Mise à jour : 2026-11-26 —
> charge du plugin : périmètre livré et avertissement « contenu
> introuvable ». Mise à jour : 2026-11-27 — clés `includes` (`settings`,
> et non `contexts` — suivi du renommage). Mise à jour : 2026-11-28 —
> masquage des blocs `<mcp_instructions>` (fuite observée en session) ;
> puis profil `minimal` par défaut activé à l'ouverture, saut des règles
> `bundle`, guides MCP condensés (`guide-mcp.md`) et retrait de la
> région `loaded-rules` du AGENTS.md (double injection). Mise à jour :
> 2026-12-10 — source textuelle `profiles/` (un Markdown par profil,
> sans frontmatter, simple description du travail) ; `profiles.yaml`
> devient un artefact **composé par déduction** (skill
> `generer-profils`).

## En bref

Un profil regroupe des assets (modules, skills, règles, fragments
de contexte) chargés **ensemble dans une session**, choisi par
l'utilisateur en début de session : la session ne porte que le contexte
du travail demandé. Le profil est un **ensemble nommé de graines** — pas un
asset, pas un nœud du graphe de dépendances — sa charge est la fermeture
`tools/deps/` de ses assets. Le chargement se fait en **entrées
d'instructions par session** ; le profil pilote aussi le **masquage**
des outils MCP des modules absents.

## En détail

### Catalogue et état

- Source de vérité : `profiles/` (racine du dépôt), un Markdown par
  profil — simple description du travail, sans frontmatter ni liste
  d'assets (convention : `profiles/README.md`). `profiles.yaml` par
  source (racine du dépôt, `entreprise/`) en est **composé par
  déduction** — skill `generer-profils` : comprendre le texte, recouper
  avec les briques disponibles et leurs dépendances, confirmer les
  choix douteux — et ne s'édite jamais à la main. Un nom de
  profil est unique entre les sources. Clés d'un profil : `description`, `default`
  (socle : toujours disponible), `includes` (assets du profil,
  clés `modules` / `skills` / `rules` / `settings` et `capabilities`,
  listes en forme bloc). Les modules se désignent par **compétence**
  (`capabilities : [forge]`) ; un nom de module direct reste lu, mais
  est signalé « à migrer » (voir `systeme-dependances.md`).
- Disponibilité par projet : manifeste `<config-dir>/profiles.yaml`
  (`enabled` / `disabled`), sémantique des fragments de settings :
  **sans manifeste, tous les profils sont disponibles** — le
  comportement des projets existants ne change pas avant le premier
  `profile enable|disable`. État `(socle ∪ enabled) − disabled`.
- Commandes : `profile list [<projet>]`, `profile info <nom>`
  (fermeture « tire aussi », assets inconnus, en attente, modules
  non actifs dans le projet), `profile enable|disable <projet> [nom…]`,
  `profile generate <projet>` (installation + données, voir plus bas).
  L'activation d'un profil ne touche jamais à l'activation des
  assets au projet (les modules gardent leur coût infrastructure).

### Installation (plugin cœur)

`plugins/` du dépôt porte les **plugins cœur**, installés sur toute
instance par `profile generate` (et la `sync`) — mécanique
`tools/plugin_config/` :

- copie propre de `plugins/profiles/` vers
  `<config-dir>/plugins/profiles/` et inscription dans le tableau
  `plugins` du `opencode.jsonc` (région générée, plugins cœur en tête
  des plugins de modules) ;
- **`data.json` précalculé** dans le répertoire du plugin : descriptions,
  fermetures de dépendances, inconnus / « en attente », table des
  serveurs MCP par module (base du masquage), disponibilité des profils
  (rafraîchie par `profile enable|disable`), règles `bundle` déjà
  livrées par `instructions` (jamais ré-injectées), guides MCP
  condensés (convention `guide-mcp.md`, clé `guidance`) ;
- **charge `data/`** : les textes des assets de la fermeture (règles,
  règles de modules, skills), frontmatter des règles retiré.

**Pourquoi précalculer** (validé, 2026-11-17) : dans le conteneur
OpenCode, le checkout opencode-boilersuit n'est pas monté — ni la CLI ni
les catalogues ne sont joignables depuis le plugin. Tout ce qui dépend
des catalogues est écrit à l'installation ; le plugin ne lit que sa
propre charge. Les artefacts générés (`data.json`, `data/`) survivent
aux recopies du plugin (`plugin_config`, 2026-11-18) : régénérer la
config ne les efface plus.

### En session (plugin installé)

- Outils `profile_list` / `profile_activate` ; la règle socle
  `profils-session` (conditionnée à la présence du plugin) orchestre la
  question d'ouverture, une seule fois par session.
- **Profil par défaut** (2026-11-28) : le premier profil socle
  (`default: true`) disponible — `minimal`, aucun module — est **activé
  silencieusement** au premier prompt, tant que l'utilisateur n'a pas
  choisi (`chosen:<sid>`) : le masquage des modules s'applique dès le
  premier tour, et « pas de profil » conserve ce profil minimal.
  L'activation silencieuse (`activate(…, explicit = false)`) ne marque
  pas `chosen` et n'émet pas le rappel post-activation — la question
  d'ouverture reste portée par la règle et le rappel d'ouverture.
- **Rappel d'ouverture** : au premier prompt, si l'utilisateur n'a pas
  encore choisi de profil, le plugin injecte un message synthétique qui
  relance la règle (patron du plugin `session-status-to-title`, repli `prompt`
  en `queue`). Pourquoi : une règle d'ouverture textuelle a été
  **sautée en session réelle** (le modèle a préféré clarifier la
  demande), alors que les rappels synthétiques sont suivis — le rappel
  rend la question fiable.
- **Ouverture orchestrée** (2026-11-18) : après `profile_activate`, un
  rappel synthétique générique pousse les consignes d'ouverture des
  règles du profil (« pose-les avec l'outil `question` si disponible » —
  affichage structuré). Les autres rappels d'ouverture
  (ex. `session-status-to-title`) sont **suspendus** quand le plugin profiles
  gère l'instance : la question du ticket n'arrive qu'après le choix du
  profil, jamais en « pas de profil », jamais pour un profil sans
  forge. Chaque règle porte sa propre ouverture (source de vérité).
- `profile_activate` injecte le contenu des assets en entrées
  d'instructions, clés `profil-<type>-<nom>` :
  - règles et règles de modules : leur **texte complet**, lu dans la
    charge du plugin (`data/rules/`, `data/modules/` — frontmatter des
    règles retiré à la génération) ;
  - skills : **chargement paresseux** (2026-12-02) — installé dans
    l'instance (`<config-dir>/skills/<nom>/SKILL.md`), le corps n'est
    pas injecté : sa description est au catalogue `available_skills` et
    l'outil `skill` charge le corps à l'invocation. Repli : le corps
    reste injecté quand le skill est absent de l'instance (seul
    chemin), signalé « Repli » dans le rapport d'activation. Pourquoi :
    ~20,5 ko de corps de skills relus à chaque appel LLM sans servir
    (constat de session `ses_dc98b3383ffeKrbM9ieSC16W18`,
    `instruction_entry`) ;
  - fragments de settings : rien à charger ;
  - une règle `bundle: true` est **sautée** (clé `bundle` du
    `data.json`) : déjà livrée par `instructions`, jamais deux fois —
    signalée « Déjà en contexte (bundle) » dans le rapport.
- Le profil actif est porté par l'entrée `profil-actif` et le stockage
  plugin par session (un rechargement de plugin conserve l'état).
- Changement de profil : les entrées du profil précédent sont retirées ;
  OpenCode annonce chaque suppression en frontière de step.

### Charge du plugin : périmètre livré (2026-11-26)

- La charge (`data/`) est **réécrite intégralement** par `boilersuit`
  (`profile_config/sync.py`, `_write_payload`) : elle ne porte que les
  assets **voulus par l'instance** — socle ∪ activés − désactivés
  (« non activé n'existe pas ») — pas le catalogue entier.
- Un asset du profil absent de la charge est signalé à l'activation par
  **« contenu introuvable »** — formulation trompeuse : le contenu
  existe dans le dépôt, c'est sa **livraison** qui manque. Deux causes
  observées le 2026-11-26 (activation du profil `developpement`) :
  - `module zereight/mcp-gitlab` : ni socle ni activé dans l'instance (manifeste
    `modules.yaml`) → non livré ;
  - `module boilersuit/project-runner` : signalé alors que sa charge contenait ses
    fichiers — **cause non résolue**. Hypothèse non confirmée : charge
    en cours de régénération par une session voisine (`data/` effacée
    puis réécrite par `_write_payload`).
- **Corollaire de diagnostic** : un avertissement « introuvable » ne dit
  pas que le contenu manque du dépôt — vérifier l'état d'activation de
  l'instance (`modules.yaml`, `boilersuit asset list`) et la fraîcheur de
  la charge avant de chercher une anomalie de catalogue.
- **La charge est un instantané, régénéré par `boilersuit`** (constat
  2026-12-12) : seules `profile generate`, `profile enable|disable` et
  les synchros (`sync`, `start`, `restart`) la réécrivent — `asset
  generate`, `asset enable|disable` et `validate-settings` la laissent en
  l'état. Un asset modifié dans le catalogue (règle, skill, règle de
  module) **n'arrive en session qu'après une régénération** : sinon la
  session reçoit l'ancien texte, sans aucun avertissement. Observé : la
  règle `titre-session` enrichie des marqueurs `▶`/`?` (2026-12-09) a été
  livrée périmée pendant 3 jours — les sessions ne voyaient que la
  checkmark `✓`, la règle « ne fonctionnait pas ». Après toute évolution
  de règle/skill/module : régénérer, puis vérifier (`grep` du texte
  attendu dans `plugins/profiles/data/`).

### Reprise de session (2026-11-20)

**Où vit l'état du profil** — deux écritures, toutes deux indexées par
l'identifiant de session (opencode.db) :

- le stockage plugin (table `kv`) : clés `plugin:<id-hex>:active:<sid>`,
  `chosen:<sid>` (profil choisi par l'utilisateur) et `nudged:<sid>`
  (rappel d'ouverture déjà envoyé) ;
- l'entrée d'instructions `profil-actif`, avec les entrées
  `profil-<type>-<nom>` des assets chargés.

Les entrées d'instructions sont transportées dans l'historique comme
**messages `system` uniques** (« Instructions updated: api/… », blocs
`<context key=…>`) — elles ne sont pas réinjectées à chaque requête.

**Diagnostic** (session « Alternatives au MCP Thunderbird pour agents ») :
après interruption, la phrase de réveil « relance la session » a été lue
comme un **redémarrage** : l'agent a rejoué l'ouverture de session et
re-demandé le profil, alors que l'état était intact (kv, entrées et
marqueur en historique). La clause « ne pas reposer la question » de la
règle était surchargée par la lecture littérale de la demande. La phrase
« relance la commande » n'a pas eu cet effet — d'où le côté intermittent.

**Correction** : clause dans `rules/profils-session.md` (commit
b3e4664) — quelle que soit la formulation, une reprise après interruption
est une reprise de travail, jamais un redémarrage : la sélection ne rouvre
que sur une demande explicite de changement de profil.

**Limites connues** (constatées dans opencode.db) :

- les sessions filles (sous-agents) n'héritent d'aucune entrée ni état
  de leur parent ;
- les clés `active:`/`nudged:` ne sont pas nettoyées à la suppression
  d'une session — des clés orphelines subsistent ;
- un historique compacté ou tronqué peut faire disparaître le marqueur
  `profil-actif` ; le rappel synthétique ne se redéclenche pas alors
  (état kv intact), c'est la règle seule qui s'applique — d'où l'intérêt
  de la clause, qui ne dépend pas du marqueur.

### Masquage des modules absents du profil

- Les espaces de noms MCP des modules absents du profil (table du
  `data.json`, calculée depuis les `mcp.jsonc`) sont retirés du
  catalogue Code Mode (bloc système **et** messages catalogue, voir
  `opencode-contexte-session.md`), de la carte d'outils de chaque
  requête **et des blocs `<mcp_instructions>`** ; le hook de permissions
  refuse leur invocation.
- **Blocs `<mcp_instructions>`** (2026-11-28, commit cd0d3f2) : OpenCode
  injecte pour chaque serveur connecté un bloc de présentation dans le
  prompt système. Le masquage initial ne couvrait que les outils :
  constaté en session réelle, les consignes de `mail-imap` restaient
  lisibles avec le profil `developpement`. `stripServerInstructions`
  retire les sections `<server name="…">` des espaces de noms masqués
  (parties et messages système), puis le bloc entier quand il ne reste
  aucun serveur. **Leçon** : le masquage doit couvrir tous les canaux
  par lesquels un serveur entre dans la session, pas seulement le
  catalogue d'outils.
- **Définitions MCP sans règles** (2026-11-28, puis 2026-11-29) : un
  module qui porte un `guide-mcp.md` à sa racine fait **remplacer** le
  texte de présentation de ses serveurs par ce contenu
  (`replaceServerInstructions`, clé `guidance` du `data.json`) — y
  compris sans profil actif : c'est un allègement, pas un périmètre. Un
  fichier réduit à du frontmatter **supprime** la présentation. Règle
  d'or : une définition n'embarque jamais de règle de session — les
  règles vivent dans `rules/` du module (ex. `rules/guide-mcp.md`,
  `rules/session-mail.md`), chargées avec le profil. Pourquoi : les
  présentations de `github` (6 730 caractères, tutoriel Projects) et
  `mail-imap` (consignes de rédaction) entraient dans **toute** session ;
  le détail vit dans le skill `github-requetage`, chargé à la demande.

### Permissions de session (2026-11-29)

Le plugin pose à chaque activation (`ctx.session.update`, règles de
permissions **par session**) les refus des serveurs MCP des modules
absents du profil : `<ns>_*` (outils), `opencode_list_mcp_resources`
(ressource = nom du serveur) et `opencode_read_mcp_resource`
(`<ns>:*`). OpenCode fait alors le ménage **lui-même, par session** :

- les outils refusés deviennent **invisibles** — carte d'outils,
  catalogue Code Mode **et `search`** : l'annuaire de découverte est par
  session (constaté : `search('github')` → 0 entrée en profil `minimal`,
  92 en profil `developpement`, sessions concurrentes indépendantes) ;
- la présentation du serveur est **omise** par OpenCode (instructions
  d'un serveur dont tous les outils sont refusés) ;
- le listing des resources est **refusé** dès qu'un serveur est hors
  profil (sémantique « tout refus = refus de l'opération » — pas de
  filtrage fin par serveur ; la lecture `read` reste ouverte pour les
  serveurs du profil) ;
- **Code Mode est conservé** : les outils des modules du profil
  s'appellent comme avant (`execute`, `search`), vérifié en session
  (appels github fonctionnels) ;
- coût de contexte **nul** : ces règles ne vont pas dans le prompt.

Le masquage par requête (scrub des présentations, carte d'outils, hook
de permissions) reste en place comme garde-fou. **Limites** : les
serveurs restent connectés au niveau instance — seule la vue `/mcps` ou
la lecture du `opencode.jsonc` trahit leur présence, aucun contenu de
module n'entre dans la session ; l'outil `set_session_title` (plugin de
module) n'est pas rattaché à un module et reste visible.

### Outils de confort par profil (`hide_tools`, 2026-11-29)

La clé `hide_tools` de `profiles.yaml` liste les motifs d'actions
d'outils **masqués** dans la session du profil (mêmes permissions de
session : refusés = invisibles, carte d'outils comme annuaire `search`).
Valeurs tirées de l'usage observé (120 sessions) : la génération
d'images, `opencode_models` et les resources MCP n'ont **jamais** servi ;
`opencode_session_move` et les worktrees ne servent qu'en
`developpement`. Décision utilisateur : `subagent`, `websearch`,
`set_session_title` et `session_rename` restent **partout**.

- **Deux nommages à couvrir** : l'action et le nom d'outil diffèrent
  pour la génération d'images (`generate_image` /
  `experimental_image_generate`) — les deux motifs sont déclarés ; les
  worktrees se déclarent `opencode_worktree_*` + `worktree_*` ;
- **Gain mesuré** : session `minimal` 10 450 → **8 895 tokens** de
  préfixe (catalogue Code Mode 6 586 → 1 592 car.) ; depuis le début du
  chantier : 14 800 → 8 895 (−40 %) ;
- **Limite — `opencode.worktree_remove` échappe aux permissions**
  (constaté 2026-11-29) : l'outil n'est **jamais évalué** par le système
  de permissions — ni refus, ni masquage ne l'atteignent (vérifié au
  journal du hook `evaluate`, et avec un motif générique
  `*worktree_remove*`). Il reste listé et invocable dans toute session :
  trou côté OpenCode, à signaler en amont. Son usage réel est nul et la
  fermeture des worktrees passe par `boilersuit worktree` (runner hôte).
- **Limites** : le serveur reste connecté au niveau instance — le
  masquage est par session, ce n'est pas une déconnexion. Les outils
  apportés par les plugins (ex. `set_session_title`) ne sont pas rattachés
  à un module et restent visibles.

### Bundle et profils (contrat de contexte, 2026-11-18)

**La session ne porte que le contexte du profil choisi.** Les règles
marquées `bundle: true` dans leur frontmatter — le socle d'ouverture,
`profils-session` et `settings-projet` — sont livrées par le champ
`instructions` du `opencode.jsonc` (l'assemblage `loaded-rules` du
AGENTS.md, contournement #51341, est **retiré** depuis le 2026-11-28 :
les deux canaux injectaient les mêmes textes, payés deux fois). Le
plugin **saute** ces règles à l'injection (clé `bundle` du `data.json`).
Tout le reste (règles de travail, règles de modules, skills complets)
est **embarqué dans la charge du plugin** (`data/`) et livré par les
entrées du profil. Une session « pas de profil » ne voit donc que le
socle.

- la clé `bundle` distingue « toujours chargé » de « chargé par le
  profil » (frontmatter des règles, `assets.catalog.Asset`) ;
- le veto d'activation reste : un asset `disabled` dans le projet n'est
  pas livré (« non activé n'existe pas ») ;
- une règle ni `bundle: true` ni portée par un profil n'est chargée
  nulle part : `profile generate` le signale, et `profiles.yaml` répartit
  la conduite de session dans chaque profil ;
- pourquoi les textes sont embarqués : la session ne doit dépendre
  d'aucune copie d'instance ni d'état pour lire un asset — la charge se
  suffit à elle-même, y compris en mode container.

### Contexte chargé vs skills disponibles (2026-11-19)

Le profil décide du **contexte chargé** (entrées d'instructions), pas de
la **disponibilité des skills** : un skill installé dans l'instance
reste joignable par l'outil `skill` même s'aucun profil ne le charge
dans ses `includes` — constaté sur `maj-knowledge`, absent du profil
`developpement`. Conséquences :

- `fin-session` juge les sauvegardes proposées à la **disponibilité**
  du skill (`sauve-context`, `maj-knowledge`), pas à son chargement par
  le profil ;
- enrichir un profil d'un skill change le **contexte livré** en début de
  session (sa procédure est en contexte d'ouverture), pas son
  accessibilité ;
- autre cause de skill indisponible, distincte du profil : une
  **dépendance non satisfaite** laisse le skill « en attente » (jamais
  installé, donc non invoquable) — constaté le 2026-11-20 sur
  `demarrer-session-developpement` ; diagnostic dans `systeme-dependances.md`,
  « Diagnostiquer les en attente ».

### Choix de conception (validés, 2026-11-17)

- **Profil = graines, pas un nœud** : pas de cycle possible avec les
  assets ; la fermeture reste calculée par le moteur existant.
- **Manifeste central `profiles.yaml`** (et non des tags sur les
  assets) : lecture explicite de la composition de chaque profil.
- **Tout y compris MCP** : masquage par session, avec les limites
  ci-dessus assumées dès le choix.
