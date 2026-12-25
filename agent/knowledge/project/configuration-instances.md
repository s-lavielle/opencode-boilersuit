# Configuration des instances : résolution et surcharge

> Première rédaction : 2026-12-25, lors du lot
> `feature/surcharge-opencode-jsonc` (merge `29dfa50` sur `main`).
> Usage courant : [docs/utilisateur/surcharges.md](../../../docs/utilisateur/surcharges.md)
> et README « La configuration des instances ». Ce fichier porte le
> **comment technique** et les points de vigilance de développement.

## Architecture : trois couches, un artefact

L'`opencode.jsonc` d'une instance est un **artefact dérivé**, réécrit en
entier à chaque résolution — ni copie du gabarit, ni fichier à régions :

1. **base** — `config/opencode.jsonc` du dépôt : **lu** à chaque
   résolution, jamais copié dans l'instance (fin de la dérive
   gabarit/instances) ;
2. **modules actifs** — calculés en mémoire (`model.generated_config`)
   depuis le manifeste `modules.yaml` et le catalogue `modules/` ;
3. **surcharge** — `opencode.surcharge.jsonc` du config-dir de
   l'instance : écrit à la main, **jamais touché par l'outil**.

Résolution : à chaque amorçage (`start`/`restart`, via
`sync_common_config`) et à chaque changement d'état — `module
enable|disable|generate` passe par `model.generate`, `provider
add|remove` résout toutes les instances enregistrées
(`cli/commands/provider._resolve_instances`). Diagnostic :
`boilersuit config resolve|explain` (provenance de chaque clé).

## Où vit le code

- `tools/config_resolve/merge.py` — sémantique de fusion (objets en
  profondeur, scalaires/tableaux remplacés, `$append` avec
  dédoublonnage) + traçage de la provenance par feuille (`trace`) ;
- `tools/config_resolve/resolve.py` — chargement des couches, résolution,
  rendu de l'artefact (en-tête « ne pas éditer »), `explain_lines` ;
- `tools/module_config/model.py` — `generated_config` (couche modules) ;
  `generate` appelle la résolution puis les copies (sync_rules,
  plugin_config) ;
- `tools/module_config/regions.py` — réduit à l'édition ciblée de la
  base pour `provider` (`ensure_providers_region`) ;
- `tools/instance/home.py` — `init_project_home` ne copie plus
  `opencode.jsonc` (ignore du copytree) ; le témoin d'initialisation est
  le `AGENTS.md`.

## Sémantique de fusion (règles stables)

- objet + objet → fusion profonde, la couche haute gagne clé par clé ;
- scalaire ou tableau → remplacé ; `{"$append": [...]}` complète une
  liste (déjà présent = non repris) ;
- grammaire `$…` **réservée** : `$remove` (suppression) est annoncé mais
  non implémenté — son usage lève une erreur explicite (jamais de `$…`
  résiduel dans l'artefact) ; exception : `$schema` est une clé normale ;
- un objet opérateur porte **un seul** opérateur et rien d'autre.

## Points de vigilance

- **Anciennes instances** : les réglages posés à la main dans un
  `opencode.jsonc` existant sont **remplacés** par la résolution — à
  reporter dans la surcharge (aucune migration automatique, choix
  assumé).
- **`boilersuit sync` n'existe plus** : la propagation d'un lot vers les
  instances = `restart`. L'outillage complémentaire qui l'appelait doit
  s'ajouter (signalé à l'utilisateur, non vérifié ici).
- **Les commentaires de la base** ne sont pas repris dans l'artefact
  (rendu JSON depuis les objets fusionnés) : documenter dans la base ou
  dans la surcharge, pas attendre de les retrouver dans l'artefact.
- **`$schema`** : seule clé `$…` légitime — ne pas la traiter comme un
  opérateur dans les évolutions de `merge.py` (cas testé).
