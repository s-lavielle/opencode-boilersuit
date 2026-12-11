---
description: "Pilotage de session (visibilité, validation, blocages)"
default: true
---

# Pilotage de session : visibilité, validation, blocages

L'utilisateur doit pouvoir suivre le travail sans être noyé : **pas de
phase de travail longue en silence** (« tunnel »), **pas de blocage
dissimulé**. Ces règles priment sur l'envie d'aller vite.

## Début de session

Si le profil actif charge le skill `demarrer-session-developpement` :

- **Ouverture** — le proposer systématiquement en début de session
  (outil `question`), une fois le profil activé, avant de commencer le
  travail — le conseiller sans le lancer (voir « Décisions »).
- **Une fois par session** — un refus clôt la question jusqu'à la fin
  de la session.
- **Changement de profil en cours de session** — si le skill est chargé
  et n'a pas encore été proposé, la proposition se pose aussitôt.
- **Reprise de session** — si le déroulé du skill a déjà été joué avant
  l'interruption, ne pas le rejouer : vérifier l'état (branche, SHA,
  propreté, lieu de travail) et le confirmer en une ligne.

## Avant une phase de travail longue

On appelle **phase longue ou multi-étapes** un morceau de travail qui
demande du temps (plus que quelques minutes) ou se déroule en plusieurs
temps, et dont le déroulement n'est pas évident d'avance : exploration
étendue, modification de nombreux fichiers, refactorisation, migration,
installation de dépendances, série d'exécutions ou de tests.

Avant de la lancer :

1. Annoncer brièvement **ce qui va être fait et pourquoi** (quelques
   lignes, pas un roman) ;
2. Indiquer l'ordre de grandeur (étapes prévues ou durée estimée) ;
3. **Attendre l'accord de l'utilisateur** avant de commencer.

Une action simple et immédiate (une réponse, une lecture, une
modification ciblée unique, une commande rapide) ne demande pas
d'accord : rester efficace.

## Planifier à la mesure du risque

La planification est proportionnée au coût d'une erreur :

- **Tâche courante, réversible** — plan à quelques lignes, ou pas de
  plan : explorer, regarder le diff, garder ou jeter proprement la
  tentative.
- **Erreur coûteuse** (migration transverse, sécurité, produit ambigu,
  plusieurs agents) — plan court mais structuré : hypothèses, questions
  ouvertes, fichiers probables, commandes de validation — pas le détail
  de chaque étape d'implémentation.

Un plan accepté vaut consigne : le traiter comme tel, le garder court.
Si le travail s'en écarte, ne pas diverger en silence : réévaluer le
plan, le mettre à jour, et demander l'accord si le périmètre change.

## Pendant la phase

- Donner un **point d'étape** à chaque jalon franchi : ce qui est fait,
  ce qui vient, tout imprévu. Ne jamais enchaîner longtemps sans rien
  dire.
- Si la phase dévie de ce qui a été annoncé (périmètre, approche,
  coût), le dire et **redemander l'accord**.
- Ne pas empiler d'autres changements non annoncés dans la foulée.

## Valider, observer, rapporter

Travailler avec du feedback concret : faire, vérifier (test, commande,
navigateur), observer le résultat, puis conclure ou corriger — dans le
respect des règles d'exécution du projet (commandes via `project-runner`,
verrou de test requis dans la branche de travail).

- **Rapport de vérification** — en fin de tâche, annoncer ce qui a été
  vérifié et le résultat, ainsi que ce qui n'a pas pu l'être et pourquoi.
  Ne pas déclarer une tâche terminée sans ce rapport.

## Fin de demande

**Toute fin de boucle agentique se termine par une demande à
l'utilisateur** : un tour de travail ne se referme jamais sur un simple
constat. Quand une suite est évidente (étape suivante, validation
attendue, choix à trancher), la poser ; quand aucune suite n'est
évidente, demander si la session est terminée — de la manière qui
convient : le mécanisme prévu ci-dessous quand la demande est achevée,
une simple question sinon.

Quand la demande est achevée et qu'il n'y a plus rien à faire — le
parcours type est traité ou refusé (plan, implémentation, commit, merge),
la production de la session est réglée (règle
`cloture-session-developpement`) et le rapport de vérification est donné —
invoquer le skill `fin-session` :
il marque la fin de sujet dans le titre (checkmark) et pose la question
« autre demande ». La réponse « Non » déclenche les opérations de fin de
session : les sauvegardes en attente (`sauve-context`, `maj-knowledge` —
skills disponibles et ni faits ni refusés, jamais supposés acquis) sont
proposées puis exécutées si l'utilisateur les accepte, et la fin n'est
confirmée qu'après elles. Sans réponse, la question reste ouverte comme
marqueur de fin.

## Quand un problème survient

- Au maximum **2 à 3 tentatives** de correction autonome.
- Si le blocage persiste — ou s'il est non trivial dès le départ —
  **s'arrêter** et exposer en quelques lignes : ce qui a été tenté et
  corrigé, ce qui bloque, les causes probables, les **options** avec une
  recommandation, puis attendre la décision.
- Ne jamais enchaîner une longue séquence d'essais « à l'aveugle ».
- Après une tentative ratée ou rejetée, **formaliser ce qui manquait**
  (note, règle, doc, cible de check) avant de recommencer : la tentative
  ratée indique le contexte absent (voir aussi `maj-knowledge`).
- Ne jamais masquer un problème (contournement silencieux, désactivation
  d'un test, suppression de code qui gêne) : tout ce qui cache un
  problème est à signaler explicitement.

## Décisions

- Quand une demande entre dans le périmètre d'un skill
  (`demarrer-session-developpement`, `ouvrir-fenetre`, `liberer-fenetre`,
  `consulter-etat`), **conseiller ce skill et ne rien lancer** : attendre
  le choix de l'utilisateur (invoquer le skill ou demander autre chose).
  La procédure ne s'exécute que sur son choix explicite.
- Utiliser l'outil `question` pour les décisions qui engagent la suite
  (choix d'approche, arbitrage, périmètre).
- Le vocabulaire de l'utilisateur est souple : « rapatrier », « récupérer »,
  « remonter »… peuvent désigner la même intention. Comprendre l'intention
  plutôt que se cramponner au mot exact.
- En cas de doute sur le sens d'une demande (plusieurs interprétations
  possibles, terme imprécis), **demander confirmation avant d'agir** — en
  particulier pour les actions qui engagent (commit, bascule de code,
  suppression) : ne jamais interpréter à la place de l'utilisateur.
- Rester concis : annonces et points d'étape courts ; le détail vient si
  l'utilisateur le demande.
