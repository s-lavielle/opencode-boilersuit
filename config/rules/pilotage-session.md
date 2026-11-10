# Pilotage de session : visibilité, validation, blocages

L'utilisateur doit pouvoir suivre le travail sans être noyé : **pas de
phase de travail longue en silence** (« tunnel »), **pas de blocage
dissimulé**. Ces règles priment sur l'envie d'aller vite.

## Avant une phase de travail longue

Une **phase longue ou multi-étapes** est toute séquence engageante :
exploration étendue, modification de nombreux fichiers, refactorisation,
migration, installation de dépendances, série d'exécutions ou de tests,
tâche qui dépasse quelques minutes ou dont le déroulement n'est pas
évident d'avance.

Avant de la lancer :

1. Annoncer brièvement **ce qui va être fait et pourquoi** (quelques
   lignes, pas un roman) ;
2. Indiquer l'ordre de grandeur (étapes prévues ou durée estimée) ;
3. **Attendre l'accord de l'utilisateur** avant de commencer.

Une action simple et immédiate (une réponse, une lecture, une
modification ciblée unique, une commande rapide) ne demande pas
d'accord : rester efficace.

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

## Quand un problème survient

- Au maximum **2 à 3 tentatives** de correction autonome.
- Si le blocage persiste — ou s'il est non trivial dès le départ —
  **s'arrêter** et exposer en quelques lignes : ce qui a été tenté et
  corrigé, ce qui bloque, les causes probables, les **options** avec une
  recommandation, puis attendre la décision.
- Ne jamais enchaîner une longue séquence d'essais « à l'aveugle ».
- Ne jamais masquer un problème (contournement silencieux, désactivation
  d'un test, suppression de code qui gêne) : tout ce qui cache un
  problème est à signaler explicitement.

## Décisions

- Quand une demande entre dans le périmètre d'un skill
  (`demarrer-session`, `ouvrir-fenetre`, `liberer-fenetre`,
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
