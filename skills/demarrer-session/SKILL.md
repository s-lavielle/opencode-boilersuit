---
name: demarrer-session
description: Démarre la session du bon pied — contrôle de propreté et choix de la branche de travail (branche courante, branches principales avec descriptifs, tag ou commit libre), puis confirmation. À utiliser en début de session quand du code va être modifié, ou quand l'utilisateur veut choisir ou changer de branche de travail.
---

# Démarrage de session : branche de travail

La branche de travail ne se devine pas : elle se déclare et se confirme.
Elle sera la base des worktrees et l'état restauré à la libération des
fenêtres. Voir le skill `worktrees-modele` pour le modèle détaillé.

## Déroulé

1. **Lire les settings du projet** (`<projet>/agent/settings/project-settings.yaml`) :
   `conventions.default_branch` (branche usuelle) et
   `conventions.main_branches` (branches principales, avec leur
   descriptif).
2. **Contrôler la branche de travail** : branche courante du répertoire
   principal (`git -C <projet> branch --show-current`, `git status
   --short`).
3. **Si l'arbre n'est pas propre** : dire clairement que la branche de
   travail actuelle (la nommer) n'est pas propre et qu'elle doit l'être,
   puis proposer de nettoyer :
   - `stash` (mettre de côté),
   - `commit` (figer, avec validation du découpage et du contenu),
   - `abandon` des modifications.
4. **Proposer le choix de la branche de travail** (outil `question`) :
   - la branche courante (proposée uniquement si elle est propre) ;
   - les branches principales du dépôt — liste déclarée dans les settings,
     complétée par les branches récentes détectées — **avec leur
     descriptif** ;
   - un champ libre : repartir d'un tag ou d'un commit précis.
5. **Confirmer la retenue** : branche + SHA + propreté, en une ligne.
   Un tag ou un commit comme base fonctionne avec `worktree add --base
   <ref>` ; la libération y retourne en HEAD détaché.

## Rappels

- Un worktree = un lot de travail : la livraison (push) d'un lot le rend
  supprimable (`worktree close`, ou balayage automatique après
  `worktree add` / `worktree release`) ; le lot suivant démarre dans un
  nouveau worktree. Voir le skill `worktrees-modele` pour les garde-fous.
- Changer de branche de travail en cours de session = fermer la fenêtre
  (si ouverte) et en rouvrir une autre : la restauration doit rester non
  ambiguë.
- Si l'utilisateur a déjà exprimé sa branche de travail dans la session,
  ne pas reposer la question : confirmer simplement.
