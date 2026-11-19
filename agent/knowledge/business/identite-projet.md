# Identité du projet

> Première rédaction : 2026-11-18 (renommage du projet).

## En bref

Le projet s'appelle **opencode-boilersuit**. Il s'appelait
**opencode-docker** jusqu'au 2026-11-18 : ce nom ne nommait que
l'implémentation (le conteneur Docker), pas ce que le projet apporte.

## Le nom et son sens

**Boilersuit** — la combinaison de travail : l'équipement complet du
travailleur, en une seule pièce, prêt à enfiler. Le projet habille
chaque projet d'un poste de travail complet et isolé — instance OpenCode
dédiée (conteneur, HOME, port, MCP), règles, skills, knowledge,
worktrees — comme on enfile une combinaison avant de travailler.

## Ce que le renommage ne change pas

Les identifiants internes ont volontairement gardé le préfixe
`opencode-`, pour ne pas déconnecter les instances en cours :

- nom de projet Compose : `opencode-<nom>-<hash>` ;
- image d'outillage : `opencode-outillage` ;
- service Compose : `opencode`.

Le checkout, lui, vit désormais dans `~/opencode-boilersuit` (chemin
libre en principe — voir `project/architecture-execution.md`).

## La commande

La commande de référence porte le nom du projet : **`./boilersuit`**
(ex-`opencode-project-py`). L'ancien script bash `./opencode-project` a
été supprimé en 2026-11-19.
