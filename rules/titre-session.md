---
description: "Titre de session : marquer l'état (en cours, interaction attendue, fin de sujet) et l'avancement [n/m]"
default: true
---

# Titre de session : marquer l'état et l'avancement

Le titre d'onglet dit, sans ouvrir la session, où en est la session : un
travail en cours, une interaction attendue de l'utilisateur, ou plus rien à
reprendre — et, pour le sujet en cours, où en est l'avancement. Ce statut
est un **préfixe** posé devant l'intitulé existant, fait de deux pièces
**décorrélées** :

    <marqueur d'état> [<étape>/<total>] <intitulé en place>

- **le marqueur d'état** — un seul à la fois, jamais deux cohabitants :
  - `▶ <intitulé en place>` — le **travail est en cours** ;
  - `? <intitulé en place>` — une **interaction est attendue** de
    l'utilisateur ;
  - `✓ <intitulé en place>` — la session **n'a plus de sujet en cours** ;
- **le compteur d'étapes** `[<n>/<m>]` — l'avancement du sujet, placé
  après le marqueur **quel qu'il soit** : `▶ [2/5] …` en travail,
  `? [2/5] …` en attente, `✓ [5/5] …` en fin de sujet. Absent tant que les
  étapes n'ont pas été évaluées.

Discipline commune :

- le préfixe est un **état** posé devant l'intitulé existant, quel qu'il
  soit, sans jamais le modifier ; session sans intitulé : en composer un
  minimal, repris du sujet traité ;
- l'intitulé lui-même n'est pas du ressort de cette règle : il se compose
  là où il est pris en charge (règles de module forge, qui le tirent du
  ticket) ;
- un seul marqueur d'état à la fois ; le compteur, lui, suit le marqueur
  tant que le sujet dure ;
- tous les préfixes se posent par renommage explicite (outil
  `opencode.session_rename`).

## Le compteur d'étapes — `[<n>/<m>]`

Dès qu'il se lance dans une séance de travail sur le sujet, l'agent
**évalue les étapes qu'il envisage de réaliser** — le plan retenu, ou les
temps du travail annoncé — et les affiche après le marqueur : `[1/5]` au
premier temps, `[2/5]` au second. Une séance d'une seule étape donne
`[1/1]` : le compteur dit ce qu'il reste à parcourir, pas la complexité.

Le compteur est tenu à jour au fil du travail, sans attendre la fin :

- à chaque étape franchie : `[2/5]` → `[3/5]` ;
- à chaque **réévaluation du total**, qui évolue avec ce que le travail
  révèle : `[2/5]` → `[2/6]`, voire `[2/7]` — le dénominateur n'est pas
  figé, il dit ce qu'on en sait maintenant.

Décorrélé du marqueur, il ne change pas quand le marqueur change : posé
sur `▶`, il reste en place derrière `?` puis `✓`. Il tombe quand le sujet
tombe : nouveau sujet, le préfixe entier — marqueur et compteur — est
retiré, et une nouvelle évaluation se fera au prochain lancement de
travail.

## Poser le « ▶ » — le travail est en cours

Dès que le travail sur le sujet démarre — demande reçue et traitable,
première étape entamée ou plan retenu —, préfixer le titre de la marque
« ▶ », avec le compteur évalué (ex. `▶ [1/5] <intitulé>`). Le marqueur
reste tant que le travail poursuit, son compteur avançant avec lui.

Ne pas le poser ni le retirer à chaque tour de parole : il porte une séance
de travail, pas un tour.

## Poser le « ? » — une interaction est attendue

Dès que l'agent formule une demande **explicite** à l'utilisateur et attend
sa réponse — question posée, choix à arbitrer, validation de commit,
confirmation demandée, décision bloquante —, préfixer le titre de la marque
« ? » : elle **remplace** le « ▶ » éventuel, le compteur reste en place
(ex. `? [2/5] <intitulé>`). Le marqueur reste tant que la réponse n'est pas
venue.

Ne pas le poser à chaque fin de tour : seul un échange explicite attendu le
justifie — pas le simple fait que la main soit à l'utilisateur.

## Retirer le « ? »

Dès que l'interaction est levée — réponse reçue, question tranchée —, le
titre retrouve la marque du travail en cours, « ▶ » (compteur inchangé) :
action explicite, pas un effet attendu, dès la réponse et sans attendre la
suite. Si la réponse achève le sujet, c'est la checkmark qui suit. Un « ? »
qui survit à sa réponse ment sur le statut.

## Poser la checkmark — fin de sujet

Quand la demande courante est **achevée ou refusée** et qu'aucun sujet n'est
en cours, préfixer le titre de la marque « ✓ » :

- **la production est réglée** (règle `cloture-session-developpement`) :
  tant qu'un travail non commité traîne, le sujet est en cours (« ▶ ») —
  pas de checkmark ;
- le point d'exécution est le skill `fin-session` ; la clôture peut aussi se
  jouer **hors skill** — refus de le jouer, « la session est terminée »,
  « ne fait plus rien » : dès qu'une clôture est ainsi constatée, poser la
  checkmark, même sans passer par lui ;
- elle **remplace** un « ▶ » ou un « ? » éventuel : la fin de sujet
  l'emporte, la session peut être rangée — l'interaction de clôture
  (« autre demande ? ») ne rouvre pas un sujet ;
- le compteur reste sur la dernière évaluation faite (ex. `✓ [5/5] …`,
  ou `✓ [2/6] …` si le sujet s'achève autrement qu'annoncé — refus,
  impasse).

## Retirer le préfixe

Dès qu'un **nouveau sujet démarre** dans la même session (nouvelle demande,
nouveau ticket), le titre redevient celui du sujet courant, **sans préfixe**
— marqueur et compteur tombent ensemble — et c'est une action explicite,
pas un effet attendu : premier geste du nouveau sujet, renommer le titre
sans le préfixe. Ne pas compter sur un renommage qui « viendra » (le
renommage par ticket ne se déclenche pas hors ticket) : un `✓` qui survit
à un nouveau sujet ment sur le statut. Le « ▶ » du nouveau travail se
posera au lancement, avec une nouvelle évaluation d'étapes.

## Pourquoi

Le statut se lit à l'onglet : « ▶ » dit que le travail poursuit, « ? » que
la session demande quelque chose et attend une réponse, « ✓ » qu'elle n'a
plus de sujet en cours et peut être rangée sans être ouverte ; sans préfixe,
le sujet n'a pas encore lancé de travail. Le compteur `[n/m]` ajoute
l'avancement : une séance qui s'étire sur plusieurs échanges se lit comme
un travail qui court, et le dénominateur dit si la fin est proche — y
compris quand une interaction a interrompu le travail (`? [2/5] …`). Le
préfixe est un état, jamais un intitulé — et il ne se pose qu'au moment où
l'état change, pas avant.
