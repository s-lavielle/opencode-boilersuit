# Activation et filtrage des assets

> Public : **contributeurs** — développeurs du code d'opencode-boilersuit
> ou auteurs d'éléments ajoutés à l'outil (règles, skills, modules,
> fragments de settings). Première rédaction : 2026-12-02.

## Rôle

Un asset du catalogue n'est pas actif partout : chaque **instance**
choisit les siens. Ce document décrit le mécanisme qui filtre, pour une
instance donnée, quels assets sont **actifs** (et installés) parmi ceux
des catalogues — celui que pilotent `boilersuit asset enable|disable`
et que reflète `asset list`. Le détail des commandes reste dans la
[référence technique](../../README.md) ; ici : le mécanisme.

Le filtre se lit en quatre temps, puis un cinquième en session :

1. le **catalogue** — ce qui existe ;
2. l'**état voulu** — le manifeste de l'instance ;
3. l'**état effectif** — la formule `(socle ∪ enabled) − disabled` ;
4. la **matérialisation** — ce que l'installation copie ou génère ;
5. en session, le **profil** — ce qui est chargé dans le contexte.

## Le catalogue : ce qui existe

Une famille d'assets (règle, skill, module, fragment de schéma, profil)
est chargée depuis une ou plusieurs **sources** : la racine du dépôt
(`rules/`, `skills/`, `modules/`, `settings/`, `profiles.yaml`) et
`entreprise/`. Chaque asset porte ses métadonnées — description,
`default` (socle ou non), `depends` — dans son frontmatter ou son
fichier `*.yaml` (voir [« Sources de contenu »](../../README.md)).

Deux règles de catalogue intéressent le filtrage :

- **noms uniques entre les sources** — un même nom dans deux sources est
  refusé au chargement ;
- un fichier présent dans l'instance mais **absent du catalogue**
  (assets personnels copiés à la main) reste **hors filtrage** : jamais
  modifié, jamais supprimé, et compté actif.

## L'état voulu : les manifestes

Chaque famille a son **manifeste** dans le répertoire de configuration
de l'instance (`<config-dir>`). Il est écrit au premier
`asset enable|disable`, géré par la CLI (« ne pas éditer à la main »),
et porte deux listes : `enabled` (optionnels explicitement activés) et
`disabled` (explicitement retirés, socle compris).

