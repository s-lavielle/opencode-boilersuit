# Dispositifs enfichables

> Première rédaction : 2026-11-12.

Un projet géré par opencode-docker reçoit des fonctionnalités
**enfichables** : on branche ce dont il a besoin, rien de plus.

## Les trois familles de dispositifs

- **Modules** — un service et tout ce qui l'accompagne (ses outils, ses
  consignes, son installation). Exemples : tickets GitLab, navigation
  web, emails, exécution de commandes dans le projet.
- **Skills** — procédures que l'agent suit à la demande : démarrage de
  session, ouverture d'une fenêtre de travail, sauvegarde de contexte,
  synthèse client…
- **Règles** — consignes permanentes de travail : validation des
  commits, pilotage de session, style documentaire, périmètre…

Un dispositif **non activé n'existe pas** pour le projet concerné : ni
processus, ni outil, ni consigne.

## Activation par projet

Chaque projet n'active que les dispositifs dont il a besoin, par les
commandes `opencode-project-py module|skill|rule enable|disable <projet>`.
Par famille, un dispositif est :

- **socle** — installé d'office sur tout projet ;
- **optionnel** — il attend une activation explicite.

Une désactivation explicite est stable : le dispositif ne revient pas
aux synchronisations suivantes. Les éléments présents dans le projet
mais inconnus des catalogues (skills ou règles personnels) ne sont
jamais modifiés.

## Dépendances

Un dispositif peut en appeler d'autres, **dans une seule direction** :

```text
module <- skill <- règle
```

- un skill peut avoir besoin de modules ou d'autres skills ;
- une règle peut avoir besoin de modules, de skills ou d'autres règles ;
- l'inverse est impossible (un module n'exige jamais un skill ou une
  règle ; un skill n'exige jamais une règle).

Un dispositif dont une dépendance manque est **« en attente »** : il
n'est pas installé, il est signalé, et il rejoint le projet dès que la
dépendance est satisfaite — sans intervention.

## Activer ou retirer un ensemble

`enable` et `disable` prennent un drapeau `--cascade` :

- **sans lui**, la commande agit sur les seuls éléments nommés et, si
  quelque chose bloque, s'arrête en l'expliquant (« il manque telle
  dépendance », « tel élément s'appuie encore sur ceci ») ;
- **avec lui**, elle propage : l'activation tire tout ce dont l'élément
  a besoin, le retrait retire tout ce qui s'appuie sur lui.

Règle simple : sans `--cascade`, on ne casse rien et on ne tire rien ;
avec, on aligne tout l'ensemble sur la demande.

## Deux espaces de contenu

Les dispositifs viennent de deux espaces, distingués par leur **source** :

- **générique** (`rules/`, `skills/` du dépôt) — ce qui sert à n'importe
  qui, quelle que soit l'entreprise ;
- **entreprise** (`entreprise/`) — ce qui est transverse à tous les
  projets de l'entreprise mais propre à celle-ci (workflow interne,
  vocabulaire, procédures internes).

Les deux espaces se gèrent de la même façon (activation par projet,
dépendances, socle) ; seule la source change, affichée par `rule list` /
`skill list`. Un nom est **unique entre les espaces** : un conflit est
refusé au chargement. Le spécifique projet n'y va pas : il vit dans
`agent/knowledge/` du projet concerné.
