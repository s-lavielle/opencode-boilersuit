# Système de dépendances (`tools/deps/`)

> Première rédaction : 2026-11-12. Concerne les assets enfichables
> (modules, skills, règles, fragments de contexte) — voir le modèle
> conceptuel dans `business/assets-enfichables.md`.
> Mise à jour : 2026-11-17 — type « context » (fragments de schéma du
> contexte projet), vocabulaire « asset ».

## En bref

Un seul moteur de dépendances sert aux quatre catalogues. Vocabulaire
unifié `depends` (modules, skills, rules, contexts), couches
`contexte <- module <- skill <- règle`, sémantique `--cascade`
symétrique pour `enable`/`disable`, états voulu/actif/installé, file
d'attente « en attente » réévaluée à chaque synchro.

## En détail

### Vocabulaire des métadonnées

```yaml
depends:          # dépendances entre assets
  modules:        #   (forme bloc OBLIGATOIRE, voir « Contraintes »)
    - gitlab
  skills:         #   vide plutôt que []
  contexts:       # fragments de schéma exploités (tous types)
    - git-base
requires:         # prérequis environnement (modules) : env,
  env:            #   host_files, binaries — jamais des dépendances
    - MCP_GITLAB_TOKEN
```

Formes historiques lues pendant la transition, à supprimer un jour :
`depends: [a, b]` en liste (module.yaml), `requires.modules`
(skill.yaml) qui désignait en fait des dépendances.

### Couches et validation

| Source | Cibles autorisées |
|---|---|
| fragment de contexte | fragment de contexte |
| module | module, fragment de contexte |
| skill | module, skill, fragment de contexte |
| règle | module, skill, règle, fragment de contexte |

Toute dépendance vers le haut lève `DepError` à la lecture du catalogue.
Les cycles ne sont possibles qu'à l'intérieur d'une couche (skill →
skill, règle → règle, fragment → fragment) : ils sont toujours en
erreur, `--cascade` ou pas.

### Sémantique `--cascade` (décision validée)

| Commande | Sans `--cascade` | Avec `--cascade` |
|---|---|---|
| `enable X` | erreur actionnable si une dépendance directe manque | tire la fermeture descendante |
| `disable X` | erreur si un actif dépend encore de X | retire la fermeture montante (voulue) |

Si rien ne bloque, la commande agit sur les seuls éléments nommés, flag
ou pas. Pourquoi ce choix (et non l'activation automatique) : tirer un
module a un coût infrastructure (rebuild, restart, prérequis) — l'erreur
actionnable garde la main, `--cascade` assume la propagation. Les
dépendances croisées sont propagées : `asset enable --cascade` peut
activer skills et modules ; `asset disable --cascade` désactive les
skills et règles qui en dépendent.

### États

- **voulu** (manifeste `modules.yaml` / `skills.yaml` / `rules.yaml` /
  `contexts.yaml`) ;
- **actif / installé** — pour les skills et règles, le fichier présent
  dans l'instance fait foi, **y compris hors catalogue** (assets
  personnels) : « installé = actif » ; pour les fragments de contexte,
  pas de copie installée : actif = voulu ;
- **« en attente »** : voulu mais dépendance non satisfaite → pas
  installé, signalé, installé automatiquement une fois satisfait
  (réévalué à chaque synchro et à chaque activation).

État effectif skills/règles/fragments : `(socle ∪ enabled) − disabled`.
Les manifestes sont écrits au premier `enable`/`disable` ; avant,
l'état est **inféré** (fichiers présents dans l'instance, **plus le
socle**) : un socle ajouté au catalogue atterrit à la prochaine synchro,
sans intervention. (Correctif 2026-11-17 : l'inférence ne prenait que
les fichiers installés — un socle nouveau restait jamais installé ;
piège constaté deux fois sur refonte-stgs, non-régression dans
`tools/tests/test_rule_config.py`.) Une désactivation explicite reste
stable : elle ne revient qu'à un `enable`.
Spécificité des **fragments de contexte** : sans manifeste, **tous sont
actifs** (équivalent du schéma monolithique historique — voir
`contexte-projet.md`) et non inférés depuis des fichiers installés.

### Contraintes techniques à connaître

- **Listes YAML toujours en forme bloc.** Le parseur YAML minimal
  (`project_context/yaml.py`) refuse les listes en ligne : `modules: []`
  lève `YamlError`. Écrire `modules:` (vide) ou `modules:\n  - x`.
- **Marqueurs de régions stables.** Les chaînes `// BEGIN rules …`,
  `// BEGIN module-rules …`, `// BEGIN modules …` et
  `<!-- BEGIN loaded-rules … -->` identifient les régions générées :
  les renommer casserait le `splice` sur les instances existantes.
- **Frontmatter retiré à la copie.** Les métadonnées d'une règle
  (frontmatter YAML) ne doivent jamais atteindre le texte chargé :
  `rule_config.sync` les retire, la copie dans l'instance reste pure.
- **Régions : deux écrivains, deux régions.** `asset generate --type
  rule` écrit la région `rules`, `--type module` la région
  `module-rules` : jamais
  deux écrivains sur une même région.

### Migration d'une instance historique

Les entrées manuscrites de `instructions` pointant vers
`~/.config/opencode/rules/<fichier>` sont retirées (hors régions) puis
réécrites par la région générée — un seul chargement. Les entrées dont
le nom est hors catalogue ne sont pas touchées. Validé sur une copie de
l'instance réelle de refonte-stgs (2026-11-11).
