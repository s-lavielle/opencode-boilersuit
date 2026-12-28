# Guides utilisateur

> Public : **utilisateurs** d'opencode-boilersuit — ceux qui pilotent des
> projets et des sessions de travail. Première rédaction : 2026-11-24.
> Adaptée au socle : 2026-12-18.

## La philosophie de l'outil

### Simple à installer, simple à redéployer

- **Intégralement dockerisé, déployé rapidement.** Le socle s'installe
  pas à pas ([INSTALL.md](../../INSTALL.md)) et chaque projet reçoit son
  instance automatiquement — port, `HOME`, configuration — sans réglage
  manuel.
- **Des outils éprouvés, un paramétrage qui se remonte.** Des composants
  connus (OpenCode, Docker) et une configuration de référence
  resynchronisable : l'ensemble se redéploie facilement sur un autre
  poste et se maintient dans la durée.

### Un outil de travail en commun

- **Tout le cycle du projet, toutes les personnes concernées.**
  Conception, suivi, développement, revue, communication : l'outil
  accompagne le projet de bout en bout et s'adresse à quiconque y
  collabore — pas aux seuls développeurs.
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
- **Une session = un projet, un sujet.** Un périmètre clair, un travail
  visible (pas de tunnel, pas de blocage caché).
- **L'agent n'agit que sur son périmètre.** Il travaille dans le projet
  monté de son instance ; la stack Docker du projet lui reste étrangère
  (il ne la modifie jamais), et les commandes hôtes passent par des
  alias pré-déclarés — jamais de commande libre sur votre machine.

## Parcours de lecture

1. [`projets.md`](projets.md) — piloter ses projets et ses instances.
2. [`session-de-travail.md`](session-de-travail.md) — conduire une
   session de travail.
3. [`depannage.md`](depannage.md) — quand ça ne va pas.

## Sommaire

- [`projets.md`](projets.md) — piloter ses projets et ses instances
  (démarrer, arrêter, statut, diagnostic, alias, plusieurs projets,
  appairage).
- [`surcharges.md`](surcharges.md) — adapter la configuration OpenCode
  d'une instance : la surcharge `opencode.surcharge.jsonc`, type par
  type.
- [`session-de-travail.md`](session-de-travail.md) — une session de
  travail : ce qu'elle peut faire, comment elle se conduit.
- [`variables-environnement.md`](variables-environnement.md) — les
  jetons et clés à configurer (fournisseurs de modèles, modules).
- [`modules.md`](modules.md) — ce qu'est un module (un MCP et tout ce
  qu'il lui faut) : activer ou retirer une fonctionnalité.
- [`runners.md`](runners.md) — les runners : exécutions dans le
  conteneur applicatif, alias de commandes hôtes.
- [`depannage.md`](depannage.md) — cas courants (l'installation reste
  dans [INSTALL.md](../../INSTALL.md)).

Pour le détail technique d'une commande, la référence reste
[README.md](../../README.md).
