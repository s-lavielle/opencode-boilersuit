# Guides utilisateur

> Public : **utilisateurs** d'opencode-boilersuit — ceux qui pilotent des
> projets et des sessions de travail. Les guides destinés aux
> contributeurs sont dans [../developpeur/](../developpeur/) ; le
> vocabulaire est partagé : [../concepts.md](../concepts.md).
> Première rédaction : 2026-11-24.

## La philosophie de l'outil

Quelques idées sur lesquelles tout le reste repose — les définitions
exactes sont dans le [glossaire](../concepts.md).

### Simple à installer, simple à redéployer

- **Intégralement dockerisé, déployé rapidement.** Le socle s'installe
  pas à pas ([INSTALL.md](../../INSTALL.md)) et chaque projet reçoit son
  instance automatiquement — port, `HOME`, configuration — sans réglage
  manuel.
- **Des outils éprouvés, un paramétrage qui se remonte.** Des composants
  connus et une configuration de référence resynchronisable : l'ensemble
  se redéploie facilement sur un autre poste et se maintient dans la
  durée.

### Un outil de travail en commun

- **Tout le cycle du projet, toutes les personnes concernées.**
  Conception, suivi, développement, revue, communication : l'outil
  accompagne le projet de bout en bout et s'adresse à quiconque y
  collabore — pas aux seuls développeurs.
- **Des pratiques partagées.** Ce qu'une session apprend ne reste pas
  dans la session : les pratiques de l'équipe se disent, se documentent
  et se transmettent (règles, skills, knowledge) d'un projet à l'autre.
- **Ancré dans le métier de l'entreprise.** Les pratiques communes
  reprennent celles déjà en place — vocabulaire, workflows, procédures
  internes (la source `entreprise/`) : l'outil les sert, il ne les
  invente pas.
- **Les outils normaux du travail.** Git, l'IDE, la forge, le
  navigateur, Docker : l'outil s'y ajoute, il ne les remplace pas — ce
  que vous savez faire avec eux reste valable.
- **Un cadre mixte IA / non-IA.** Le rapport à l'IA varie d'une personne
  à l'autre : le cadre reste accessible et respectueux des pratiques
  humaines, pour travailler avec l'agent comme sans lui.

### Un cadre de travail clair

- **Un projet = un poste de travail isolé.** Chaque projet géré reçoit
  son instance (conteneur, port, `HOME`, MCP) : les projets ne se
  marchent pas dessus, et plusieurs tournent en même temps.
- **On branche ce dont on a besoin, rien de plus.** Les fonctionnalités
  sont des **assets** activés projet par projet ; un asset non activé
  n'existe pas. Côté session, le **profil** choisi au démarrage décide
  de ce qui est chargé pour le travail du jour.
- **Une session = un projet, un sujet.** Un périmètre clair, un travail
  visible (pas de tunnel, pas de blocage caché), et des commits validés
  par vous avant d'être créés.
- **Le travail va par lots.** Un worktree par lot, le push clôt le lot ;
  la branche de travail reste libre et propre pour les autres, et un
  seul essai à la fois s'y déroule (verrou d'essai).
- **Les paramètres du projet sont connus, pas devinés.** Les settings
  sont saisis une fois, validés par un schéma, jamais écrasés ; l'agent
  lit l'état publié au lieu d'interpréter les fichiers.
- **L'agent garde la mémoire.** Le répertoire `agent/` du projet porte
  le contexte des sessions, la knowledge durable et les frictions
  transformées en améliorations : chaque session repart où la précédente
  s'est arrêtée.

## Parcours de lecture

1. [../concepts.md](../concepts.md) — le vocabulaire : projet géré,
   instance, session, asset, lot, fenêtre.
2. [`projets.md`](projets.md) — piloter ses projets et ses instances.
3. [`session-de-travail.md`](session-de-travail.md) — conduire une
   session : profil, ticket, branche, commits, fin de session.
4. [`lots-et-fenetres.md`](lots-et-fenetres.md) — travailler en lots :
   worktrees, verrou d'essai, fenêtres.
5. [`assets.md`](assets.md) — équiper un projet : activer / désactiver
   règles, modules, skills, profils. Le détail des modules :
   [`modules.md`](modules.md).
6. [`settings-projet.md`](settings-projet.md) — renseigner les settings
   du projet.
7. [`depannage.md`](depannage.md) — quand ça ne va pas.

## Sommaire

Disponibles :

- [`projets.md`](projets.md) — piloter ses projets et ses instances
  (démarrer, arrêter, statut, diagnostic, alias, plusieurs projets,
  appairage).
- [`session-de-travail.md`](session-de-travail.md) — le cycle de vie
  d'une session de travail (profil, ticket, branche, commits, fin de
  session).
- [`lots-et-fenetres.md`](lots-et-fenetres.md) — lots de travail,
  worktrees, verrou d'essai, fenêtres de travail.
- [`assets.md`](assets.md) — activer / désactiver règles, modules,
  skills ; profils de session.
- [`modules.md`](modules.md) — ce qu'est un module (MCP, logiciel
  embarqué, montage) et ce que fait son activation.
- [`settings-projet.md`](settings-projet.md) — saisir et valider les
  settings du projet.
- [`depannage.md`](depannage.md) — cas courants (l'installation reste
  dans [INSTALL.md](../../INSTALL.md)).
- [`module-gitlab.md`](module-gitlab.md) — créer, poser et renouveler le
  jeton d'accès GitLab du module `zereight/mcp-gitlab`.

Pour le détail technique d'une commande, la référence reste
[README.md](../../README.md).
