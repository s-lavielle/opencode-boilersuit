---
description: "Informations de session : publier au fil de l'eau dans le volet « Informations »"
default: true
bundle: true
---

# Informations de session : alimenter le volet

Le volet latéral « Informations de session » affiche ce que la session y
publie, selon deux mécanismes :

- **le journal** (`panel_publish`) : ce qui *s'est passé* — append-only,
  horodaté ;
- **les valeurs suivies** (`panel_set`) : ce qui *est vrai maintenant* —
  remplacées à l'identique quand la valeur change.

Le principe : **quand une information de ce type est capturée, la
publier aussitôt** — le volet est un tableau de bord, pas une mémoire.
Mieux vaut une entrée de plus, courte, qu'une information perdue.

## Quoi, quand — le vocabulaire

Le vocabulaire de sections est celui de la **config d'instance** (options
du plugin `session-info`, voir `plugin_config` — fermé : une section
inconnue est refusée) :

- `session` — métainformation de la session : le **profil actif y est
  publié automatiquement** par le plugin `profiles` (pas à faire) ;
- `git` — repères git de la session : branche de départ, branche cible
  du lot, worktree, état du lot, MR/PR — publiés à la déclaration de la
  branche de travail et suivis à chaque étape du lot (voir « Repères
  git ») ;
- `avancement` — jalon franchi, étape d'un plan achevée, point d'étape ;
- `decision` — choix validé avec l'utilisateur, qui s'applique ensuite ;
- `blocage` — attente, dépendance, problème qui retient le travail ;
- `worktree` — vie des worktrees : lot ouvert, livré, fenêtre ouverte ;
- `ticket` — ticket lié, ouvert, déplacé ;
- `friction` — ce qui a gêné le travail : publier en même temps qu'on le
  consigne (règle `frictions`) ;
- `lien` — URL ou référence utile pour suivre le travail.

## Journal — `panel_publish(section, content)`

Pour les **événements** datés : décision prise, blocage survenu, jalon
franchi. Une invocation par information :

    panel_publish(section="avancement", content="Lot 1 livré : modèle serveur du volet")

Le journal n'est pas modifié ensuite — sauf correction : retirer une
entrée fausse ou en doublon avec `panel_unpublish(id)` (l'identifiant
vient de `panel_info`).

## Valeurs suivies — `panel_set(section, key, value)`

Pour les **informations qui changent** : statut d'un lot, branche,
étape courante. Même clé = même emplacement : la valeur **remplace** la
précédente (l'horodatage affiche la dernière mise à jour).

    panel_set(section="avancement", key="lot2.statut", value="en cours")

Clés à points pour les **sous-niveaux** : `lot2.statut`, `lot2.branche`
groupent sous « lot2 » dans le volet. Conventions de clés :

- `lot<N>.statut`, `lot<N>.branche`, `lot<N>.worktree` — l'avancement
  des lots ;
- `git.branche-depart`, `git.branche-cible`, `git.worktree`, `git.etat`,
  `git.mr` / `git.pr` — les repères git de la session (voir « Repères
  git ») ;
- `blocage.<sujet>` — le point bloquant actuel ;
- toute autre clé est possible (`segment.segment`), mais stable : c'est
  elle qui fait que la mise à jour remplace au lieu d'empiler.

Quand l'information n'a plus lieu d'être (lot supprimé, suivi clos) :
`panel_unset(section, key)` la retire.

## Repères git — section `git`

Les repères disent où le travail se situe et où en est le lot, sans
ouvrir un terminal.

**Lieu de travail** — trois valeurs, publiées quand il se déclare ou
change (déclaration de la branche de travail et création du worktree,
skill `demarrer-session-developpement` ; nouveau lot ; changement de
branche de travail) :

- `git.branche-depart` — la base des worktrees, la branche de travail
  déclarée, **avec sa provenance** (ex. `main(local)`, règle
  `provenance-branches`) ;
- `git.branche-cible` — la branche du lot, celle où ses commits
  atterrissent (ex. `feature/volet-section-git`) ;
- `git.worktree` — le répertoire du worktree du lot
  (ex. `<projet>/.worktrees/feature-volet-section-git`).

**État du lot** — `git.etat`, une valeur de la progression suivante, mise
à jour à chaque étape du cycle (skill `worktrees-modele`) :

| valeur | quand |
|---|---|
| `En cours` | du travail non commité dans le worktree |
| `local` | commits dans la branche du lot, rien poussé |
| `distant` | branche du lot poussée sur le dépôt distant |
| `MR créée` | une revue ouverte vers la branche d'intégration |
| `mergé` | la revue (ou le lot) fusionné |

**Revue de code** — publiée seulement quand elle existe, retirée avec
`panel_unset` sinon :

- `git.mr` — l'URL (ou la référence) de la merge request (GitLab) ;
- `git.pr` — l'URL (ou la référence) de la pull request (GitHub).

Les valeurs se remplacent par la même clé : elles restent vraies pour le
lot en cours.

## Lire avant d'écrire

`panel_info` renvoie le modèle complet (valeurs suivies, journal avec
identifiants, profil) : l'utiliser quand l'état du volet importe —
répondre à « où on en est ? », éviter un doublon, trouver l'identifiant
d'une entrée à corriger.

## Contenu

- **Court** : une phrase, ce qui est vrai maintenant — le volet horodate
  déjà chaque entrée.
- **Fidèle** : ce qui est fait, pas ce qui est prévu ; ne jamais publier
  pour remplir (une section vide vaut mieux qu'un remplissage).
- **Aucun secret** : ni token, ni mot de passe, ni contenu client
  sensible — le volet est lu tel quel.

## Ce qu'on ne publie pas

Ni le déroulé technique de la session, ni les allers-retours d'outils, ni
ce que la conversation porte déjà : le volet résume l'état du travail, il
ne duplique pas le fil.
