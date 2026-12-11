---
description: "Validation des commits (découpage, contenu)"
default: true
---

# Commits

Aucun commit — ni aucun ensemble de commits — n'est effectué sans que
l'utilisateur ait validé **leur découpage et leur contenu**.

- **Découpage** : la façon dont le travail est réparti en commits (un
  commit = un changement cohérent) et l'ordre retenu ;
- **Contenu** : ce que contient chaque commit — fichiers, diff, message.

Avant de commiter, présenter systématiquement à l'utilisateur, puis attendre
son accord :

1. **Le découpage** : les commits prévus, dans l'ordre, et ce que chacun
   regroupe (pour un commit isolé, cette ligne se confond avec le résumé) ;
2. **Le message de commit** exact qui sera utilisé pour chacun (titre +
   corps, le cas échéant) ;
3. **La liste des fichiers contenus dans le commit**, avec les **chemins
   complets** (résultat de `git status` / `git diff --stat` après sélection) ;
4. **Un résumé court** de ce que chaque commit fait.

Règles :

- **Proposition après modifications** : quand la session a produit des
  modifications dans le projet, l'agent propose systématiquement leur
  commit — même présentation que ci-dessus (découpage, message, fichiers,
  résumé) — avant de considérer la demande achevée (la clôture de session en
  dépend : règle `cloture-session-developpement`). Un refus de
  l'utilisateur vaut décision.
- L'approbation vaut pour un découpage et un contenu précis : tout ajout de
  fichier, changement de message ou regroupement différent exige une
  nouvelle approbation.
- Si l'utilisateur a déjà validé le travail de façon générale, redemander
  quand même l'approbation des commits.
- Une demande générale (« rapatrie », « mets à jour », « livre »…) ne vaut
  jamais approbation d'un commit : le découpage et le contenu sont
  confirmés séparément.
- Ne pas exécuter `git commit`, `git add` + commit, ni amend/push sans cette
  validation.
- En cas de refus ou de modification demandée, recommencer la présentation.
- Un commit déjà créé n'est jamais défait de sa propre initiative :
  proposer les options et attendre la décision.
