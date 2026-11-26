# Alias de projets : noms courts pour les chemins

> Première rédaction : 2026-11-26. Concerne `tools/instance/aliases.py`,
> `tools/cli/commands/alias.py`, la commande `alias` et le registre
> `opencode-home/aliases.yaml`. Complète `README.md` (« Alias de
> projets »).

## En bref

Les commandes `boilersuit` qui prennent un `<projet>` (et les `<repo>`
des worktrees) acceptent un **alias** en plus d'un chemin complet :
`boilersuit validate-settings stgs` au lieu du chemin absolu. Le
registre est un état local du checkout (`opencode-home/aliases.yaml`,
hors versionné, comme `.env.d/`).

**Décision utilisateur** : alias **explicites uniquement** — pas de
résolution implicite par nom de projet géré (`boilersuit list`) ; chaque
alias est déclaré à la main ou via `alias add`.

## En détail

### Registre (`opencode-home/aliases.yaml`)

- Format minimal `nom: "chemin"` (mapping plat, `#` pour les
  commentaires), lu par le parseur YAML sous-ensemble de
  `project_settings/yaml.py`, écrit avec les mêmes conventions de
  guillemets (`_quote`).
- Réécrit **intégralement** par `alias add` / `alias remove` (entrées
  triées, entête standard) : un commentaire ajouté à la main n'y survit
  pas.
- Noms simples : `^[A-Za-z0-9][A-Za-z0-9._-]*$` — pas de `/` (un alias
  ne doit pas ressembler à un chemin), pas de `-` initial (une option).

### Résolution (`tools/instance/aliases.py:resolve_project`)

- **Un vrai répertoire gagne toujours sur un alias** : un chemin existant
  n'est jamais remplacé par une substitution surprise.
- La cible doit exister au moment de l'ajout (`alias add` refuse un
  chemin inexistant — une faute de frappe se verrait trop tard). Si la
  cible disparaît ensuite, la résolution le signale.
- Alias inconnu : l'erreur liste les alias enregistrés, jamais de
  devinette.

La résolution est branchée partout où un chemin est attendu :
`tools/cli/parser.py` (commandes à `<projet>` obligatoire),
`commands/assets.py`, `commands/profiles.py`, `commands/capability.py`,
`worktrees/gitops.py` (`_resolve_repo` et la délégation aux actions
`webtest`, qui reçoivent des chemins déjà résolus).

### Conception

- Les commandes **à arguments autonomes** (`alias`, `asset`, `profile`,
  `capability`, `worktree`, `outillage`, `runtime`, `open-url`) résolvent
  leurs propres arguments ; le parser ne résout que les commandes à
  `<projet>` obligatoire. Incident de développement (2026-11-25) :
  `alias add` a été lu « projet "add" » — garde de non-régression dans
  `tools/tests/test_aliases.py` (`ParserTest`), avec le reste du fichier
  (registre, résolution, commande).
- `webtest` appelé **directement** (hors `boilersuit worktree`) ne
  résout pas les alias : la résolution vit dans la CLI.
