# Système de dépendances (`tools/deps/`)

> Première rédaction : 2026-11-12. Concerne les assets enfichables
> (modules, skills, règles, fragments de settings) — voir le modèle
> conceptuel dans `business/assets-enfichables.md`.
> Mise à jour : 2026-11-17 — type « context » (fragments de schéma du
> settings du projet), vocabulaire « asset ». Mise à jour : 2026-11-19 —
> conception « dépendances par capacité » (non implémentée).
> Mise à jour : 2026-11-20 — diagnostic des « en attente » et pré-check
> de démarrage. Mise à jour : 2026-11-21 — prompt interactif partagé
> (`common/prompt.py`), migration du pré-check prévue. Mise à jour :
> 2026-11-24 — la conception « dépendances par capacité » est remplacée
> par le modèle « compétences ». Mise à jour : 2026-11-25 — modèle
> « compétences » implémenté. Mise à jour : 2026-11-27 — clé
> `depends.settings` (ex-`contexts`, suivi du renommage).

## En bref

Un seul moteur de dépendances sert aux quatre catalogues. Vocabulaire
unifié `depends` (modules, skills, rules, settings), couches
`contexte <- module <- skill <- règle`, sémantique `--cascade`
symétrique pour `enable`/`disable`, états voulu/actif/installé, file
d'attente « en attente » réévaluée à chaque synchro. Les **compétences**
(`capabilities` / `depends.capabilities`) ajoutent la sélection par
catégorie fonctionnelle : voir « Modèle des compétences ».

## En détail

### Vocabulaire des métadonnées

