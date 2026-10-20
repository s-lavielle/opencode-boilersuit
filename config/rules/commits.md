# Commits

Ne **jamais** créer un commit sans l'approbation explicite de l'utilisateur.

Avant de commiter, présenter systématiquement à l'utilisateur, puis attendre
son accord :

1. **Le message de commit** exact qui sera utilisé (titre + corps, le cas
   échéant) ;
2. **La liste des fichiers contenus dans le commit**, avec les **chemins
   complets** (résultat de `git status` / `git diff --stat` après sélection) ;
3. **Un résumé court** de ce que le commit fait.

Règles :

- L'approbation vaut pour un commit précis : tout ajout de fichier ou
  changement de message ultérieur exige une nouvelle approbation.
- Si l'utilisateur a déjà validé le travail de façon générale, redemander
  quand même l'approbation du commit lui-même.
- Ne pas exécuter `git commit`, `git add` + commit, ni amend/push sans cette
  validation.
- En cas de refus ou de modification demandée, recommencer la présentation.
