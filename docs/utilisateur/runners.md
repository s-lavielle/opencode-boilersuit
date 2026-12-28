# Les runners

> Public : **utilisateurs** d'opencode-boilersuit — ceux qui pilotent des
> projets et des sessions de travail. Première rédaction : 2026-12-28.

## Ce que cette page couvre

Ce que sont les deux runners, les **besoins** qu'ils couvrent et leurs
**usages** — dont l'ajout d'une commande hôte à votre projet.

## Les besoins couverts

Une session doit exécuter des commandes du projet (tests, build, CLI
métier…), et parfois agir sur votre machine (livrer une branche, ouvrir
une page) — sans jamais y faire n'importe quoi. Deux besoins, deux
runners : les deux modules de **socle** (`boilersuit/project-runner`,
`boilersuit/host-runner`), actifs d'office sur chaque projet.

- **Les commandes du projet tournent dans le conteneur applicatif** —
  c'est le terrain d'exécution nominal de la session ; votre machine
  n'en fait pas partie.
- **Les actions sur l'hôte passent par des alias déclarés à l'avance** —
  jamais de ligne de commande libre : chaque action est un nom connu,
  avec des paramètres bornés.

## Les usages

### Exécuter dans le conteneur applicatif — `boilersuit/project-runner`

L'outil `run` exécute une commande dans le conteneur applicatif du
projet (service Compose `app`, utilisateur `app` par défaut — surcharge
possible via `APP_SERVICE` / `APP_USER` dans `.env.d/<instance>.env`,
préservée à la réécriture) et en rapporte la sortie. Tests, build, CLI
métier : tout passe par là.

C'est le mode **nominal** d'exécution. Le conteneur appartient à la
stack Docker du projet, que l'agent ne modifie jamais ; sans lui, la
session bascule en **mode dégradé** (git, fichiers) et le signale — les
exécutions dans `app` sont indisponibles.

### Agir sur l'hôte, alias par alias — `boilersuit/host-runner`

L'agent n'exécute jamais de commande libre sur l'hôte : il invoque des
**alias nommés**. `host_list` donne le catalogue et les paramètres
autorisés de chaque alias ; `host_run` exécute un alias avec vos valeurs
— validées (énumération ou format) **avant** exécution, reconduites sans
shell, et journalisées.

Deux familles d'alias, deux périmètres de configuration — c'est l'objet
même du mécanisme :

- **la famille de confiance `boilersuit.*` — la configuration générale,
  commune à tous les projets.** Le socle promet les mêmes alias à chaque
  projet géré par l'instance : lecture sans effet de bord
  (`boilersuit.list`, `boilersuit.module.list|info`), la livraison d'une
  branche (`boilersuit.git.push`) et l'ouverture d'une page
  (`boilersuit.web.open`). Les commandes de vie de l'instance
  (`start`, `restart`, `module enable|disable`, …) n'y figurent pas :
  elles restent **humaines**, via la CLI `boilersuit`. Cette composition
  évolue avec la version du socle : pour le catalogue du jour et les
  paramètres de chaque alias, c'est `host_list` qui fait foi ;
- **les commandes déclarées — la configuration par projet, sa
  surcharge.** Des données, pas du code : les fichiers
  `host-commands.yaml` puis `host-commands.d/*.yaml` à la racine du
  projet, **édités par vous** — l'agent ne les modifie jamais. Elles ne
  valent que pour le projet qui les porte : les autres projets de
  l'instance ne les voient pas.

### Ajouter une commande au projet

Un fichier YAML par commande — `host-commands.d/journal-service.yaml`
par exemple :

```yaml
version: 1
commands:
  journal-service:
    description: "Consulter le journal d'un service"
    argv: ["journalctl", "-u", "{service}", "-n", "{lignes}"]
    params:
      service:
        required: true
        enum: [apache2, postgresql]
      lignes:
        required: false
        default: "100"
        pattern: "^[0-9]{1,4}$"
    requires_lock: false   # true : le verrou de test est exigé
    timeout: 30
```

Ce qui compte :

- un alias nomme un binaire, sa liste d'arguments avec placeholders
  `{param}`, et ses paramètres autorisés : chaque paramètre déclare une
  énumération (`enum`) ou un format (`pattern`, ancré) ; un placeholder
  est un élément entier de `argv`, sa valeur devient un seul argument ;
- les valeurs hors format sont **refusées avant exécution** ; un
  paramètre `internal: true` est rempli par le serveur (`{project}`),
  jamais fourni par l'agent ;
- **ajouter** = déposer le fichier ; **retirer** = le supprimer, ou
  déclarer le retrait (`commands: {<nom>: {disabled: true}}` — y compris
  pour une commande du socle) ; **redéfinir** = déclarer le même nom, la
  dernière définition d'un nom l'emporte (projet après socle,
  `host-commands.d/` après `host-commands.yaml`) ;
- les fichiers sont **relus à chaque appel** : effet immédiat, sans
  redémarrage. Le préfixe `boilersuit.` reste réservé au socle.

Les commandes dites **relais** s'ajoutent de la même façon, avec
`relay: <canal>` : `host` exécute sur l'hôte avec votre identité SSH,
`url` ouvre une page dans votre navigateur. Le socle en porte deux —
`boilersuit.git.push`, `boilersuit.web.open`.

### Vérifier et journaliser

- `./boilersuit hostcheck <projet>` valide les sources (socle et
  commandes du projet) : `0` = valide ou absent, `1` = invalide ;
- chaque exécution est journalisée (alias, paramètres, code de sortie)
  dans `opencode-home/<instance>/host-runner.log`.

## Pour aller plus loin

- Les modules de socle : [modules.md](modules.md).
- Ce qu'une session peut faire : [session-de-travail.md](session-de-travail.md).
