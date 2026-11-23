# Système de dépendances (`tools/deps/`)

> Première rédaction : 2026-11-12. Concerne les assets enfichables
> (modules, skills, règles, fragments de contexte) — voir le modèle
> conceptuel dans `business/assets-enfichables.md`.
> Mise à jour : 2026-11-17 — type « context » (fragments de schéma du
> contexte projet), vocabulaire « asset ». Mise à jour : 2026-11-19 —
> conception « dépendances par capacité » (non implémentée).
> Mise à jour : 2026-11-20 — diagnostic des « en attente » et pré-check
> de démarrage. Mise à jour : 2026-11-21 — prompt interactif partagé
> (`common/prompt.py`), migration du pré-check prévue.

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

État effectif (toutes familles) : `(socle ∪ enabled) − disabled`.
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
  conduite de session attendant `module project-runner`) — et non un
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
  `contexte-projet.md`) : le `_ask` de `precheck.py` y migrera à
  l'atterrissage de la branche, pour un seul patron de saisie.

## Évolution conçue : dépendances par capacité (2026-11-19, non implémentée)

> Conception validée en discussion le 2026-11-19. **Non implémentée** :
> aucun code ne la couvre encore. Documentée pour être retrouvée à
> l'implémentation.

### Pourquoi

`depends.modules` nomme une **implémentation** (un module = un MCP) :
remplacer le MCP par un équivalent casse les consommateurs, alors que
leur besoin est « lire du mail », pas « utiliser thunderbird ». Trois
altitudes de dépendance — prendre la plus basse qui reste honnête :

| Tier | Vocabulaire | Exemple | Sens |
|---|---|---|---|
| Implémentation | `depends.modules` (inchangé) | `[mail-imap]` | ce module précis (quirks, plugin attaché) |
| Produit | `produit.famille.verbe` | `gitlab.mr.get` | ce produit, n'importe quelle implémentation |
| Transverse | `std.famille.verbe` | `std.mail.get` | ce besoin, n'importe quel produit |

### Grammaire des clés (figée)

Toute clé a **exactement 3 segments** : `portée.famille.verbe`. Portée :
`std` (réservé, contrat transverse) ou un produit déclaré ; famille :
domaine ouvert (`mail`, `issue`, `mr`) ; verbe : `get`, `send`,
`comment`… Joker `préfixe.*` (1 ou 2 segments), interdit en milieu.
Alternance `|` côté consommateur seulement (`gitlab.* | github.*`).

### Dictionnaire (`capabilities.yaml`, un par source)

- `scopes` : portées connues (`std` réservé + produits) — détection des
  fautes de frappe dans les jokers. Les **familles restent ouvertes** :
  pas d'énumération obligatoire d'une surface.
- `capabilities` : une entrée par clé, **définie quand un consommateur
  en a besoin** — elle porte le contrat (sémantique normalisée) que
  tout raffinement engage à honorer.
- `refines:` déclare les exceptions de raffinement.

### Exigence et signature

- consommateur : `depends.capabilities` (clés précises, jokers,
  alternance) — jamais de nom d'outil ni de MCP dans la procédure, le
  mapping outils reste dans le `rules/usage.md` du fournisseur ;
- fournisseur : `provides` (clés précises et jokers — le joker est une
  **promesse ouverte**, « je couvre toute la surface »), à signer **à la
  plus basse portée honnête**. Exemple réel : `mail-imap` signe
  `std.mail.get` (et les brouillons) mais **pas** `std.mail.send` (« jamais
  d'envoi ») ; `thunderbird` signe `std.mail.*` ; `gitlab` signe
  `gitlab.*` (MR, pipelines = concepts produits).

### Satisfaction et raffinement

- exigence de famille `f.*` = « le type présent » : satisfaite par un
  fournisseur qui réclame `f.*` ou signe au moins une clé de `f` ;
- exigence de clé précise `k` : satisfaite par une signature de `k`, ou
  d'un **raffinement** de `k`, ou d'une famille qui **couvre** `k` ;
- alternance : satisfaite si au moins une branche l'est intégralement ;
- raffinement **mécanique** par retrait de portée (`gitlab.issue.get`
  raffine `std.issue.get`) ; `refines:` pour les exceptions
  (`github.pr.get` → `std.change.get`) ; les familles produit-seulement
  (`mr`) n'ont pas de contrepartie `std`. Un raffinement est une
  **obligation de contrat**.

### Résolution

Le swap de fournisseur ne casse aucun consommateur : `enable <nouveau>`
puis `disable <l'ancien>`, sans `--cascade`, dès lors que les clés
restent couvertes. « en attente » inchangé. Points de choix **posés à
l'utilisateur** (jamais devinés) : fournisseur quand plusieurs couvrent
une clé, branche d'alternance à provisionner ; message d'erreur par
branche. Fournisseurs multiples pour une même clé : autorisés, avec
avertissement (le routage se fait par le contexte projet et les règles
des fournisseurs).

### Migration

Non cassante : `depends.modules` reste lu tel quel ; les modules
remplissent `provides:` progressivement ; les consommateurs migrent
vers `depends.capabilities` quand on y touche.
