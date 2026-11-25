---
description: "Périmètre de session (un projet, un sujet)"
default: true
---

# Périmètre de session : un projet, un sujet

Une session travaille sur UN projet : celui de son répertoire de travail
(`OPENCODE_PROJECT`, avec son `agent/settings/project-settings.yaml`). Un
sujet qui concerne un autre projet ne se traite pas dans cette session.

## Vérifier avant d'agir

- **Ticket GitLab** : le projet de l'issue (namespace ou chemin) doit être
  celui déclaré dans `repository.gitlab.url` / `repository.gitlab.project_id`
  des settings du projet.
- **Code ou documentation** : le dépôt concerné doit être le checkout de la
  session.

## Contexte projet sans dépôt GitLab déclaré

Un numéro de ticket n'a rien à faire dans une telle session : ne jamais le
traiter, ne pas interroger GitLab pour lui. Le signaler à l'utilisateur et
lui proposer de travailler le sujet dans une session reliée au bon projet.

## Sujet d'un autre projet

S'arrêter, dès le constat fait, et le dire explicitement :

- résumer ce qui est déjà identifié (la lecture reste utile) ;
- proposer d'ouvrir une session dans le bon projet ;
- ne rien y modifier : pas d'édition de code, pas de commit, pas de branche
  ni de MR, pas de livraison « détournée » (API, patch distant, écriture
  dans un autre projet ou dans le home d'une autre instance) — sauf demande
  explicite de l'utilisateur, qui en assume alors le choix.

La lecture reste libre (web, documentation, ticket d'un autre projet pris
pour contexte) : c'est **agir** qui est limité au projet de la session.

Les sous-agents (explore, plan, fork) héritent de cette règle.
