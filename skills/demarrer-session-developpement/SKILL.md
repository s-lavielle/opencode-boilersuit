---
name: demarrer-session-developpement
description: Démarre la session du bon pied — contrôle de propreté, choix de la branche de travail (base des worktrees), proposition du worktree du lot, puis confirmation. À utiliser en début de session quand du code va être modifié, ou quand l'utilisateur veut choisir ou changer de branche de travail.
---

# Démarrage de session : branche de travail

La branche de travail ne se devine pas : elle se déclare et se confirme.
Elle sera la base des worktrees et l'état restauré à la libération des
fenêtres — **pas le lieu de travail** : celui-ci est le worktree du lot
par défaut, ou une exception déclarée (règle `worktrees.md`). Voir le
skill `worktrees-modele` pour le modèle détaillé.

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
   - `abandon` des modifications ;

   et proposer également de **rechercher les sessions ayant produit les
   fichiers concernés** — dans les journaux de sessions des instances du
   projet (`session_message` de `<HOME instance>/.local/share/opencode/
   opencode.db`, une base par instance). Leur provenance éclaire le choix :
   un reste de session voisine se fige ou se rend, une modification oubliée
   se nettoie.
4. **Proposer le choix de la branche de travail — base des worktrees,
   pas le lieu de travail** (outil `question` ; chaque candidat nommé
   avec sa provenance, ex. `main(local)` / `main(origin)` — règle
   `provenance-branches`) :
   - la branche courante (proposée uniquement si elle est propre) — le
     travail se fera dans un worktree branché dessus ;
   - les branches principales du dépôt — liste déclarée dans les settings,
     complétée par les branches récentes détectées — **avec leur
     descriptif** ;
   - un champ libre : repartir d'un tag ou d'un commit précis.
5. **Proposer le worktree du lot** — le lieu de travail par défaut :
   `worktree add <projet> <branche du lot>` branché sur la branche de
   travail déclarée (`--base <ref>` pour partir d'ailleurs) ; déplacer la
   session dans le worktree si l'outil est disponible. Pas de
   modification de code (recherche, revue, consultation) : pas de
   worktree à créer.
6. **Confirmer la retenue en une ligne** : branche de travail (branche +
   provenance + SHA + propreté) **+ lieu de travail** (worktree, ou exception
   déclarée : livraison, demande explicite de l'utilisateur). Un tag ou
   un commit comme base fonctionne avec `worktree add --base <ref>` ; la
   libération y retourne en HEAD détaché.
7. **Publier les repères git** dans le volet (règle `info-session`) :
   `panel_set(section="git", key=…)` pour `branche-depart` (avec sa
   provenance), `branche-cible` (branche du lot) et `worktree` (son
   répertoire). À remettre à jour quand le lot ou le worktree change.

## Rappels

- La branche de travail est une base, pas un lieu de travail : proposer
  d'y travailler directement est réservé aux exceptions de la règle
  `worktrees.md` (livraison, demande explicite de l'utilisateur) —
  jamais spontanément.
- Un worktree = un lot de travail : la livraison (push) d'un lot le rend
  supprimable (`worktree close`, ou balayage automatique après
  `worktree add` / `worktree release`) ; le lot suivant démarre dans un
  nouveau worktree. Voir le skill `worktrees-modele` pour les garde-fous.
- Changer de branche de travail en cours de session = fermer la fenêtre
  (si ouverte) et en rouvrir une autre : la restauration doit rester non
  ambiguë.
- Si l'utilisateur a déjà exprimé sa branche de travail dans la session,
  ne pas reposer la question : confirmer simplement.
