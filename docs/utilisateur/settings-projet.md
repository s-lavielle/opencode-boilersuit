# Les settings du projet

> Public : **utilisateurs** d'opencode-boilersuit — ceux qui pilotent des
> projets et des sessions de travail. Vocabulaire détaillé :
> [../concepts.md](../concepts.md) § Les settings du projet. Première
> rédaction : 2026-12-03.

## En bref

Les **settings** sont les paramètres du projet : URLs des environnements,
dépôt de forge, intervenants, conventions (branche de travail, branches
principales). Ils sont saisis une fois, **jamais écrasés** par une
synchronisation, et validés par un schéma découpé en **fragments**
activables ([assets.md](assets.md)). Un fichier d'état publié dit ce qui
manque — l'agent le lit tel quel, sans jamais le juger lui-même. Règle
absolue : **aucun secret** dans les settings.

## En détail

### Ce qu'on y met

- **`project`** — nom et description du projet ;
- **`urls`** — `local`, `staging`, `production`, et tout autre
  environnement nommé en minuscules (`pre-production`, `preprod`…) ;
- **`repository`** — dépôt de forge (GitLab ou GitHub) et identifiants ;
- **`environments`** — description des environnements ;
- **`people`** — les intervenants (nom, rôle, email, identifiants de
  forge) ;
- **`conventions`** — `default_branch` (branche de travail usuelle),
  `main_branches` (branches principales **avec leur descriptif** : elles
  servent au choix de branche en début de session),
  `exchange_dir` (répertoire des fichiers d'échange) ;
- **`app_container`** — à déclarer seulement si la stack du projet nomme
  autrement son service applicatif ou son utilisateur d'exécution (défaut
  `app` / `app`) ;
- **`tickets`** — suivi des tickets par tags du board : strictement
  optionnel.

### Où ils vivent

- **Source de vérité** : `project-settings.yaml` dans l'instance
  (`opencode-home/<instance>/.config/opencode/`).
- **Miroir** : `agent/settings/` du projet géré, régénéré à la synchro —
  jamais édité à la main.
- Le squelette est créé automatiquement au premier `start`, `restart` ou
  `sync`, **uniquement s'il n'existe pas encore**.

### Saisir les valeurs

- **À l'activation d'un asset** — l'assistant demande ce qui manque ou
  ce qui mérite une décision : les valeurs **déjà renseignées** sont
  signalées avec leur valeur (jamais redemandées), les valeurs
  **désactivées** demandent un choix (`Entrée` = réactiver, `m` =
  modifier), les valeurs absentes se saisissent (`m`) ou se laissent
  vides. Les valeurs **requises** sont obligatoires ; `v` = mettre à
  vide ou laisser de côté (recommandées et optionnelles seulement) ;
  `a` = abandonner sans rien modifier. Les données complexes (listes,
  objets) sont signalées pour un remplissage manuel. `--review` repasse
  toutes les valeurs, y compris les renseignées.
- **À la main** — dans le YAML, avec autocomplétion et validation dans
  les IDE qui comprennent `yaml-language-server`.
- **Fragment désactivé** — ses valeurs orphelines sont **commentées en
  place** (marqueur daté, réversible au caractère près) ; à la
  réactivation, elles redeviennent les valeurs proposées.

### Valider

`boilersuit validate-settings <projet>` publie l'état dans
`project-settings.status` :

| État | Signification |
|---|---|
| `complete` | settings complets |
| `incomplete` | chemins obligatoires manquants (listés) |
| `absent` | fichier manquant |
| `invalid` | YAML illisible ou violation de schéma (listées) |

Le fichier d'état liste aussi les chemins recommandés manquants, les
violations (`errors=`) et les sections non validées (`warnings=`). Il est
régénéré à chaque `start`, `restart` et `sync`, et l'état est affiché
avant le démarrage — **jamais bloquant**. L'agent lit cet état tel quel :
il n'évalue jamais la complétude du YAML lui-même.

### Les fragments de schéma

Le schéma de validation n'est pas monolithique : il est **assemblé depuis
des fragments** activables, comme les autres assets
([assets.md](assets.md)). Deux conséquences pratiques :

- un chemin n'est **exigé que si son fragment est actif** (ex.
  `repository.gitlab.url` l'est seulement pour les projets qui ont
  activé le fragment `git-base`) ;
- une section remplie alors que son fragment est inactif est **tolérée,
  non validée** : signalée par un avertissement, jamais rejetée. Les
  données restent lisibles, mais ne sont pas garanties.

### Règles

- **Jamais** de token, mot de passe ou secret dans les settings : ils
  décrivent des faits publics sur le projet. Les jetons vivent ailleurs
  (voir [module-gitlab.md](module-gitlab.md)).
- Une valeur **vide est considérée comme absente**.
- Le vocabulaire est **« settings »** : dans les documents plus anciens,
  « contexte projet » désigne la même chose ; « contexte » seul désigne le
  contexte de session.

## Pour aller plus loin

- Équiper le projet (fragments activables) : [assets.md](assets.md).
- Le déroulé de session : [session-de-travail.md](session-de-travail.md).
- Limiter les modèles IA du projet : [projets.md](projets.md) § Limiter
  les modèles IA d'un projet.
- Schéma, fragments, codes de sortie : [README.md](../../README.md) §
  Contexte projet (« settings du projet »).
