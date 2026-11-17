# Profils de session

> Première rédaction : 2026-11-17. Concerne `profiles.yaml`,
> `tools/profile_config/`, la commande `profile`, le plugin
> `plugins/profiles/` et la règle `rules/profils-session.md`. Modèle
> conceptuel : `business/dispositifs-enfichables.md` (famille « profils »).

## En bref

Un profil regroupe des dispositifs (modules, skills, règles, fragments
de contexte) chargés **ensemble dans une session**, choisi par
l'utilisateur en début de session : la session ne porte que le contexte
du travail demandé. Le profil est un **ensemble nommé de graines**, pas
un nœud du graphe de dépendances — sa charge est la fermeture
`tools/deps/` de ses dispositifs. Le chargement se fait en **entrées
d'instructions par session** ; le profil pilote aussi le **masquage**
des outils MCP des modules absents.

## En détail

### Catalogue et état

- `profiles.yaml` par source (racine du dépôt, `entreprise/`), un nom
  unique entre les sources. Clés d'un profil : `description`, `default`
  (socle : toujours disponible), `includes` (dispositifs du profil,
  clés `modules` / `skills` / `rules` / `contexts`, listes en forme
  bloc).
- Disponibilité par projet : manifeste `<config-dir>/profiles.yaml`
  (`enabled` / `disabled`), sémantique des fragments de contexte :
  **sans manifeste, tous les profils sont disponibles** — le
  comportement des projets existants ne change pas avant le premier
  `profile enable|disable`. État `(socle ∪ enabled) − disabled`.
- Commandes : `profile list [<projet>]`, `profile info <nom>`
  (fermeture « tire aussi », dispositifs inconnus, en attente, modules
  non actifs dans le projet), `profile enable|disable <projet> [nom…]`.
  L'activation d'un profil ne touche jamais à l'activation des
  dispositifs au projet (les modules gardent leur coût infrastructure).

### En session (plugin `plugins/profiles/`)

- Outils `profile_list` / `profile_activate` ; la règle socle
  `profils-session` (conditionnée à la présence du plugin) orchestre la
  question d'ouverture, une seule fois par session.
- `profile_activate` injecte le contenu des dispositifs en entrées
  d'instructions, clés `profil-<type>-<nom>` :
  - règles et règles de modules (`modules/<nom>/rules/*.md`) : leur
    texte, frontmatter retiré ;
  - skills : index (nom, description, chemin du `SKILL.md`) — le
    contenu reste à charger à la demande ;
  - fragments de contexte : rien à charger.
- Le profil actif est porté par l'entrée `profil-actif` et le stockage
  plugin par session (un rechargement de plugin conserve l'état).
- Changement de profil : les entrées du profil précédent sont retirées ;
  OpenCode annonce chaque suppression en frontière de step.

### Masquage des modules absents du profil

- Les serveurs MCP sont rattachés à leur module par les clés de
  `modules/<nom>/mcp.jsonc`. Les espaces de noms des modules absents du
  profil sont retirés du catalogue Code Mode (bloc système **et**
  messages catalogue, voir `opencode-contexte-session.md`) et de la
  carte d'outils de chaque requête (`delete event.tools`) ; le hook de
  permissions refuse leur invocation.
- **Limite** : le serveur reste connecté au niveau instance — le
  masquage est par session, ce n'est pas une déconnexion. Les outils
  apportés par les plugins de modules (ex. `set_session_title`) ne sont
  pas encore rattachés à leur module et restent visibles.

### Transition (contournement #51341)

Les règles activées au projet restent aussi dans le bundle `AGENTS.md`
de l'instance : un dispositif peut apparaître en double (bundle + entrée
de profil). Quand les profils prennent le relais, le bundle devra se
limiter au socle.

### Choix de conception (validés, 2026-11-17)

- **Profil = graines, pas un nœud** : pas de cycle possible avec les
  dispositifs ; la fermeture reste calculée par le moteur existant.
- **Manifeste central `profiles.yaml`** (et non des tags sur les
  dispositifs) : lecture explicite de la composition de chaque profil.
- **Tout y compris MCP** : masquage par session, avec les limites
  ci-dessus assumées dès le choix.
