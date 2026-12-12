---
description: "Informations de session : publier au fil de l'eau dans le volet « Informations »"
default: true
---

# Informations de session : alimenter le volet

Le volet latéral « Informations de session » affiche ce que la session y
publie. Le principe : **quand une information de ce type est capturée, la
publier aussitôt** — le volet est un tableau de bord, pas une mémoire.
Mieux vaut une entrée de plus, courte, qu'une information perdue.

## Quoi, quand — le vocabulaire

Le vocabulaire est fermé (une section inconnue est refusée) :

- `avancement` — jalon franchi, étape d'un plan achevée, point d'étape ;
- `decision` — choix validé avec l'utilisateur, qui s'applique ensuite ;
- `blocage` — attente, dépendance, problème qui retient le travail ;
- `worktree` — vie des worktrees : lot ouvert, livré, fenêtre ouverte ;
- `ticket` — ticket lié, ouvert, déplacé ;
- `friction` — ce qui a gêné le travail : publier en même temps qu'on le
  consigne (règle `frictions`) ;
- `lien` — URL ou référence utile pour suivre le travail.

## Comment publier

Outil `panel_publish(section, content)` — une invocation par information :

    panel_publish(section="avancement", content="Lot 1 livré : modèle serveur du volet")

Repli si l'outil est absent (plugin non installé) : la voie RPC directe —

    opencode api post /api/rpc/profiles/publish --data '<corps>'

avec pour corps `{"input":{"sessionID":"<session>","section":"<section>","content":"<contenu>"}}`
(le numéro de session est dans `$OPENCODE_SESSION_ID`).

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
