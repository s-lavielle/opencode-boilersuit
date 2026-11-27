# Module `skill-distiller` — synthèse de skills auditable

Élément **optionnel** — activé/désactivé à la demande. MCP
[`skill-distiller`](https://github.com/s-lavielle/skill-distiller) :
création de skills **maîtrisés** par distillation de sources (skills
existants, documentations, articles) — jamais de copie — et évolution du
skill produit quand ses sources bougent. Chaque règle du skill produit
est tracée à une source ou à un choix explicite de l'utilisateur
(*auditable skill synthesis*).

```text
OpenCode ──stdio──▶ skill-distiller (MCP) ──▶ lots threads/<sujet>/
```

Sept outils : `skill_distiller_init` / `_check` / `_diff` / `_new`
(commandes de workflow, mêmes sémantiques que la CLI) et
`skill_distiller_state` / `_read` / `_write` (contenu du lot, rendu des
résultats par étiquette). Le workflow (SKILL.md + templates/) est servi
par le serveur lui-même au format Agent Skills
(`skill://skill-distiller/…`) : il est versionné avec l'outil.

## Prérequis

Aucun secret, aucun montage Compose : le projet cible est le workspace
courant. `python3` est installé dans l'image par le module.

## Activation

```bash
./boilersuit asset enable <projet> skill-distiller --type module
./boilersuit build <projet> && ./boilersuit restart <projet>
```

## Vérification

`check.sh` (diagnostic `./boilersuit diagnose <projet>`) : CLI
opérationnelle et façade MCP importable. La liste des outils doit
apparaître avec `./boilersuit status <projet>`.

## Désactivation

```bash
./boilersuit asset disable <projet> skill-distiller --type module
./boilersuit restart <projet>
```

## Version épinglée

Installé **automatiquement** dans l'image au build
(`image/install.sh`, `COMMIT` épinglé — le dépôt n'a pas de release, git
vérifie l'intégrité de l'objet). Toute mise à jour change `COMMIT` et
passe par un commit. Mise à jour de la version épinglée :
[INSTALL-dev.md](../../INSTALL-dev.md).

## Règles de session

- `rules/usage.md` : choix de l'outil, mode nominal « pur MCP » (le lot
  est la mémoire de l'outil, rien n'est stocké côté agent), repli CLI.
- `rules/session-distillation.md` : jamais de copie, humain à chaque
  étape, traçabilité obligatoire, rendu par étiquette.
