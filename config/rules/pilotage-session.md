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

## Quand un problème survient

- Au maximum **2 à 3 tentatives** de correction autonome.
- Si le blocage persiste — ou s'il est non trivial dès le départ —
  **s'arrêter** et exposer en quelques lignes : ce qui bloque, les
  causes probables, les **options** avec une recommandation, puis
  attendre la décision.
- Ne jamais enchaîner une longue séquence d'essais « à l'aveugle ».
- Ne jamais masquer un problème (contournement silencieux, désactivation
  d'un test, suppression de code qui gêne) : tout ce qui cache un
  problème est à signaler explicitement.

## Décisions

- Utiliser l'outil `question` pour les décisions qui engagent la suite
  (choix d'approche, arbitrage, périmètre).
- Rester concis : annonces et points d'étape courts ; le détail vient si
  l'utilisateur le demande.
