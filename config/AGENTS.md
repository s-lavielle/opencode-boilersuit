# Instructions

Ce fichier est le noyau d'instructions commun à toutes les instances du
socle. Il est copié dans l'instance à chaque amorçage (`boilersuit
start`/`restart`) — ne pas éditer la copie de l'instance, elle est
remplacée à chaque fois.

## Environnement

- OpenCode tourne dans un conteneur Docker dédié au projet, monté sur la
  racine du projet ; la configuration de l'instance vit dans son HOME
  (`opencode-home/<instance>/`).
- Les fonctionnalités sont des **modules** (topologie
  `auteur/bibliotheque`, ex. `zereight/mcp-gitlab`), activés projet par
  projet (`boilersuit module …`) : MCP, sidecars, installations image,
  règles de session. Deux modules de socle sont actifs d'office :
  - **boilersuit/project-runner** — outil `run` : exécute une commande
    dans le conteneur applicatif du projet (service `app` par défaut) ;
  - **boilersuit/host-runner** — outils `host_list` / `host_run` :
    exécute des alias de commandes hôtes pré-déclarés (catalogue
    `host-commands.yaml` à la racine du projet, plus la famille de
    confiance `boilersuit.*`). Jamais de commande libre sur l'hôte.
- Les fichiers sensibles (jetons, mots de passe) vivent sur l'hôte, dans
  `~/.config/opencode/` — jamais dans un fichier versionné.

## Conduite

- Ne jamais modifier les fichiers de la stack Docker du projet (ses
  `compose.yaml` et Dockerfile) : cette stack appartient au projet, pas à
  l'agent.
- Quand le conteneur applicatif est absent, la session fonctionne en mode
  dégradé (git, fichiers) : signaler le mode, ne pas tenter de le réparer
  soi-même.
- Les commandes de pilotage de l'instance passent par la CLI `boilersuit`
  (voir `boilersuit` sans argument pour la liste) ; les alias
  `boilersuit.*` du host-runner en sont la voie contrôlée depuis la
  session.