```yaml
capabilities:    # compétences fournies par un module (une ou plusieurs)
  - forge        #   — dictionnaire `capabilities.yaml`, un par source
depends:         # dépendances entre assets
  modules:       #   (forme bloc OBLIGATOIRE, voir « Contraintes »)
    - gitlab
  skills:        #   vide plutôt que []
  capabilities:  # compétences demandées (un fournisseur actif suffit)
    - mailer
  settings:      # fragments de schéma exploités (tous types)
    - git-base
requires:        # prérequis environnement (modules) : env,
  env:           #   host_files, binaries — jamais des dépendances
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
  `settings.yaml`) ;
- **actif / installé** — pour les skills et règles, le fichier présent
  dans l'instance fait foi, **y compris hors catalogue** (assets
  personnels) : « installé = actif » ; pour les fragments de settings,
  pas de copie installée : actif = voulu ;
- **« en attente »** : voulu mais dépendance non satisfaite → pas
  installé, signalé, installé automatiquement une fois satisfait
  (réévalué à chaque synchro et à chaque activation).

État effectif : `(socle ∪ enabled) − disabled` pour les règles, skills et
modules ; les **fragments de settings** sont **dérivés**
(`(socle ∪ fermeture(assets actifs) ∪ enabled) − disabled`, manifeste en
écarts — voir `project/settings-projet.md`).
Les manifestes sont écrits au premier `enable`/`disable` ; avant,
l'état est **inféré** (fichiers présents dans l'instance, **plus le
socle**) : un socle ajouté au catalogue atterrit à la prochaine synchro,
sans intervention. (Correctif 2026-11-17 : l'inférence ne prenait que
les fichiers installés — un socle nouveau restait jamais installé ;
piège constaté deux fois sur refonte-stgs, non-régression dans
`tools/tests/test_rule_config.py`.) Une désactivation explicite reste
stable : elle ne revient qu'à un `enable`. Migration : l'ancien
manifeste modules au format plat `active:` est lu comme `enabled`,
converti à la première écriture (2026-11-23).
**Modules de socle** (2026-11-23) : un module marqué `default: true`
(actuellement `project-runner` et `host-runner`, indispensables au
fonctionnement de boilersuit) ne se désactive pas normalement :
`asset disable` le refuse, y compris « par ricochet » via `--cascade`,
sauf `--force` explicite (garde-fous `_guard_socle_modules`,
`tools/assets/cli.py`) — la trace va dans `disabled`, stable. Les
autres familles se désactivent normalement, socle compris.
Spécificité des **fragments de settings** : sans manifeste, **tous sont
actifs** (équivalent du schéma monolithique historique — voir
`settings-projet.md`) et non inférés depuis des fichiers installés.

### Contraintes techniques à connaître

- **Listes YAML toujours en forme bloc.** Le parseur YAML minimal
  (`project_settings/yaml.py`) refuse les listes en ligne : `modules: []`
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

### Diagnostiquer les « en attente » (2026-11-20)

- `boilersuit asset check <projet>` : une ligne par asset actif —
  `EN ATTENTE <asset> : nécessite : <dépendance>` pour les non
  satisfaits, `OK` sinon ; les `PROBLEME` signalent les prérequis hôtes
  manquants (fichiers `~/.config/opencode/*.env`…).
- **Piège** : `asset check` **sans projet** ne passe en revue que le
  catalogue (prérequis, cohérence) et répond `OK` même pour un asset en
  attente — trompeur (constaté deux fois le 2026-11-20). L'état
  voulu/installable de l'instance n'est calculé qu'avec le projet.
- Autres lectures : `asset info <nom>` (ligne `nécessite :`),
  `profile info <nom>` (charge du profil + dépendances tirées),
  `boilersuit sync` (signale les en attente à chaque synchro).
- **Un skill non invocable en session** est souvent un skill non
  installé pour cause de dépendance non satisfaite (ex. les skills de
  conduite de session attendant `module boilersuit/project-runner`) — et non un
  problème de profil : voir `profils-session.md`, « Contexte chargé vs
  skills disponibles ».
- **Pré-check de démarrage** : `start` et `restart` signalent les
  dépendances non satisfaites avant d'agir — `[c]ontinuer /
  [i]nterrompre / [d]étails` ; sans TTY, avertissement puis
  continuation. Pourquoi : l'absence ne se lisait qu'au `asset check`,
  souvent découvert trop tard. Implémenté le 2026-11-20 (branche
  `feature/precheck-dependances`, tests `tools/tests/test_precheck.py`) ;
  `build` volontairement exclu du périmètre. Le prompt interactif est
  désormais partagé dans `common/prompt.py` (2026-11-21, créé pour la
  saisie du contexte à l'activation d'un asset — voir
  `settings-projet.md`) : le `_ask` de `precheck.py` y migrera à
  l'atterrissage de la branche, pour un seul patron de saisie.

## Modèle des compétences (conçu le 2026-11-24, implémenté le 2026-11-25)

> Conception validée le 2026-11-24, **en remplacement** de l'ancienne
> « dépendances par capacité » (2026-11-19) : grammaire à trois segments,
> contrats et raffinement ont été écartés le 2026-11-24 — beaucoup pour
> le besoin réel. Implémentée le 2026-11-25.

### Pourquoi

Regrouper les modules par **catégorie fonctionnelle**. Deux modules qui
exposent le même type de service (deux `mailer`, deux `forge`) n'ont
aucun intérêt à être activés ensemble ; à l'inverse, un projet
n'utilise ni GitHub ni GitLab mais **une** forge. Le consommateur
(profil, règle, skill) a besoin de « une forge », pas de « module
gitlab ». Et un module peut couvrir **plusieurs** compétences
(`thunderbird` = `mailer` + `agenda`) : la relation est N-N.

### Modèle

- **Compétence** : catégorie fonctionnelle (`forge`, `mailer`,
  `agenda`…). Une étiquette, pas un contrat : pas de grammaire, pas de
  portée, pas de raffinement.
- **Dictionnaire** : `capabilities.yaml` (un par source), une entrée par
  compétence — nom + description. Il fait foi pour les noms ; une
  entrée se crée quand un consommateur ou un fournisseur en a besoin.
- **Fournisseur** : chaque module déclare les compétences qu'il couvre
  (une ou plusieurs).
- **Consommateur** : un profil (et, au besoin, une règle ou un skill)
  demande **des compétences** (« une forge, un mailer »), jamais un nom
  de module.

### Exclusivité et substitution (décision 2026-11-24)

Deux modules couvrant la même compétence sont des **alternatives**.
Activer un module dont une compétence est déjà couverte ne passe jamais
silencieusement : **pas de refus nu, une proposition de substitution
motivée** — expliquer le point de conflit (« `A` couvre déjà `mailer` »),
proposer de remplacer `A` par `B`, et dire ce que la substitution
implique. Cas du module multi-compétences : remplacer un `mailer` +
`agenda` par un simple `mailer` laisse `agenda` à couvrir — le dire. Le
refus reste possible (l'utilisateur garde la main), mais il est motivé,
jamais sec.

### Résolution (décision 2026-11-24)

Une compétence demandée est satisfaite par un module qui la couvre :

- **un seul candidat** : activation automatique ;
- **plusieurs candidats** : la question est posée à l'utilisateur
  (jamais de choix deviné silencieusement).

Le swap de fournisseur suit la règle de substitution ci-dessus : activer
le nouveau propose de désactiver l'ancien. Les consommateurs ne
cassent pas, puisqu'ils nomment des compétences, pas des modules.

### Ce qui disparaît de l'ancienne conception (« dépendances par capacité »)

- `depends.modules` (dépendance à une implémentation précise) est
  **supprimé** : tout passe par les compétences ; un besoin ciblé
  (« ce module précis et pas un autre ») se note dans la procédure de
  l'asset, pas dans le manifeste.
- La grammaire `portée.famille.verbe`, les jokers `préfixe.*`,
  l'alternance `|`, les contrats de `capabilities.yaml` et le
  raffinement (`refines:`) : la compétence est une étiquette, pas un
  contrat.

### Migration

Non cassante : `depends.modules` reste lu tant que des manifestes en
portent ; les modules déclarent leurs compétences progressivement ; les
profils migrent de la désignation par module vers la désignation par
compétence à mesure.

### Mise en œuvre (2026-11-25)

- **Code** : `tools/deps/capabilities.py` (dictionnaire, déclarations,
  fournisseurs, exclusivité, migration), branché sur `tools/deps/`
  (`depends.capabilities` hors arêtes de graphe ; `resolvable` : une
  compétence non couverte met l'asset « en attente » ; gate d'activation
  qui refuse une activation vaine), `tools/assets/` (CLI, `asset info`)
  et `tools/profile_config/` (`includes.capabilities`).
- **Dictionnaire** : `capabilities.yaml` à la racine des sources (comme
  `profiles.yaml`). Entrées créées : `forge`, `mailer`, `browser` —
  `gortex` et `penpot` restent à nommer (l'entrée naît quand un
  fournisseur ou un consommateur en a besoin).
- **Déclarations actuelles** : `forge` — gitlab, github ; `mailer` —
  mail-imap, mail-mini, thunderbird ; `browser` — playwright. Les
  modules de socle (project-runner, host-runner) n'en portent pas : ce
  sont des infrastructures, pas des catégories fonctionnelles.
- **Commandes** : `boilersuit capability list [<projet>]` (dictionnaire,
  fournisseurs, fournisseur actif) ; `asset enable <projet> <compétence>`
  se résout en son module (auto si candidat unique, question sinon) ;
  `asset info` montre « fournit » et « nécessite compétence ».
- **Substitution** : prompt `[r]emplacer/[a]nnuler/[d]étails` avec
  l'impact dit (compétences laissées sans fournisseur) ; la migration
  des consommateurs `depends.modules` est proposée et son édition est
  re-parsée avant écriture ; hors TTY, refus motivé (jamais de
  remplacement silencieux) ; un module de socle n'est jamais substituable
  (voie suggérée : `asset disable --force` explicite).
- **Profils** : `includes.capabilities` — le fournisseur actif porte la
  charge du profil ; sinon le candidat unique est retenu (affiché « non
  actif ») ; plusieurs candidats sans actif ne sont jamais devinés (le
  choix se fait par `asset enable`). Un module nommé directement dans
  `includes` reste lu, signalé « à migrer ».
- **Tests** : `tools/tests/test_capabilities.py` (dictionnaire,
  satisfaction), `test_capabilities_cli.py` (résolution, conflits,
  substitution, migration, en attente), `test_profile_config.py`
  (profils par compétence).
