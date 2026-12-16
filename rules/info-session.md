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

## Deux niveaux : prioritaire et secondaire

Le premier niveau du volet reste lisible : il n'accueille que l'**état
structuré** de la session, piloté par les skills et les règles. Tout le
reste — événements, notes, informations secondaires — va dans la
section **`autres`** (libellé « Autres »), en bout de volet.

**Sections prioritaires** — valeurs suivies uniquement (`panel_set`),
toujours à jour, remplacées à l'identique :

- `session` — métainformation de la session : le **profil actif y est
  publié automatiquement** par le plugin `profiles` (pas à faire) ;
- `git` — repères et état du lot : `branche-depart`, `branche-cible`,
  `worktree`, `etat`, `mr`/`pr` — publiés à la déclaration de la
  branche de travail et suivis à chaque étape du lot (voir « Repères
  git ») ;
- `ticket` — `courant` (iid et titre du ticket lié), `etat` (tag
  courant du board, quand le vocabulaire est déclaré) ;
- `blocage` — `blocage.<sujet>` : le point bloquant actuel, retiré
  (`panel_unset`) quand il est levé.

**Section secondaire** — `autres`, tout ce qui n'est pas l'état
structuré :

- le **journal** (`panel_publish`) en entier : jalons, décisions,
  frictions (règle `frictions`), liens, mouvements de ticket, notes que
  l'agent juge dignes d'être consignées ;
- les **valeurs secondaires** (un lien qui change, un repère ponctuel)
  s'y posent aussi (`panel_set`).

**Anti-doublon** : une information vit dans une seule section. Ce que
`worktrees-modele` pilote (lieu du travail, état du lot, revue) ne sort
jamais de `git` ; le journal ne rejoue jamais l'état courant (la valeur
suivie suffit), et l'état courant ne rejoue pas l'histoire du journal.

## Journal — `panel_publish(section="autres", content)`

Pour les **événements** datés : décision prise, blocage survenu, jalon
franchi. Une invocation par information, toujours dans `autres` — le
journal n'entre pas dans les sections prioritaires :

    panel_publish(section="autres", content="Lot 1 livré : modèle serveur du volet")

Le journal n'est pas modifié ensuite — sauf correction : retirer une
entrée fausse ou en doublon avec `panel_unpublish(id)` (l'identifiant
vient de `panel_info`).

## Valeurs suivies — `panel_set(section, key, value)`

Pour les **informations qui changent** : statut d'un lot, branche,
étape courante. Même clé = même emplacement : la valeur **remplace** la
précédente (l'horodatage affiche la dernière mise à jour).

    panel_set(section="git", key="etat", value="local")

Clés à points pour les **sous-niveaux** : `blocage.suivi-client`,
`blocage.attente-marie` groupent sous « blocage » dans le volet.
Conventions de clés :

- `git.*` — les repères git de la session (voir « Repères git ») ;
- `ticket.courant`, `ticket.etat` — le ticket lié et son tag ;
- `blocage.<sujet>` — le point bloquant actuel ;
- toute autre clé est possible (`segment.segment`), mais stable : c'est
  elle qui fait que la mise à jour remplace au lieu d'empiler.

Quand l'information n'a plus lieu d'être (blocage levé, suivi clos) :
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
