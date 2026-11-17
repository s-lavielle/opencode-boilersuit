# Profils de session

> Première rédaction : 2026-11-17. Concerne `profiles.yaml`,
> `tools/profile_config/`, la commande `profile`, le plugin
> `plugins/profiles/` et la règle `rules/profils-session.md`. Modèle
> conceptuel : `business/assets-enfichables.md` (section « Profils de
> session »).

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

- `profiles.yaml` par source (racine du dépôt, `entreprise/`), un nom
  unique entre les sources. Clés d'un profil : `description`, `default`
  (socle : toujours disponible), `includes` (assets du profil,
  clés `modules` / `skills` / `rules` / `contexts`, listes en forme
  bloc).
- Disponibilité par projet : manifeste `<config-dir>/profiles.yaml`
  (`enabled` / `disabled`), sémantique des fragments de contexte :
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
  (rafraîchie par `profile enable|disable`).

**Pourquoi précalculer** (validé, 2026-11-17) : dans le conteneur
OpenCode, le checkout opencode-docker n'est pas monté — ni la CLI ni
les catalogues ne sont joignables depuis le plugin. Tout ce qui dépend
des catalogues est écrit à l'installation ; le plugin ne lit que
l'instance (copies `rules/`, `skills/`, `modules/<nom>/rules/`). Ordre
à respecter : installation (copie propre, qui efface `data.json`) puis
génération des données — `profile generate` et la `sync` l'assurent.

### En session (plugin installé)

- Outils `profile_list` / `profile_activate` ; la règle socle
  `profils-session` (conditionnée à la présence du plugin) orchestre la
  question d'ouverture, une seule fois par session.
- **Rappel d'ouverture** : au premier prompt, si aucun profil n'est
  actif, le plugin injecte un message synthétique qui relance la règle
  (patron du plugin `ticket-question`, repli `prompt` en `queue`). Pourquoi :
  une règle d'ouverture textuelle a été **sautée en session réelle** (le
  modèle a préféré clarifier la demande), alors que les rappels
  synthétiques sont suivis — le rappel rend la question fiable.
- `profile_activate` injecte le contenu des assets en entrées
  d'instructions, clés `profil-<type>-<nom>` :
  - règles et règles de modules : leur texte (copies d'instance
    `<config-dir>/rules/`, `<config-dir>/modules/<nom>/rules/`, déjà
    dépouillées de leur frontmatter) ;
  - skills : index (nom, description, chemin du `SKILL.md` d'instance) —
    le contenu reste à charger à la demande ;
  - fragments de contexte : rien à charger.
- Le profil actif est porté par l'entrée `profil-actif` et le stockage
  plugin par session (un rechargement de plugin conserve l'état).
- Changement de profil : les entrées du profil précédent sont retirées ;
  OpenCode annonce chaque suppression en frontière de step.

### Masquage des modules absents du profil

- Les espaces de noms MCP des modules absents du profil (table du
  `data.json`, calculée depuis les `mcp.jsonc`) sont retirés du
  catalogue Code Mode (bloc système **et** messages catalogue, voir
  `opencode-contexte-session.md`) et de la carte d'outils de chaque
  requête ; le hook de permissions refuse leur invocation.
- **Limite** : le serveur reste connecté au niveau instance — le
  masquage est par session, ce n'est pas une déconnexion. Les outils
  apportés par les plugins de modules (ex. `set_session_title`) ne sont
  pas encore rattachés à leur module et restent visibles.

### Transition (contournement #51341)

Les règles activées au projet restent aussi dans le bundle `AGENTS.md`
de l'instance : un asset peut apparaître en double (bundle + entrée
de profil). Quand les profils prennent le relais, le bundle devra se
limiter au socle.

### Choix de conception (validés, 2026-11-17)

- **Profil = graines, pas un nœud** : pas de cycle possible avec les
  assets ; la fermeture reste calculée par le moteur existant.
- **Manifeste central `profiles.yaml`** (et non des tags sur les
  assets) : lecture explicite de la composition de chaque profil.
- **Tout y compris MCP** : masquage par session, avec les limites
  ci-dessus assumées dès le choix.