| Famille | Manifeste |
|---|---|
| règles | `rules.yaml` |
| skills | `skills.yaml` |
| modules | `modules.yaml` (le format historique `active:` est lu comme `enabled`) |
| fragments de schéma | `settings.yaml` |
| profils | `profiles.yaml` (fichier de l'instance, à ne pas confondre avec les catalogues `profiles.yaml` des sources) |

Le manifeste est la **source de vérité de l'état voulu**. **Sans
manifeste** (instance neuve ou migration d'une instance existante), une
politique propre à chaque famille fournit l'état — rien n'est perdu, et
le premier `enable|disable` fige l'état inféré dans le manifeste :

| Famille | Sans manifeste |
|---|---|
| règles, skills | ce qui est déjà installé, **plus le socle** |
| modules | ce que le `opencode.jsonc` trahit (bloc `mcp`), plus le socle |
| fragments de schéma | **tous actifs** |
| profils | **tous disponibles** |

Le `plus le socle` de l'inférence est un choix, pas un détail : un
socle ajouté au catalogue après la première synchro doit atterrir sans
intervention (piège constaté deux fois ; l'explication est dans
`tools/assets/state.py`).

## L'état effectif : la formule de filtrage

```text
état effectif = (socle ∪ enabled) − disabled
```

- **socle** — les assets marqués `default: true` : installés d'office
  sur toute instance ;
- **enabled** — les optionnels explicitement activés ;
- **disabled** — prime sur les deux autres : une désactivation
  explicite est **stable**, l'asset ne revient pas à la synchro
  suivante.

C'est une formule unique pour les cinq familles
(`tools/assets/state.py`), à une garde près : un **module de socle**
(ceux indispensables à l'outillage : `boilersuit/project-runner`,
`boilersuit/host-runner`)
ne se désactive pas — `asset disable` le refuse, y compris « par
ricochet » via `--cascade`, sauf `--force` explicite (la trace reste
dans `disabled`, donc stable). Les autres familles se désactivent
normalement, socle compris.

## Le filtre des dépendances

Les `depends` des métadonnées forment un graphe (`tools/deps/`) en
couches — **jamais vers le haut** :

```text
fragment de schéma ← module ← skill ← règle
```

Un cycle à l'intérieur d'une couche (skill → skill, règle → règle,
fragment → fragment) est une erreur de catalogue. Les **compétences**
(`depends.capabilities`) ne sont pas des arêtes : leur satisfaction est
un « OU » (un fournisseur actif suffit), contre « ET » pour les
dépendances.

Ce graphe est le second filtre : un asset voulu dont une dépendance
manque n'est pas installé. La sémantique de `enable` / `disable` est la
même pour toutes les familles :

| Commande | Sans `--cascade` | Avec `--cascade` |
|---|---|---|
| `enable X` | X seul ; erreur actionnable si une dépendance manque | X + sa fermeture de dépendances |
| `disable X` | X seul ; erreur si un actif dépend encore de lui | X + ses dépendants voulus |

- les éléments voulus mais bloqués sont **« en attente »** : ils
  s'installent dès que la dépendance est satisfaite, réévalués à chaque
  synchro ;
- une dépendance hors catalogue est satisfaite si elle est active
  (asset personnel) ;
- `disable --cascade` peut réactiver une dépendance explicitement
  désactivée (retirée de `disabled`), signalée dans le rapport.

## La matérialisation : ce que l'installation copie

L'état effectif devient des fichiers ou de la configuration, selon la
famille — et rien d'autre ne bouge :

| Famille | Matérialisation |
|---|---|
| règles | copie du texte **sans frontmatter** dans `<config-dir>/rules/`, plus les entrées `instructions` (régions générées) |
| skills | copie du répertoire dans `<config-dir>/skills/` |
| modules | pas de copie : configuration (`opencode.jsonc`, règles du module, plugins), fragments Compose, image |
| fragments de schéma | pas de copie : **schéma assemblé** (`asset generate`) |
| profils | pas de copie : plugin `profiles` et son `data.json` précalculé |

Les régions générées sont les seules zones touchées dans
`opencode.jsonc` ; les entrées qui en sortent sont nettoyées à la
génération. La resynchronisation (`boilersuit asset generate`, ou
`sync` / `start` / `restart`) **réapplique** l'état effectif : c'est
elle qui répare un décalage entre manifeste et fichiers présents.

## Filtrage en session : les profils

Le filtrage ci-dessus décide ce qui est **disponible** dans l'instance ;
le profil de travail choisi en début de session décide ce qui est
**chargé** dans son contexte.

- un profil est un ensemble nommé de **graines** (assets) dont la
  **fermeture de dépendances** est tirée automatiquement (`tools/deps/`) ;
- la disponibilité des profils suit la même formule
  (`(socle ∪ enabled) − disabled`, sans manifeste = tous disponibles) ;
- la session ne porte que la fermeture du profil : les règles deviennent
  des entrées d'instructions, les skills restent installés mais sont
  chargés **paresseux** (description au catalogue, corps à l'invocation),
  les modules absents du profil sont **masqués** ;
- les règles `bundle: true` sont toujours chargées (canal `instructions`) ;
- une règle qui n'est ni `bundle: true` ni portée par un profil n'est
  chargée nulle part — `profile generate` le signale.

Ainsi une même instance donne des sessions très différentes selon le
profil : l'activation filtre l'instance, le profil filtre la session.

## Ce qui passe par OpenCode

Le filtrage est du code de `boilersuit` ; il ne devient effectif qu'en
se matérialisant dans les **mécanismes natifs d'OpenCode**, qui n'ont
eux aucune connaissance du catalogue ni des manifestes :

| Filtre | Mécanisme OpenCode |
|---|---|
| règles actives | champ `instructions` du `opencode.jsonc` : fichiers de contexte chargés par OpenCode (rechargés à la modification, donc applicables aux sessions en cours) |
| skills installés | répertoire `skills/` du répertoire de configuration : découverte des skills par OpenCode (catalogue `available_skills`), corps chargé à l'invocation par l'outil `skill` |
| modules actifs | bloc `mcp.servers` du `opencode.jsonc` : serveurs MCP ; tableau `plugins` : plugins chargés au démarrage |
| profil de session | plugin `profiles` (tableau `plugins`) : entrées d'instructions injectées à l'activation du profil, **règles de permissions par session** pour masquer les serveurs MCP des modules absents, plus un masquage par requête en garde-fou |

Deux limites connues de ce mapping (détail dans « Profils de session »
de la référence) : un serveur MCP reste connecté au niveau instance (la
vue `/mcps` le montre), et les outils apportés par les plugins ne sont
rattachés à aucun module — donc jamais masqués.

## Où ça vit dans le code

| Chemin | Rôle |
|---|---|
| `tools/assets/` | protocole des familles (`kind.py`), formule d'état (`state.py`), installation (`sync.py`), commande unique (`cli.py`) |
| `tools/deps/` | graphe de dépendances, sémantique `--cascade`, compétences |
| `tools/rule_config/`, `tools/skill_config/`, `tools/module_config/`, `tools/settings_config/`, `tools/profile_config/` | une famille = une implémentation du protocole |
| `tools/project_settings/` | fragments de schéma, assistant de saisie à l'activation |

## Renvois

- [référence technique](../../README.md) — sections « Sources de
  contenu », « Règles », « Modules », « Skills », « Dépendances »,
  « Profils de session », « Fragments de schéma » : commandes et détail
  par famille ;
- [concepts.md](../concepts.md) — vocabulaire (état voulu / actif /
  installé, activation) ;
- `agent/knowledge/project/systeme-dependances.md` — décisions et pièges
  du graphe de dépendances.
