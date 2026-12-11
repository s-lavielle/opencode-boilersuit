# Assets enfichables

> Première rédaction : 2026-11-12 (« dispositifs enfichables »).
> Mise à jour : 2026-11-17 — vocabulaire « asset », commande unique
> `asset`, profils de session. Mise à jour : 2026-11-27 — frontière
> règle / skill (cas `revue-code`). Mise à jour : 2026-12-02 — valeurs
> propres au projet : les settings, pas les assets.

Un projet géré par opencode-boilersuit reçoit des fonctionnalités
**enfichables** : on branche ce dont il a besoin, rien de plus.

## Les quatre familles d'assets

- **Modules** — un service et tout ce qui l'accompagne (ses outils, ses
  consignes, son installation). Exemples : tickets GitLab, navigation
  web, emails, exécution de commandes dans le projet.
- **Skills** — procédures que l'agent suit à la demande : démarrage de
  session, ouverture d'une fenêtre de travail, sauvegarde de contexte,
  synthèse client…
- **Règles** — consignes permanentes de travail : validation des
  commits, pilotage de session, style documentaire, périmètre…
- **Fragments de contexte** — les bouts du schéma de validation du
  settings du projet (`project-settings.yaml`) : chaque fragment décrit une
  partie du contexte (le dépôt GitLab, les tags du board, les branches de
  travail…) et n'est validé que s'il est activé. Un outillage qui
  exploite une section du contexte déclare le fragment qui la porte.

Un asset **non activé n'existe pas** pour le projet concerné : ni
processus, ni outil, ni consigne, ni règle de validation du contexte.

## Règle ou skill : la frontière

Une **règle** dit *comment travailler* : une contrainte de conduite qui
s'applique dès que le travail concerné se fait, sans geste de l'agent
(`commits`, `style-doc`). Un **skill** dit *comment dérouler* une tâche :
une procédure invoquée à la demande, en étapes (`demarrer-session-developpement`).

Quand le contenu tient de la contrainte et non de la procédure, le
critère décisif est l'**invocation** : voulue à la demande, depuis
n'importe quelle session → skill ; voulue présente sans y penser dès
qu'on fait ce travail → règle, portée par un profil. Constaté le
2026-11-27 sur `revue-code` (conduite de la revue) : écrit d'abord en
règle, converti en skill socle sur choix humain — la doc ne disait pas
où s'arrêtait la procédure et où commençait la contrainte.

## Valeurs propres au projet : les settings, pas les assets

Un asset ne porte **jamais une valeur propre au projet** (chemin,
nom, adresse…) : la valeur est lue dans les settings
(`project-settings.yaml`, un champ par réglage, porté par un fragment
de schéma activable) et l'asset ne fait que **documenter le réglage et
son défaut**. Tout réglage ainsi paramétrable garde une **valeur par
défaut** quand il est absent ou vide : rien ne devient obligatoire.

Constaté le 2026-12-02 sur le répertoire d'échange : sa racine est
`conventions.exchange_dir` (défaut `tmp`), les fichiers s'y rangent
dans un sous-répertoire daté du jour (`AAAA-MM-JJ`, nommage fixe — non
paramétrable, c'est une convention, pas un réglage). La règle
`fichiers-echange` ne mentionne plus `tmp/` en dur.

## Compétences : les modules par catégorie fonctionnelle

Deux modules qui font la même chose (deux forges de code, deux
logiciels de mail) n'ont aucun intérêt à coexister : ce sont des
**alternatives**. Une **compétence** nomme la catégorie (`forge`,
`mailer`, `browser`) : le projet en choisit un fournisseur, un profil
demande « une forge » plutôt qu'un nom d'outil. Un module peut couvrir
plusieurs compétences. Vocabulaire et règles techniques :
`project/systeme-dependances.md` (« Modèle des compétences »).

## Profils de session

Un profil regroupe des **ensembles nommés d'assets**, chargés **ensemble
dans une session** selon le travail demandé : l'utilisateur choisit un
profil en début de session et la session ne porte que le contexte
correspondant. Un profil **n'est pas un asset** : c'est un ensemble
nommé de graines. Voir `project/profils-session.md`.

## Activation par projet

Chaque projet n'active que les assets dont il a besoin, par la commande
unique `boilersuit asset enable|disable <projet>` (famille avec
`--type rule|skill|module|settings`, toutes par défaut). Par famille, un
asset est :

- **socle** — installé d'office sur tout projet ;
- **optionnel** — il attend une activation explicite.

Un **module de socle** (indispensable au fonctionnement de l'outillage)
ne se désactive pas par erreur : la commande refuse, sauf demande
explicite (`--force`).

Une désactivation explicite est stable : l'asset ne revient pas
aux synchronisations suivantes. Les éléments présents dans le projet
mais inconnus des catalogues (skills ou règles personnels) ne sont
jamais modifiés. Spécificité des fragments de settings : leur activation
**suit les outils actifs** — un fragment n'est validé que si un outil
activé l'exploite, ou si le projet l'a demandé explicitement. Le
settings n'exige donc jamais une donnée qu'aucun outil n'utilise.

## Dépendances

Un asset peut en appeler d'autres, **dans une seule direction** :

```text
contexte <- module <- skill <- règle
```

- un fragment de contexte peut en appeler d'autres (les tags du board
  supposent le dépôt déclaré) ;
- un module, un skill ou une règle peut avoir besoin de fragments de
  contexte, de modules, de skills ou de règles selon sa place dans la
  pile — jamais d'un asset d'une couche supérieure.

Un asset dont une dépendance manque est **« en attente »** : il
n'est pas installé, il est signalé, et il rejoint le projet dès que la
dépendance est satisfaite — sans intervention.

Spécificité des **profils** : hors de la pile de couches — la charge
d'un profil est la fermeture de dépendances de ses assets.

## Activer ou retirer un ensemble

`enable` et `disable` prennent un drapeau `--cascade` :

- **sans lui**, la commande agit sur les seuls éléments nommés et, si
  quelque chose bloque, s'arrête en l'expliquant (« il manque telle
  dépendance », « tel élément s'appuie encore sur ceci ») ;
- **avec lui**, elle propage : l'activation tire tout ce dont l'élément
  a besoin, le retrait retire tout ce qui s'appuie sur lui.

Règle simple : sans `--cascade`, on ne casse rien et on ne tire rien ;
avec, on aligne tout l'ensemble sur la demande. Les fragments de settings
font exception : leur lien vers l'outil qui les exploite est **souple** —
l'activation les tire d'eux-mêmes, jamais bloquée par eux, et un fragment
peut être **retiré même si un outil l'exploite encore** : c'est une
dérogation, conservée jusqu'à ce qu'on la lève.

## Deux espaces de contenu

Les assets viennent de deux espaces, distingués par leur **source** :

- **générique** (les catalogues `rules/`, `skills/`, `modules/`,
  `settings/` et `profiles.yaml` du dépôt) — ce qui sert à n'importe
  qui, quelle que soit l'entreprise ;
- **entreprise** (`entreprise/`) — ce qui est transverse à tous les
  projets de l'entreprise mais propre à celle-ci (workflow interne,
  vocabulaire, procédures internes).

Les deux espaces se gèrent de la même façon (activation par projet,
dépendances, socle) ; seule la source change, affichée par `asset list`.
Un nom est **unique entre les espaces** : un conflit est refusé au
chargement. Le spécifique projet n'y va pas :
il vit dans `agent/knowledge/` du projet concerné.
