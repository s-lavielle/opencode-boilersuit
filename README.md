# opencode-boilersuit — OpenCode Desktop + Docker

Configuration locale permettant d'utiliser **OpenCode Desktop** comme interface graphique, avec le serveur OpenCode exécuté dans un conteneur Docker dédié à chaque projet.

Le script `boilersuit` permet de gérer plusieurs projets OpenCode **simultanément**, avec pour chaque projet :

* un conteneur Docker dédié ;
* un port HTTP dédié ;
* un répertoire `HOME` OpenCode dédié ;
* l'accès au MCP GitLab via un jeton d'accès GitLab (PAT) ;
* un projet source monté exclusivement dans son conteneur.

La configuration intègre deux serveurs MCP :

* **GitLab MCP** (tiers `@zereight/mcp-gitlab`) avec authentification par jeton d'accès GitLab (PAT) ;
* **mailmini MCP** (`imap-mini-mcp`) permettant à OpenCode de lire les emails, les classer et en préparer des brouillons — l'envoi reste toujours humain.

Le module `zedong-peng/imap-draft-mcp` (`imap-draft-mcp`) reste en place pour retest après
la montée de version d'OpenCode (§ « MCP zedong-peng/imap-draft-mcp »).

Le **Thunderbird MCP** (accès aux emails, contacts et calendriers *via* Thunderbird) reste disponible en module optionnel.

> **Déploiement sur une nouvelle machine :** voir [INSTALL.md](INSTALL.md) —
> prérequis (outils de l'hôte, session graphique, jetons), installation pas à
> pas, vérifications et dépannages.

> **Documentation :** voir [docs/](docs/index.md) — glossaire des notions
> ([concepts.md](docs/concepts.md)) et guides, avec deux entrées distinctes :
> [utilisateurs](docs/utilisateur/README.md) et
> [contributeurs](docs/developpeur/README.md). Ce README reste la référence
> technique détaillée.

---

# Configuration

Environnement utilisé :

* Ubuntu 22.04
* Docker 29.7.2
* Docker Compose 5.5.0
* OpenCode Desktop
* OpenCode Server 2.3.2
* imap-mini-mcp (commit 950d7327, module `florianbuetow/imap-mini-mcp`)
* imap-draft-mcp 0.2.0 (module `zedong-peng/imap-draft-mcp`, en retest)
* Thunderbird 140.7.1 ESR (module `mareurs/thunderbird-mcp`, optionnel)
* Thunderbird MCP 0.1.1 (module `mareurs/thunderbird-mcp`, optionnel)

---

# Architecture

```text
                         Hôte Ubuntu
                              │
                 ┌────────────┴────────────┐
                 │                         │
          OpenCode Desktop          Serveur IMAP
                 │                   (fournisseur mail)
                 │ HTTP                    ▲
                 │                         │ IMAP :993
                 ▼                         │
        ┌───────────────────────┐          │
        │  opencode-boilersuit  │   imap-mini-mcp
        │      instance 1       │   (MCP florianbuetow/imap-mini-mcp)
        └───────────┬───────────┘          │
                    │                      │ stdio
                    ├── Projet A           │
                    ├── GitLab MCP         │
                    └── mailmini MCP ─────┘


        ┌───────────────────────┐
        │  opencode-boilersuit  │
        │      instance 2       │
        └───────────┬───────────┘
                    │
                    ├── Projet B
                    ├── GitLab MCP
                    └── mailmini MCP ───▶ imap-mini-mcp ───▶ IMAP
```

Chaque projet possède sa propre instance OpenCode.

> Le module `mareurs/thunderbird-mcp` (optionnel) ajoute la chaîne Thunderbird MCP :
> OpenCode → binaire → extension Thunderbird (HTTP 127.0.0.1:45678) →
> Thunderbird. Voir [modules/mareurs/thunderbird-mcp/README.md](modules/mareurs/thunderbird-mcp/README.md).

Par exemple :

```text
/home/slavielle/workspace/refonte-stgs
        │
        ├── port 4101
        ├── HOME opencode-home/refonte-stgs-985d7c
        └── Compose project opencode-refonte-stgs-985d7c


/home/slavielle/workspace/selectour
        │
        ├── port 4755
        ├── HOME opencode-home/selectour-837b6c
        └── Compose project opencode-selectour-837b6c
```

Les instances peuvent fonctionner simultanément.

---

# Réseau

Les conteneurs utilisent :

```yaml
network_mode: host
```

Le serveur OpenCode écoute sur un port localhost propre à chaque instance.

Le réseau de l'hôte est utilisé pour les accès sortants des MCP : le MCP
`mail-imap` (`imap-draft-mcp`) parle au serveur IMAP du fournisseur
(IMAP/TLS :993). Il permet aussi au Thunderbird MCP (module optionnel)
d'accéder à l'extension Thunderbird via :

```text
127.0.0.1:45678
```

Le MCP Thunderbird fonctionne en **stdio** côté OpenCode et communique avec l'extension Thunderbird via HTTP.

---

# Isolation des projets

Chaque conteneur ne monte que le projet qui lui est associé.

Par exemple :

```text
/home/slavielle/workspace/refonte-stgs
```

est monté dans le conteneur de `refonte-stgs`.

Le conteneur de `refonte-stgs` ne monte pas automatiquement :

```text
/home/slavielle/workspace/selectour
```

Inversement, le conteneur de `selectour` ne monte pas automatiquement :

```text
/home/slavielle/workspace/refonte-stgs
```

Les projets sont donc isolés au niveau des volumes Docker.

---

# Fichiers

Arborescence du dépôt :

```text
~/opencode-boilersuit/
├── compose.yaml
├── config/
│   ├── AGENTS.md
│   └── opencode.jsonc
├── entreprise/        couche entreprise (règles et skills transverses)
├── modules/           catalogue des modules activables par projet
├── rules/             catalogue des règles activables par projet
├── plugins/           plugins cœur, installés sur toute instance
├── Dockerfile
├── .gitignore
├── README.md
├── boilersuit             commande principale (Python)
├── opencode-home/
│   └── .gitkeep
├── project-runner/
├── host-runner/
├── tools/
└── skills/            catalogue des skills activables par projet
```

Les **plugins cœur** de `plugins/` s'installent sur toute instance
(`plugin_config.install`, sans activation), puis s'inscrivent dans le
tableau `plugins` du `opencode.jsonc` à la génération :

- `profiles` — profils de session (volet « Session » dans le client) ;
- `session-status-to-title` — titre de session : marqueurs d'état posés
  sur événements, garde anti-écrasement, question d'ouverture « ticket »
  et renommage d'après le ticket (anciennement `ticket-question`, renommé
  le 2026-12-12) ;
- `session-tabs` — ouverture d'onglets de sessions à la demande d'une
  session (pont RPC vers `ctx.tabs.open`, côté client).

Le répertoire `opencode-home` contient les données locales générées par les instances OpenCode.

Les répertoires d'instances sont créés automatiquement, par exemple :

```text
opencode-home/
├── refonte-stgs-985d7c/
└── selectour-837b6c/
```

Ils ne doivent pas être versionnés dans Git.

Le fichier :

```text
config/opencode.jsonc
```

est le **template de configuration OpenCode** versionné dans Git.

Lors de la création d'une nouvelle instance, ce template est copié dans le `HOME` propre au projet.

---

# Configuration OpenCode

Le fichier versionné :

```text
config/opencode.jsonc
```

contient la configuration commune aux instances.

Les serveurs MCP ne s'y trouvent plus : ils sont portés par les
**modules** (voir [Modules](#modules-fonctionnalités-activables)) et
générés dans chaque instance entre marqueurs :

```jsonc
{
  "$schema": "https://opencode.ai/config.json",
  // ...
  "instructions": [
    // BEGIN rules — généré par `boilersuit asset` (ne pas éditer)
    // END rules
    // BEGIN module-rules — généré par `boilersuit asset` (ne pas éditer)
    // END module-rules
  ],

  // BEGIN modules — généré par `boilersuit asset` (ne pas éditer)
  "mcp": {
    "servers": {}
  },
  // END modules
}
```

Le contenu entre marqueurs est **entièrement régénéré** par
`boilersuit asset generate` (règles du noyau) et
`boilersuit asset enable|disable` (règles de modules) : ne pas
l'éditer à la main.
Le reste du fichier reste libre (éditions manuelles préservées).

Le fichier est copié dans le répertoire de configuration de chaque instance :

```text
opencode-home/<projet>-<hash>/.config/opencode/opencode.jsonc
```

Le fichier du projet est donc une copie locale du template et n'est pas versionné.

---

# Sources de contenu : `generique` et `entreprise`

Les familles d'assets sont chargées depuis plusieurs **sources** : une
racine dont la mise en page reprend celle du dépôt (`rules/`, `skills/`,
`modules/`, `settings/`), et d'où chaque asset tire sa provenance —
affichée en colonne SOURCE par `asset list`.

```text
rules/  skills/         source generique : le dépôt lui-même —
                        conventions utiles à n'importe qui
entreprise/             source entreprise : règles et skills transverses
                        à l'entreprise (voir entreprise/README.md)
```

- **Noms uniques entre les sources** : un même nom dans deux sources est
  refusé au chargement, les deux fichiers étant nommés. Les manifestes
  restant indexés par nom, `asset enable|disable <projet> <nom>`
  est inchangé ; pour « remplacer » un asset générique, le
  désactiver et activer le sien sous un autre nom.
- Les **dépendances** (`depends`) traversent les sources : une règle
  entreprise peut exiger un skill générique. Le socle (`default: true`)
  reste une propriété de l'asset.
- Côté outils de catalogue, chaque `--rules-dir` / `--skills-dir` est
  **répétable** et vaut `id=chemin` (un chemin nu est rattaché à la
  source `generique`, compatibilité historique). L'ancien script bash
  déprécié ne voit que la source `generique` : les assets
  `entreprise` déjà installés sont alors traités comme personnels —
  jamais modifiés, simplement non gérés.
- `entreprise/` reprend la mise en page d'un **dépôt de source** : sa
  migration future vers un dépôt propre (source déclarée, checkout
  externe) ne changera pas le chargement.

---

# Règles (`rules/`)

Le noyau d'instructions des agents, `config/AGENTS.md`, ne contient que le
mécanisme. Les règles elles-mêmes sont découpées, un thème par fichier,
dans les catalogues `rules/` (source `generique`) et `entreprise/rules/`
(source `entreprise`, voir « Sources de contenu ») — **activables par
projet**, comme les skills :

```text
rules/
├── repertoire-agent.md     répertoire agent/ du projet
├── settings-projet.md      settings du projet (project-settings.yaml)
├── choix-outils.md         choix de l'outil (noyau)
├── outils-inhabituels.md   documentation des outils inhabituels (fiches)
├── entretien-guides.md     entretien des guides (mise à jour, élagage)
├── commits.md              validation des commits (découpage, contenu)
├── provenance-branches.md  provenance des branches (main(local), main(origin))
├── style-doc.md            style et lisibilité des contenus documentaires
├── pourquoi.md             documentation du pourquoi (commits, tests, incidents)
├── frictions.md            frictions de session (capture, promotion)
├── pilotage-session.md     pilotage de session (visibilité, validation, blocages)
├── perimetre-projet.md     périmètre de session (un projet, un sujet)
├── titre-session.md        titre de session : marquer la fin de sujet
├── cloture-session-developpement.md  clôture de session de développement (commit, push, synchro)
└── fichiers-echange.md     fichiers d'échange et de travail (répertoire daté)
```

Une règle est un fichier Markdown unique dont les métadonnées vivent dans
un frontmatter YAML (source unique, comme le `SKILL.md` d'un skill,
retiré à la copie) :

```yaml
---
description: Contexte projet (project-settings.yaml)
default: true            # socle (installée d'office) ou optionnelle
bundle: false            # true : assemblée dans le noyau AGENTS.md (toujours chargée)
depends:                 # vocabulaire unifié (voir « Dépendances »)
  modules:
    - project-runner
---
```

## Commandes

```sh
./boilersuit asset list [<projet>] --type rule       état des règles
./boilersuit asset info <nom> --type rule            détail d'une règle
./boilersuit asset enable <projet> <nom>… --type rule    activation (--cascade : + dépendances)
./boilersuit asset disable <projet> <nom>… --type rule   désactivation (--cascade : + dépendants)
./boilersuit asset generate <projet> --type rule     resynchronisation
```

L'installation copie la règle dans `rules/` du répertoire de configuration
de l'instance, **sans son frontmatter** ; la désinstallation la retire. Le
manifeste `rules.yaml` de l'instance est la source de vérité de l'état :

```yaml
enabled:                 # optionnelles explicitement activées
  - frictions
disabled:                # explicitement retirées (y compris du socle)
  - style-doc
```

État effectif : `(socle ∪ enabled) − disabled`. Les règles du **socle**
(`default: true`) sont installées d'office sur toute instance ; les
optionnelles attendent un `asset enable --type rule`. Une désactivation explicite est
stable : la règle ne revient pas à la synchro suivante. L'état s'infère
des fichiers déjà présents en l'absence de manifeste (migration) ; le
premier `asset enable|disable` l'écrit. Les fichiers présents dans
l'instance mais absents du catalogue (règles personnelles) ne sont
**jamais** modifiés.

Les règles propres à un module vivent avec lui
(`modules/<auteur>/<bibliotheque>/rules/`) et sont chargées en même temps que son MCP — par
exemple `modules/zereight/mcp-gitlab/rules/session-gitlab.md` ou
`modules/boilersuit/project-runner/rules/worktrees.md`.

Les règles sont chargées en complément du noyau par le champ
`instructions` du `opencode.jsonc` de chaque instance, entre marqueurs :

```jsonc
{
  "instructions": [
    // BEGIN rules — généré par `boilersuit asset` (ne pas éditer)
    "~/.config/opencode/rules/settings-projet.md",
    // END rules
    // BEGIN module-rules — généré par `boilersuit asset` (ne pas éditer)
    "~/.config/opencode/rules/session-gitlab.md",
    // END module-rules
  ]
}
```

- **Seules les règles actives s'appliquent** : le noyau via
  `boilersuit asset enable|disable <projet> …` (manifeste
  `rules.yaml`, état `(socle ∪ enabled) − disabled`), les règles de
  modules via les modules actifs (`boilersuit asset
  enable|disable`). Les entrées hors régions sont nettoyées à la
  génération : pas de double chargement.
- Les chemins passent par `~/` (résolu depuis `$HOME`, propre à chaque
  instance) : un chemin relatif serait résolu depuis le workspace du
  projet, pas depuis le répertoire de configuration.
- `boilersuit start|restart|sync` resynchronise `AGENTS.md` et les
  règles actives depuis les catalogues, mais ne touche jamais au
  `opencode.jsonc` local de l'instance (hors régions générées) ni à
  `project-settings.yaml`.
- OpenCode recharge automatiquement un fichier d'instructions modifié :
  un changement de synchro s'applique aux sessions en cours sans
  redémarrage.

> **Note historique (issue upstream #51341).** Le champ `instructions`
> fut accepté sans être chargé en session par OpenCode v2 : les règles
> étaient alors **assemblées dans une région générée du `AGENTS.md`** de
> l'instance (`<!-- BEGIN loaded-rules … -->`), par `boilersuit sync`,
> `asset generate` et `asset refresh-rules`. OpenCode chargeant
> maintenant `instructions`, cette région est **retirée** à la
> génération : elle rechargeait les mêmes textes, payés deux fois en
> contexte (constaté en session, nov. 2026). Ne jamais la rétablir.

---

# Modules (fonctionnalités activables)

Chaque MCP, avec tout ce qui l'accompagne, est packagé en **module** : un
répertoire autonome de `modules/`, activé ou non **par projet**. Un
module non activé n'existe pas pour l'instance : ni processus MCP, ni
outil, ni règle.

Le nommage suit l'**amont du MCP** embarqué : un module vit dans
`modules/<auteur>/<bibliotheque>/` (ex. `modules/zereight/mcp-gitlab/`).
Le chemin relatif `auteur/bibliotheque` est le **nom du module** — son
identifiant dans `profiles.yaml`, `asset enable`, les manifestes et les
chemins d'instance — et doit matcher le champ `id:` du `module.yaml`.

```text
modules/
└── zereight/              un répertoire d'auteur par amont
    └── mcp-gitlab/        un module = <auteur>/<bibliotheque>
        ├── module.yaml      métadonnées (id, description, dépendances, prérequis)
        ├── mcp.jsonc        définition(s) du/des serveur(s) MCP
        ├── compose.yaml     fragment Compose (jetons, montages, seccomp…)
        ├── image/install.sh installation dans l'image Docker (optionnel)
        ├── check.sh         vérifications spécifiques du diagnostic (optionnel)
        ├── rules/           règles chargées avec le module
        └── plugin/          plugins OpenCode chargés avec le module (optionnel)
```

Catalogue actuel :

```text
modules/
├── zereight/mcp-gitlab/          image : npm @zereight/mcp-gitlab vérifié au build
├── github/github-mcp-server/     image : binaire officiel vérifié téléchargé au build
├── mareurs/thunderbird-mcp/      sans image (binaire monté depuis l'hôte, optionnel)
├── zedong-peng/imap-draft-mcp/   image : binaire téléchargé et vérifié au build (jamais d'envoi)
├── florianbuetow/imap-mini-mcp/  image : imap-mini-mcp compilé au build (jamais d'envoi)
├── penpot/penpot/                sans image (MCP distant officiel, clé MCP)
├── microsoft/playwright-mcp/     image + fragment X11/seccomp
├── s-lavielle/skill-distiller/   sans image (sidecar image GHCR épinglée, port d'instance)
├── boilersuit/project-runner/    fragment socket + règles worktrees
├── boilersuit/host-runner/       fragment socket + règles d'usage (alias hôtes)
└── zzet/gortex/                  image : binaire vérifié téléchargé au build
```

## Commandes

```sh
./boilersuit asset list [<projet>] --type module       état des modules
./boilersuit asset info <nom> --type module            détail d'un module
./boilersuit asset enable <projet> <nom>… --type module    activation (--cascade : + dépendances)
./boilersuit asset disable <projet> <nom>… --type module   désactivation (--cascade : + dépendants ; --force : y compris un module de socle)
./boilersuit asset generate <projet> --type module     régénération de la config
```

`asset list` présente l'état sous forme de tableau (colonne NOTES).
Pour un module, la note résume ce que son activation implique :

```text
MODULE                          ÉTAT     APRÈS ACTIVATION                  DESCRIPTION
------------------------------  -------  -------------------------------  -----------------------------
zereight/mcp-gitlab             actif    rebuild image, restart, prérequis  Tickets, issues, MR et disc…
zedong-peng/imap-draft-mcp      inactif  rebuild image, restart, prérequis  Emails (lecture, recherche, brou…
florianbuetow/imap-mini-mcp     inactif  rebuild image, restart, prérequis  Emails (lecture, recherche, brouill…
zzet/gortex                     inactif  rebuild image, restart             Graphe de connaissance du d…
mareurs/thunderbird-mcp         inactif  restart, prérequis                 Emails (lecture, recherche…
```

- `rebuild image` : le module s'installe dans l'image (`image/install.sh`)
  — `build` puis `restart` après activation ;
- `restart` : fragment Compose ou nouvelle image — `restart` après
  activation ;
- `prérequis` : variables et fichiers hôte à fournir (détail dans
  `asset info <nom> --type module`).

La colonne DESCRIPTION est tronquée à l'affichage ; `asset info` donne le
détail complet.

L'activation met à jour, dans la copie de l'instance :

- le bloc `mcp` du `opencode.jsonc` (régénéré entre marqueurs), y compris
  les entrées `plugins` des modules qui en portent ;
- les entrées `instructions` des règles du module ;
- la copie des règles dans `modules/<auteur>/<bibliotheque>/rules/` et des plugins dans
  `modules/<auteur>/<bibliotheque>/plugin/` du répertoire de configuration ;
- le manifeste `modules.yaml` (source de vérité de l'activation).

Sémantique `--cascade` (identique pour les quatre familles d'assets,
voir « Dépendances » plus bas) : sans le flag, `enable` refuse si une
dépendance manque et `disable` si un actif dépend encore de ce qu'on
retire — le message indique quoi lancer ; avec le flag, la fermeture est
propagée (descendante pour `enable`, montante pour `disable`, y compris
vers les skills et les règles). Les prérequis déclarés (`requires` dans
`module.yaml`) sont vérifiés à l'activation et par le diagnostic.

**Socle de modules.** Un module marqué `default: true` dans son
`module.yaml` est au **socle** : activé d'office sur toute instance (les
instances existantes l'attrapent à la synchro), et `asset disable` le
**refuse** — y compris « par ricochet » via un `--cascade` — sauf
`--force` explicite. Ce socle porte les modules indispensables au
fonctionnement de boilersuit : `boilersuit/project-runner` (commandes
dans le conteneur applicatif, worktrees, verrou de test) et
`boilersuit/host-runner` (alias de commandes hôtes). Les autres familles gardent leur sémantique
habituelle : leur socle est désactivable explicitement.

## Image et Compose

Un module dont `image/install.sh` existe s'installe dans l'image : après
un changement d'activation, un rebuild est nécessaire.

```sh
./boilersuit build <projet> && ./boilersuit restart <projet>
```

`build` ne construit que les modules actifs (build arg `MODULES`), ce qui
garde l'image minimale et le cache Docker efficace. `compose` n'applique
que les fragments `compose.yaml` des modules actifs
(`docker compose -f compose.yaml -f modules/<auteur>/<bibliotheque>/compose.yaml …`).

## Ajouter un module

Guide complet (anatomie, embarquement du logiciel du MCP, montage
Compose) : [docs/developpeur/modules.md](docs/developpeur/modules.md).

1. Créer `modules/<auteur>/<bibliotheque>/` (s'inspirer d'un module existant) ;
2. Renseigner `module.yaml` (dont `id: <auteur>/<bibliotheque>`) et
   `mcp.jsonc`, et au besoin `compose.yaml`, `image/install.sh`,
   `check.sh`, `rules/`, `plugin/` ;
3. `./boilersuit asset enable <projet> <auteur>/<bibliotheque>`.

## Host-runner : commandes hôtes pré-déclarées

Le module `boilersuit/host-runner` (code : `host-runner/`) donne accès à l'**hôte**
depuis la session — là où `boilersuit/project-runner.run` ne vise que le conteneur
applicatif. Contrainte absolue : l'agent n'exécute **jamais** de ligne de
commande libre sur l'hôte. Il invoque des **alias nommés** par
`host_run(name, project_dir, params, token)`, en ne fournissant que des
valeurs de paramètres — validées (énumération ou regexp ancrée) puis
reconduites telles quelles dans une liste d'arguments exécutée **sans
shell**.

Deux sources d'alias :

- la famille de confiance **`boilersuit.*`** (embarquée, `builtin.py`) :
  lecture (`list`, `validate-context`, `asset list|info`,
  `worktree list|status`) et gestion des worktrees
  (`worktree add|remove|close|prune` + actions à jeton
  `reserve|activate|restore|release|force`). Les commandes de vie de
  l'instance (`start`, `restart`, `sync`, `asset enable|disable`, …) ne
  sont **jamais** exposées : elles restent humaines ;
- les **commandes déclarées** — des données, pas du code : le socle
  livré dans **`host-runner/commands/*.yaml`** (un fichier par
  commande : livraison `git.push`, ouverture de page `web.open`) et les
  fichiers du projet **`host-commands.yaml`** puis
  **`host-commands.d/*.yaml`** (un fichier par commande), édités par
  l'humain. Chaque alias nomme un binaire, sa liste d'arguments avec
  placeholders `{param}`, et ses paramètres autorisés :

```yaml
# host-commands.d/journal-service.yaml — un fichier, une commande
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
    requires_lock: false   # true : jeton du verrou de test exigé
    timeout: 30
```

Les commandes **relais** s'ajoutent de la même façon : `relay: <canal>`
route l'exécution par un canal (`host-runner/relays/<canal>.py` —
`host` : exécution sur l'hôte, `url` : ouverture d'URL). Le socle livré
en vit :

```yaml
# host-runner/commands/git-push.yaml (extrait)
  boilersuit.git.push:
    description: "Publie <branche> vers <remote> sur le dépôt distant du projet."
    relay: host
    argv: ["git", "-C", "{project}", "push", "{remote}", "{branche}"]
    timeout: 300
```

Ajouter = déposer un fichier YAML ; retirer = le supprimer, ou déclarer
le retrait (`commands: {<nom>: {disabled: true}}` — y compris pour une
commande du socle) ; redéfinir = déclarer le même nom. La dernière
définition d'un nom l'emporte (projet après socle,
`host-commands.d/` après `host-commands.yaml`), et les fichiers sont
**relus à chaque appel** : effet immédiat, sans redémarrage. Le préfixe
`boilersuit.` reste réservé au socle — un projet redéfinit ou retire une
commande du socle, il n'en crée pas une nouvelle à ce nom.

Règles du format (validation totale à chaque appel — une source
invalide est refusée en bloc) : `argv` est une liste, un placeholder est
un élément entier (la valeur devient un seul argument) ; chaque paramètre
déclare `enum` ou `pattern` (ancrée), éventuellement `required` /
`default` / `flag: --option` / `internal: true` (rempli par le serveur,
ex. `{project}` — jamais fourni par l'agent) ; sans `relay`, les binaires
doivent exister. Les valeurs hors format sont refusées **avant**
exécution.

Vérification des sources : `./boilersuit hostcheck <projet>` (0 = valide
ou absent, 1 = invalide) — socle et commandes du projet, canaux de
relais compris. Chaque exécution est journalisée (alias, paramètres,
code de sortie) dans `opencode-home/<instance>/host-runner.log`.
Les règles d'usage de l'agent sont dans `modules/boilersuit/host-runner/rules/usage.md`.

En **mode container**, les commandes s'exécutent dans l'image
d'outillage, où `ssh` refuse de démarrer (aucune entrée passwd pour
l'uid) : un push git n'y hérite pas de l'identité SSH de l'utilisateur.
La livraison `git.push` passe donc par le canal `host`, qui relaie son
argv au **démon hôte** (`tools/hostrelayd.sh`, démarré avec la stack
par le lanceur, même patron que le relais d'ouverture d'URL) qui
l'exécute sans shell, sur l'hôte, avec les droits de l'utilisateur. Le
canal (file `opencode-home/host-relay/`, protocole par fichiers
`<id>.req` → `<id>.done` avec la sortie de la commande) est protégé par
un **jeton** (fichier 0600 dans `~/.config/opencode-boilersuit/`, hors
des montages des conteneurs de session) : la validation reste celle du
host-runner en amont, le jeton fait que la file partagée n'est pas une
porte d'exécution ouverte. Le démon est **unique par file** (verrou
kernel `flock`) et **réclame atomiquement** chaque demande avant de la
traiter : une commande n'est jamais exécutée deux fois. Il ne démarre et
ne crée son jeton que sur l'hôte — un démon né dans un conteneur
détiendrait un jeton divergent et refuserait les demandes légitimes.

## Migrer une instance existante

L'état d'activation est **inféré** du bloc `mcp` actuel : `asset list
<projet> --type module` montre les modules réputés actifs. Le premier
`asset enable|disable` écrit le manifeste et bascule la config au format
à marqueurs.

Procédure conseillée, instance par instance :

```sh
cp opencode-home/<id>/.config/opencode/opencode.jsonc ~/opencode.jsonc.bak
./boilersuit asset list <projet> --type module   # vérifier l'inférence
./boilersuit asset disable <projet> …           # au besoin
./boilersuit build <projet>                # si modules avec image
./boilersuit restart <projet>
./boilersuit diagnose <projet>
```

---

# Skills (fonctionnalités activables)

Un skill (procedurale, lisible par l'agent) est packagé en répertoire
autonome de `skills/` (et `entreprise/skills/` pour la couche
entreprise, voir « Sources de contenu »), installé ou non **par
projet**. Un skill non installé n'existe pas pour l'instance.

```text
skills/
├── maj-knowledge/
│   ├── skill.yaml     métadonnées (socle ou non, dépendances modules)
│   └── SKILL.md       procédure (+ fichiers annexes au besoin)
├── sauve-context/
└── mail-synthese-client/
```

La description du skill est lue dans le frontmatter de `SKILL.md` (source
unique) ; `skill.yaml` ne porte que le reste :

```yaml
id: mail-synthese-client
default: false          # true = socle, installé sur toute instance
depends:                # vocabulaire unifié (voir « Dépendances »)
  modules:              # modules MCP nécessaires
    - gitlab
```

## Commandes

```sh
./boilersuit asset list [<projet>] --type skill       état des skills
./boilersuit asset info <nom> --type skill            détail d'un skill
./boilersuit asset enable <projet> <nom>… --type skill    installation (--cascade : + dépendances)
./boilersuit asset disable <projet> <nom>… --type skill   désinstallation (--cascade : + dépendants)
./boilersuit asset generate <projet> --type skill     resynchronisation
```

L'installation copie le répertoire du skill dans `skills/` du répertoire de
configuration de l'instance (là où OpenCode les découvre) ; la
désinstallation le retire. Le manifeste `skills.yaml` de l'instance est la
source de vérité de l'état :

```yaml
enabled:                 # optionnels explicitement activés
  - mail-synthese-client
disabled:                # explicitement retirés (y compris du socle)
  - sauve-context
```

État effectif : `(socle ∪ enabled) − disabled`. Les skills du **socle**
(`default: true`) sont installés d'office sur toute instance ; les
optionnels attendent un `asset enable --type skill`. Une désactivation explicite est
stable : le skill ne revient pas à la synchro suivante.

## Dépendances des skills

Voir « Dépendances (modules, skills, règles) » plus bas : un skill dont
une dépendance n'est pas satisfaite **n'est pas installé**, signalé
« en attente », et s'installe automatiquement une fois la dépendance
satisfaite. Les skills déjà installés ne sont jamais supprimés pour ce
motif ; les répertoires présents dans l'instance mais absents du
catalogue (skills personnels) ne sont **jamais** modifiés.

## Ajouter un skill

1. Créer `skills/<nom>/` avec `SKILL.md` (frontmatter `name` +
   `description`) et `skill.yaml` ;
2. `./boilersuit asset enable <projet> <nom>`.

## Migrer une instance existante

L'état est **inféré** des skills déjà présents dans l'instance (y compris
copiés à la main) **et du socle** : un skill de socle ajouté au catalogue
atterrit à la prochaine synchro, sans intervention. `asset list <projet>
--type skill` montre ce qui est réputé actif. Le premier
`asset enable|disable` écrit le manifeste. Aucun rebuild n'est
nécessaire — ce ne sont que des fichiers :

```sh
./boilersuit asset list <projet> --type skill   # vérifier l'inférence
./boilersuit asset disable <projet> …           # au besoin
./boilersuit restart <projet>
```

---

# Dépendances (modules, skills, règles, fragments de settings)

Les assets enfichables partagent un **vocabulaire et une
sémantique uniques** (`tools/deps/`). Les dépendances se déclarent avec
`depends` :

```yaml
depends:
  modules:    # modules MCP requis
    - gitlab
  skills:     # skills requis (skills et règles seulement)
    - maj-knowledge
  rules:      # règles requises (règles seulement)
    - commits
  contexts:   # fragments de schéma du contexte exploités (tous types)
    - git-base
```

Les dépendances suivent une arborescence de couches — **jamais vers le
haut** :

| Source | Cibles autorisées |
|---|---|
| fragment de contexte | fragment de contexte |
| module | module, fragment de contexte |
| skill | module, skill, fragment de contexte |
| règle | module, skill, règle, fragment de contexte |

Un cycle à l'intérieur d'une couche (skill → skill, règle → règle,
fragment → fragment) est toujours en erreur. Le vocabulaire historique
reste lu pendant la transition (`depends: [a, b]` en liste pour les
modules, `requires.modules` pour les skills) ; `requires` désigne
désormais uniquement les **prérequis environnement** (`env`,
`host_files`, `binaries`) des modules.

**Dépendance consommateur → fragment** : un module, un skill ou une
règle qui exploite une section des settings du projet déclare le fragment
de schéma qui la porte (`depends.settings`) ; l'activer tire le fragment
(et ses propres dépendances de fragments). Deux précautions :

- `depends.settings` signifie « j'exploite cette section **et j'accepte
  ce qu'elle exige** » : ne déclarer un fragment portant des chemins
  `x-required` (ex. `git-base` avec `repository.gitlab.url`) que si le
  asset assume cette exigence. Un lecteur souple (« si renseigné »)
  ne déclare rien — il lira la donnée si un autre consommateur ou
  l'utilisateur a activé le fragment ;
- un fragment désactivé ne casse rien : sa section reste tolérée dans
  `project-settings.yaml`, **non validée**, signalée par un avertissement
  (voir « Contexte projet »).

Sémantique de `enable` / `disable`, identique pour les familles module,
skill et règle :

| Commande | Sans `--cascade` | Avec `--cascade` |
|---|---|---|
| `enable X` | active X seul ; **erreur actionnable** si une dépendance manque | **propage l'activation** : X + sa fermeture de dépendances |
| `disable X` | retire X seul ; **erreur** si un actif dépend encore | **propage la désactivation** : X + ses dépendants voulus |

Les arêtes vers les **fragments de settings** dérogent de ce tableau :
tirées par **dérivation**, elles ne bloquent jamais un `enable` et ne
cascadent jamais — un `disable` de fragment reste possible même avec un
consommateur actif, c'est une **dérogation**, portée par le manifeste.

Si rien ne bloque, la commande agit sur les seuls éléments nommés, flag
ou pas. Une dépendance explicitement désactivée est un blocage normal ;
avec `--cascade`, elle est réactivée (et retirée de `disabled`), signalée
dans le rapport. Les éléments voulus mais bloqués sont « en attente » :
ils s'installent dès que la dépendance est satisfaite, réévalués à chaque
synchro et dès qu'une activation les débloque.

---

# Profils de session

Un **profil** regroupe des assets (modules, skills, règles, fragments
de contexte) chargés **ensemble dans une session** quand l'utilisateur
le choisit en début de session : la session ne porte que le contexte du
travail demandé. Un profil n'est pas un asset ni un nœud du graphe de
dépendances — c'est un ensemble nommé de graines, dont la fermeture
(`tools/deps/`) est tirée automatiquement.

## Profils textuels (`profiles/`)

La source de vérité des profils est le répertoire `profiles/` : un
Markdown par profil, **sans frontmatter**, simple **description du
travail** qu'il porte — prose libre, jamais de liste d'assets. La
convention des textes est dans `profiles/README.md`.

Le catalogue `profiles.yaml` en est **composé** par l'agent — skill
`generer-profils` : il **déduit** la charge du texte (comprendre le
travail, recouper avec les assets disponibles et leurs dépendances,
synthétiser la charge de session la plus juste), **confirme
interactivement** les choix douteux et contrôle la structure. Le
fichier composé ne s'édite jamais à la main — tout changement passe par
un profil textuel, puis une nouvelle composition.

## Catalogue `profiles.yaml`

Le catalogue est un fichier `profiles.yaml` par source (racine du dépôt,
`entreprise/`), généré depuis les profils textuels :

```yaml
profiles:
  developpement:
    description: "Développement courant : commits, pilotage, fenêtres de travail."
    includes:
      modules:
        - project-runner
      skills:
        - demarrer-session-developpement
      rules:
        - commits
```

- `description` : courte, affichée dans la question d'ouverture ;
- `default : true` : socle (profil toujours disponible) ;
- `includes` : assets du profil (listes en forme bloc).
  Les dépendances transitives de ces assets sont tirées
  automatiquement ; un asset listé absent des catalogues est
  signalé « inconnu ».

Le catalogue en ligne compte les profils `minimal` (socle),
`preparation-projet`, `developpement`, `accessibilite`, `gestion-projet`,
`revue` et `gestion-agent`, tous décrits dans `profiles/` ;
`boilersuit profile list` donne, pour chacun, sa charge détaillée.

## Disponibilité par projet

Sans manifeste, **tous les profils sont disponibles** (comme les
fragments de settings). Le premier `profile enable|disable` écrit le
manifeste `<config-dir>/profiles.yaml` (état `(socle ∪ enabled) −
disabled`).

## Commandes

```
./boilersuit profile list [<projet>]          état des profils
./boilersuit profile info <nom>               ce que le profil charge
./boilersuit profile enable <projet> <nom>…   rend des profils disponibles
./boilersuit profile disable <projet> <nom>…  retire des profils
./boilersuit profile generate <projet>        installe le plugin, génère ses données
```

`profile info` détaille la fermeture du profil (« tire aussi »), et
signale les assets inconnus, « en attente » (dépendance manquante) et
les modules non actifs dans le projet.

## Installation

Le plugin `profiles` vit dans `plugins/` du dépôt (plugin **cœur**,
installé sur toute instance, sans activation) :

```
./boilersuit profile generate <projet>
```

`profile generate` — et la synchronisation (`sync`, `start`,
`restart`) — fait deux choses :

1. copie les **plugins cœur** de `plugins/` vers `<config-dir>/plugins/`
   (copie propre de chacun, `profiles` compris) et les inscrit dans le
   tableau `plugins` du `opencode.jsonc` (région générée, avec les
   plugins de modules) ;
2. précalcule `<config-dir>/plugins/profiles/data.json` : descriptions,
   fermetures de dépendances, assets « en attente », table des serveurs
   MCP par module (base du masquage), disponibilité des profils —
   rafraîchie par `profile enable|disable` — règles `bundle` déjà
   livrées par `instructions` et guides MCP condensés (convention
   `guide-mcp.md`, clé `guidance`).

Le plugin installé ne dépend ni du checkout opencode-boilersuit ni de la
CLI : il lit le contenu dans les copies d'instance déjà maintenues
(`rules/`, `skills/`, `modules/<auteur>/<bibliotheque>/rules/`). Sûr en mode container.

## En session

Avec le plugin installé, la règle `profils-session` (socle) demande le
profil au début de la session, puis `profile_activate` le
charge : le contenu des assets devient des **entrées d'instructions
par session** (règles et règles de modules : leur texte, embarqué dans
la charge du plugin ; skills : **chargement paresseux** — installé dans
l'instance, le corps n'est pas injecté, sa description étant au
catalogue `available_skills` et l'outil `skill` chargeant son corps à
l'invocation ; seul un skill absent de l'instance voit son corps
injecté, en repli ; fragments : rien à charger). Changer de profil
remplace les entrées du précédent — les suppressions sont annoncées par
OpenCode.

La question d'ouverture est doublée d'un **rappel synthétique** injecté
au premier prompt par le plugin (patron du plugin `session-status-to-title`) :
une règle seule a été sautée en session réelle, le rappel la fait
appliquer. Une seule fois par session, et jamais si un profil a déjà
été **choisi par l'utilisateur**.

Le premier profil socle (`default: true`) — **`minimal`**, aucun module,
règle `perimetre-projet` — est **activé silencieusement** à l'ouverture,
tant que l'utilisateur n'a pas choisi : le masquage des modules
s'applique dès le premier tour, et « pas de profil » conserve ce profil
minimal. Il ne dispense pas de la question d'ouverture.

Le profil pilote aussi le **masquage**, par deux mécanismes complémentaires :
des **règles de permissions par session** (posées à l'activation — les
serveurs MCP des modules absents du profil n'ont ni outils, ni
présentation, ni resources dans la session ; leurs outils sont invisibles
jusque dans l'annuaire `search`, et **Code Mode est conservé** pour les
modules du profil), et un masquage par requête en garde-fou (catalogue,
carte d'outils, hook de permissions). Un module qui porte un
**`guide-mcp.md`** à sa racine fait en plus **remplacer** le texte de
présentation de son serveur par ce contenu — un fichier réduit à du
frontmatter la **supprimant**. Une définition MCP ne porte **jamais** de
règles de session : les règles vivent dans `rules/` du module (ex.
`rules/guide-mcp.md`, `rules/session-github.md`) et ne sont chargées
qu'avec le profil ; le détail part dans un skill chargé à la demande
(ex. `github-requetage`). **Limites** : le serveur reste connecté au
niveau instance (la vue `/mcps` le montre), et les outils apportés par
les plugins (ex. `set_session_title`) ne sont pas rattachés à un
module — ils restent visibles.

> **Bundle et profils.** Les règles marquées `bundle: true` (ouverture :
> `profils-session`, `settings-projet`) sont livrées par le champ
> `instructions` du `opencode.jsonc` — seul canal de chargement (la
> région `loaded-rules` du `AGENTS.md` est retirée à la génération,
> double injection) — et le plugin les saute à l'injection des profils :
> jamais deux fois le même texte. Une règle qui n'est ni `bundle: true`
> ni portée par un profil n'est chargée nulle part — `profile generate`
> le signale. Choisir « pas de profil » laisse la session sur le seul
> socle.

---

# Identification des instances

Le script calcule un hash court à partir du chemin absolu du projet.

Par exemple :

```text
/home/slavielle/workspace/refonte-stgs
```

devient :

```text
refonte-stgs-985d7c
```

Ce nom est utilisé pour :

* le répertoire `HOME` OpenCode ;
* le nom du projet Docker Compose.

Cela permet notamment d'éviter les collisions lorsque deux projets ont le même nom mais se trouvent dans des répertoires différents.

---

# Ports

Chaque instance OpenCode possède son propre port.

Le port de base est :

```text
4096
```

Si ce port est déjà utilisé, le script recherche automatiquement le prochain port disponible.

Les réservations sont conservées dans :

```text
opencode-home/.ports
```

Exemple :

```text
/home/slavielle/workspace/refonte-stgs 4101
/home/slavielle/workspace/selectour 4755
```

Le fichier `.ports` est local et ne doit pas être versionné.

Une instance conserve sa réservation de port lorsqu'elle est arrêtée.

Le port est libéré uniquement lorsque l'instance est supprimée avec :

```bash
./boilersuit forget /chemin/du/projet
```

---

# `.env`

Le fichier `.env` est généré automatiquement par `boilersuit`.

Il contient notamment :

```text
UID=1000
GID=1000
OPENCODE_PROJECT=/home/slavielle/workspace/mon-projet
OPENCODE_PORT=4096
OPENCODE_HOME=/home/slavielle/opencode-boilersuit/opencode-home/mon-projet-xxxxxx
```

Le fichier `.env` est utilisé comme configuration temporaire pour les commandes Docker Compose.

Il est réécrit à chaque invocation du script avec le projet courant.

Il ne doit jamais être versionné dans Git.

---

# Dockerfile

L'image OpenCode est construite localement à partir de Debian Bookworm Slim.

Cette approche est utilisée car le binaire Linux du Thunderbird MCP (module
optionnel) nécessite un environnement compatible **glibc**.

Le Dockerfile installe OpenCode Server 2.3.2 via le binaire du paquet npm versionné `@opencode/cli-linux-x64` :

```dockerfile
FROM debian:bookworm-slim

ARG OPENCODE_VERSION=2.3.2

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
       ca-certificates \
       curl \
       git \
       bash \
       openssh-client \
    && curl -fsSL https://deb.nodesource.com/setup_20.x | bash - \
    && apt-get install -y --no-install-recommends \
       nodejs \
    && rm -rf /var/lib/apt/lists/*

RUN curl -fsSL \
      "https://registry.npmjs.org/@opencode/cli-linux-x64/-/cli-linux-x64-${OPENCODE_VERSION}.tgz" \
      -o /tmp/opencode-cli.tgz \
    && mkdir -p /tmp/opencode-cli \
    && tar -xzf /tmp/opencode-cli.tgz -C /tmp/opencode-cli \
    && install -m 0755 /tmp/opencode-cli/package/bin/opencode /usr/local/bin/opencode \
    && rm -rf /tmp/opencode-cli /tmp/opencode-cli.tgz \
    && opencode --version

USER 1000:1000

WORKDIR /workspace

CMD ["opencode", "serve", "--hostname", "0.0.0.0", "--port", "4096"]
```

Les étapes propres aux modules (MCP, navigateurs…) ne sont plus dans le
Dockerfile : le build arg `MODULES` sélectionne les `image/install.sh`
des modules actifs, exécutés après le cœur. `boilersuit build` ne passe
que les modules actifs ; lancé à la main, le build garde un défaut
historique (`gitlab mail-mini mail-imap playwright project-runner`).
Voir [Modules](#modules-fonctionnalités-activables).

Le port et le projet réellement utilisés sont fournis par `compose.yaml` et `boilersuit`.

---

# Compose

Le fichier `compose.yaml` définit une instance OpenCode générique (cœur).

Les paramètres spécifiques au projet sont injectés par `.env`. Les parties
propres aux modules (jeton GitLab, clé Penpot, identifiants IMAP,
montages Thunderbird, X11/seccomp Playwright, socket du runner) vivent dans
`modules/<auteur>/<bibliotheque>/compose.yaml` et
sont fusionnées automatiquement selon les modules actifs de l'instance.

Principaux éléments :

```yaml
services:
  opencode:
    build:
      context: .
      dockerfile: Dockerfile

    user: "${UID}:${GID}"

    environment:
      HOME: /tmp/opencode-home

    network_mode: host

    command:
      - opencode
      - serve
      - --hostname
      - 0.0.0.0
      - --port
      - "${OPENCODE_PORT}"
```

Le projet courant est monté à son emplacement d'origine :

```yaml
- ${OPENCODE_PROJECT}:${OPENCODE_PROJECT}
```

Le `HOME` propre à l'instance est monté sous :

```text
/tmp/opencode-home
```

Le répertoire utilisé sur l'hôte est déterminé par :

```text
OPENCODE_HOME
```

Les skills ne sont pas montés : les skills actifs du projet sont **copiés**
dans le `HOME` de l'instance par `boilersuit asset enable|disable`
(voir [Skills](#skills-fonctionnalités-activables)). OpenCode les découvre
dans le répertoire `skills/` de sa configuration.

Le binaire `imap-draft-mcp` (module `zedong-peng/imap-draft-mcp`) est installé dans l'image au
build par `modules/zedong-peng/imap-draft-mcp/image/install.sh` (téléchargement vérifié par
SHA256 épinglé). Ses identifiants IMAP sont fournis par un fichier
`env_file` non versionné :

```text
${HOME}/.config/opencode/zedong-peng.imap-mcp.env
```

Le Thunderbird MCP (module optionnel) monte en lecture seule son binaire et
son fichier d'authentification :

```text
${HOME}/thunderbird-mcp:/opt/thunderbird-mcp:ro
${HOME}/.thunderbird-mcp-auth:/tmp/opencode-home/.thunderbird-mcp-auth:ro
```

Le conteneur utilise :

```yaml
security_opt:
  - no-new-privileges:true
```

---

# MCP florianbuetow/imap-mini-mcp

Le serveur `mailmini` est la voie par défaut pour les emails : recherche,
lecture (pièces jointes téléchargeables), organisation (dossiers, labels,
étoiles) et brouillons. Il ne sait **ni envoyer ni supprimer** — l'envoi
reste humain, depuis le client mail de l'utilisateur.

Il est fourni par le module `florianbuetow/imap-mini-mcp` (`modules/florianbuetow/imap-mini-mcp/`) via
[`imap-mini-mcp`](https://github.com/florianbuetow/imap-mini-mcp)
(licence MIT) : installé et compilé dans l'image au build par
`image/install.sh` du module (commit épinglé — le SHA sert d'empreinte
d'intégrité). Voir [Modules](#modules-fonctionnalités-activables) pour
l'activation.

Le binaire est installé dans l'image sous :

```text
/opt/mailmini/dist/index.js
```

Les identifiants IMAP sont fournis par le fichier d'environnement :

```text
~/.config/opencode/florianbuetow.mailmini-mcp.env
```

(`IMAP_HOST`, `IMAP_USER`, `IMAP_PASS` — mot de passe d'application de
préférence). Ce fichier contient un secret et ne doit jamais être
versionné. Ne jamais afficher son contenu avec `cat` ou une commande
équivalente.

Procédure détaillée : [modules/florianbuetow/imap-mini-mcp/README.md](modules/florianbuetow/imap-mini-mcp/README.md).

---

# MCP zedong-peng/imap-draft-mcp (en retest)

> Conservé en l'état pour retest après la montée de version d'OpenCode :
> les appels d'outils échouent après le premier appel, l'erreur réelle
> étant avalée (bugs amont opencode #60102 et #63555). La voie par défaut
> est le MCP `florianbuetow/imap-mini-mcp` (voir ci-dessus).

Le serveur `mail-imap` donne accès à la boîte mail : recherche, lecture et
préparation de brouillons. Il ne sait **ni envoyer ni supprimer** — le
binaire ne contient aucun code SMTP : l'envoi reste humain, depuis le
client mail de l'utilisateur.

Il est fourni par le module `zedong-peng/imap-draft-mcp` (`modules/zedong-peng/imap-draft-mcp/`) via le
binaire [`imap-draft-mcp`](https://github.com/zedong-peng/imap-draft-mcp)
(licence MIT) : téléchargé et vérifié (SHA256 épinglé) dans l'image au
build par `image/install.sh` du module. Voir
[Modules](#modules-fonctionnalités-activables) pour l'activation.

Architecture :

```text
OpenCode
   │
   │ stdio
   ▼
imap-draft-mcp (dans l'image)
   │
   │ IMAP :993
   ▼
Serveur IMAP du fournisseur
```

Le binaire est installé dans l'image sous :

```text
/usr/local/bin/imap-draft-mcp
```

La version et l'empreinte SHA256 sont épinglées dans
`modules/zedong-peng/imap-draft-mcp/image/install.sh` : une mise à jour s'y fait en une
ligne, puis `build` — tout est tracé dans Git.

Les identifiants IMAP sont fournis par le fichier d'environnement :

```text
~/.config/opencode/zedong-peng.imap-mcp.env
```

contenant la variable `EMAIL_CREDENTIALS`
(`adresse:mot-de-passe[:hôte-imap[:port]]`, mot de passe d'application de
préférence). Ce fichier contient un secret et ne doit jamais être
versionné. Ne jamais afficher son contenu avec `cat` ou une commande
équivalente.

Procédure détaillée : [modules/zedong-peng/imap-draft-mcp/README.md](modules/zedong-peng/imap-draft-mcp/README.md).

---

# Thunderbird MCP (optionnel)

Le Thunderbird MCP permet à OpenCode d'accéder à Thunderbird via un serveur MCP local.

Il est fourni par le module `mareurs/thunderbird-mcp` (`modules/mareurs/thunderbird-mcp/`) : le
binaire et l'authentification vivent sur l'hôte et sont montés par le
fragment Compose du module. Voir
[Modules](#modules-fonctionnalités-activables) pour l'activation.

Architecture :

```text
OpenCode
   │
   │ stdio
   ▼
thunderbird-mcp-linux-x86_64
   │
   │ HTTP :45678
   ▼
Extension Thunderbird MCP
   │
   ▼
Thunderbird
```

Le binaire est installé sur l'hôte :

```text
~/thunderbird-mcp/thunderbird-mcp-linux-x86_64
```

Il est monté dans le conteneur sous :

```text
/opt/thunderbird-mcp/thunderbird-mcp-linux-x86_64
```

Le fichier d'authentification est situé sur l'hôte :

```text
~/.thunderbird-mcp-auth
```

Il est monté dans le conteneur sous :

```text
/tmp/opencode-home/.thunderbird-mcp-auth
```

Le fichier contient un secret d'authentification et ne doit jamais être versionné.

Ne jamais afficher son contenu avec `cat` ou une commande équivalente.

---

# Installation Thunderbird MCP (optionnel)

L'extension MCP Server doit être installée et active dans Thunderbird.

Source : [`mareurs/thunderbird-mcp`](https://github.com/mareurs/thunderbird-mcp)
(licence MIT) — la [release v0.1.1](https://github.com/mareurs/thunderbird-mcp/releases/tag/v0.1.1)
contient `mcp-server.xpi` (extension) et `thunderbird-mcp-linux-x86_64`
(binaire). Procédure détaillée : [modules/mareurs/thunderbird-mcp/README.md](modules/mareurs/thunderbird-mcp/README.md).

Le binaire doit être disponible :

```bash
ls -l ~/thunderbird-mcp/thunderbird-mcp-linux-x86_64
```

Le fichier d'authentification doit également exister :

```bash
ls -l ~/.thunderbird-mcp-auth
```

Ne pas afficher le contenu du fichier d'authentification.

---

# Gestion des projets

La commande `./boilersuit` est l'interface principale pour gérer
les instances OpenCode. L'ancien script bash `./opencode-project` a été
supprimé (voir [« Commande `boilersuit` »](#commande-boilersuit)).

La syntaxe générale est :

```bash
./boilersuit <commande> <projet>
```

Le projet est obligatoire : un chemin de répertoire complet, ou un
alias enregistré (voir [« Alias de projets »](#alias-de-projets)).

Commandes disponibles :

```text
start
stop
restart
status
diagnose
forget
```

---

# Alias de projets

Les commandes qui prennent un `<projet>` (et un `<repo>` pour les
worktrees) acceptent un **alias** en plus d'un chemin complet : plus
besoin de retaper `/home/…/selectour` à chaque fois.

Le registre est `opencode-home/aliases.yaml` — état local du checkout,
hors versionné, comme `.env.d/` — un simple mapping `nom: chemin` :

```bash
./boilersuit alias add stgs /home/slavielle/workspace/selectour
./boilersuit alias list
./boilersuit alias remove stgs
```

Puis partout où un chemin était attendu :

```bash
./boilersuit validate-settings stgs
./boilersuit worktree add stgs v2/1234-fix-login
```

Règles de résolution (`tools/instance/aliases.py`) :

* **Un vrai répertoire gagne toujours sur un alias** : un chemin existant
  n'est jamais remplacé par une substitution surprise.
* La cible d'un alias doit exister au moment de son ajout (`alias add`
  refuse un chemin inexistant — une faute de frappe se verrait trop tard).
  Si la cible disparaît ensuite, la résolution le signale.
* Un alias inconnu ne devine pas : l'erreur liste les alias enregistrés.
* Noms simples : lettres, chiffres, `. _ -` (pas de `/`, pas de `-`
  initial qui ressemblerait à une option).

Le registre est réécrit intégralement par `alias add` / `alias remove` :
un commentaire ajouté à la main n'y survit pas.

---

# Commande `boilersuit`

## En bref

La commande à utiliser est **`./boilersuit`** (implémentation
Python, `tools/`, ex-`opencode-project-py`). L'ancien script bash
`./opencode-project`, déprécié, a été **supprimé** (il partageait les
mêmes fichiers d'état). Les commandes d'assets (règles, skills,
modules, fragments) vivent dans la famille `asset`.

## En détail

**Code.** Le code vit dans `tools/`,
découpé en domaines : `common` (noyau partagé), `instance` (identité,
`.env.d/`, ports, HOME), `compose` (unique frontière Docker), `runner`
(runner MCP et diagnostics), `worktrees`, `deps` (système de
dépendances entre assets), `cli` (commandes). Le moteur commun est
`assets/` ; les familles gardent leurs adaptateurs (`rule_config`,
`skill_config`, `module_config`, `settings_config`), le validateur reste
dans `project_settings`.

**Tests.** `python3 -m unittest discover -s tools -p 'test_*.py'`
(bibliothèque standard, aucun outillage supplémentaire).

**À savoir.**

* Un projet doit être géré par **un seul checkout du template à la fois** :
  l'état (`.env.d/`, `opencode-home/`) est propre à chaque checkout, alors
  que le conteneur Docker est identifié par le seul chemin du projet. En
  cas de mélange, `start` avertit que le conteneur en marche ne correspond
  pas à l'instance courante.
* L'ancien mode `host` exige l'environnement Python propre de son
  runner MCP à chaque checkout ([INSTALL-dev.md](INSTALL-dev.md)) ; le
  mode nominal (container) s'en passe.

**Transition terminée.** L'ancien script bash `./opencode-project` a été
supprimé ; `./boilersuit` est le lanceur de l'implémentation Python
(`tools/`).

---

# Démarrer un projet

```bash
./boilersuit start /home/slavielle/workspace/refonte-stgs
```

Le script :

1. vérifie que le projet existe ;
2. détermine son port ;
3. détermine son `HOME` isolé ;
4. génère `.env` ;
5. initialise la configuration OpenCode si nécessaire ;
6. démarre le conteneur ;
7. attend que le serveur OpenCode soit disponible ;
8. vérifie le MCP GitLab.

Si le MCP GitLab n'est pas connecté, le script affiche l'état du MCP et
les instructions de vérification du jeton d'accès, sans interrompre le
démarrage : OpenCode reste utilisable sans le MCP GitLab.

Aucune authentification interactive n'est lancée automatiquement.

Le conteneur applicatif (`app`) du projet est le mode nominal : s'il n'est
pas lancé, `start` le signale et demande s'il faut continuer quand même
(réponse par défaut : oui). Le démarrage n'est jamais bloqué — le poste
fonctionne alors en mode dégradé (git, fichiers, verrou d'essai), sans
exécution dans `app`. Hors terminal interactif, l'avertissement est
affiché sans question.

Par convention, le conteneur applicatif est le **service Compose `app`** de
la stack du projet, et les commandes s'y exécutent avec l'utilisateur
`app`. Un projet dont la stack nomme autrement son service (ou son
utilisateur d'exécution) le déclare dans ses settings, sans toucher à son
Compose :

```yaml
app_container:
  service: "skill-distiller"   # défaut : app
  user: "1000"                 # défaut : app (nom ou UID)
```

Les valeurs sont propagées vers les runners par `.env.d/<id>.env` (clés
`APP_SERVICE` / `APP_USER`, réécrites à chaque commande CLI) : détection
(`docker compose ps`), exécution (`docker exec -u`), affichages `status` /
`diagnose` et message de mode dégradé suivent alors le service déclaré.

Avant d'agir, `start` et `restart` signalent les **dépendances d'assets
non satisfaites** de l'instance (skills, modules ou règles « en
attente » — voir `asset check`) :

```
[WARN] 2 dépendances ne sont pas satisfaites : 2 assets en attente seront absents de l'instance.
Que faire ? [c]ontinuer / [i]nterrompre / [d]étails
```

`détails` liste les assets concernés et ce qui leur manque, puis repose
la question. Sans terminal interactif (script, CI, sous-agent),
l'avertissement s'affiche et la commande continue.

---

# Plusieurs projets simultanément

Plusieurs projets peuvent être démarrés simultanément.

Par exemple :

```bash
./boilersuit start /home/slavielle/workspace/refonte-stgs
```

puis :

```bash
./boilersuit start /home/slavielle/workspace/selectour
```

Chaque instance possède :

* son propre conteneur ;
* son propre nom Compose ;
* son propre port ;
* son propre `HOME` ;
* son propre état de connexion MCP.

Exemple :

```text
refonte-stgs
    port 4101
    HOME opencode-home/refonte-stgs-985d7c

selectour
    port 4755
    HOME opencode-home/selectour-837b6c
```

Le jeton d'accès GitLab est partagé entre les projets : il est lu dans le
fichier hôte `~/.config/opencode/zereight.gitlab-mcp.env`, commun à toutes les instances.

---

# Arrêter un projet

```bash
./boilersuit stop /home/slavielle/workspace/refonte-stgs
```

La commande arrête le conteneur avec :

```text
docker compose stop
```

L'instance n'est pas supprimée.

Sont conservés :

* le HOME OpenCode ;
* les sessions et données OpenCode ;
* la configuration ;
* la réservation du port ;
* le projet Compose.

Le projet peut donc être redémarré ultérieurement avec :

```bash
./boilersuit start /home/slavielle/workspace/refonte-stgs
```

---

# Redémarrer un projet

```bash
./boilersuit restart /home/slavielle/workspace/refonte-stgs
```

La commande redémarre le conteneur puis vérifie :

* le serveur OpenCode ;
* le MCP GitLab ;
* la connexion MCP.

Le même contrôle des dépendances d'assets non satisfaites que `start`
s'applique avant le redémarrage (continuer / interrompre / détails).

---

# Vérifier l'état

```bash
./boilersuit status /home/slavielle/workspace/refonte-stgs
```

La commande affiche :

* le projet ;
* l'état du conteneur applicatif (`app`) du projet ;
* le conteneur ;
* son état ;
* l'état du serveur ;
* l'état des MCP.

Exemple :

```text
========================================
          opencode-boilersuit
========================================

Projet : /home/slavielle/workspace/refonte-stgs

[OK] Conteneur applicatif (app) : EN MARCHE (3f9a2c1b7d4e)
[OK] Conteneur : EN MARCHE
[OK] Serveur : ACTIF

========================================
                 MCP
========================================

✓ gitlab          connected
✓ mailmini        connected
```

---

# Diagnostic

La commande `diagnose` permet de vérifier l'état d'une instance sans modifier sa configuration.

```bash
./boilersuit diagnose /home/slavielle/workspace/refonte-stgs
```

Elle vérifie notamment :

* Docker ;
* le conteneur ;
* le conteneur applicatif (`app`) du projet ;
* le serveur OpenCode ;
* le `HOME` OpenCode ;
* la présence du fichier de jeton GitLab ;
* l'injection du jeton dans le conteneur ;
* la connexion MCP GitLab ;
* la présence des identifiants IMAP et la connexion au MCP florianbuetow/imap-mini-mcp.

Le conteneur applicatif arrêté est un simple avertissement (mode dégradé :
le reste est utilisable), jamais un problème bloquant.

Cette commande est recommandée en premier en cas de problème.

---

# Oublier une instance

La commande `forget` supprime complètement **l'instance OpenCode**, sans supprimer le projet source.

```bash
./boilersuit forget /home/slavielle/workspace/refonte-stgs
```

Une confirmation explicite est demandée avant suppression.

La commande supprime :

* le conteneur Docker ;
* le projet Compose associé ;
* le `HOME` OpenCode de l'instance ;
* la réservation du port.

Elle ne supprime **jamais** :

```text
/home/slavielle/workspace/refonte-stgs
```

Le projet source reste donc intact.

Après `forget`, un nouveau :

```bash
./boilersuit start /home/slavielle/workspace/refonte-stgs
```

recréera une nouvelle instance OpenCode.

Le jeton d'accès GitLab étant stocké sur l'hôte, aucune nouvelle
authentification ne sera nécessaire.

---

# Cycle de vie

Les commandes ont les rôles suivants :

```text
start
  │
  ├── crée l'instance si nécessaire
  └── démarre OpenCode

stop
  │
  └── arrête l'instance sans supprimer son état

restart
  │
  └── redémarre l'instance

status
  │
  └── affiche son état

diagnose
  │
  └── vérifie son état détaillé

forget
  │
  └── supprime complètement l'instance
```

La distinction importante est :

```text
stop   = temporaire
forget = destructif pour l'instance
```

`forget` ne supprime jamais le projet source.

---

# Worktrees et essais verrouillés

Chaque projet est travaillé en parallèle par plusieurs sessions OpenCode
via des worktrees git — une session = un worktree = une feature — sans
jamais toucher à la stack Docker du projet applicatif. Toute session qui
modifie du code travaille dans son worktree ; la branche de travail reste
libre et propre pour les autres sessions, seul le verrou d'essai permet d'y
rapatrier le code d'un worktree :

```text
<projet>                        branche de travail (clone git principal)
<projet>/.worktrees/<feature>     worktree git (branche <feature>)
<projet>/.worktrees/.webtest.lock verrou d'essai (owner, jeton, horodatage)
<projet>/.worktrees/.webroot-backup
                                  sauvegarde du point d'entrée pendant un essai
```

`.worktrees/` est exclu du suivi git via `.git/info/exclude` (local, aucun
commit). La stack applicative (compose, Dockerfile, config) n'est jamais
modifiée : seul le code de la feature est basculé dans la branche de
travail pendant la fenêtre.

Règle simple : **tu as le verrou, ton code est dans la branche de travail ;
tu n'as pas le verrou, tu travailles dans ton worktree.** Le lieu de
travail par défaut de la session est **le worktree de son lot** ; la
branche de travail (souvent `main`) est sa base, pas un lieu de travail —
sauf deux exceptions, déclarées et motivées : le **merge de livraison**
(non couvert par le verrou) et la **demande explicite de l'utilisateur**.
L'agent ne propose jamais spontanément une exception.

## Vocabulaire

- **Branche de travail** : le clone git principal du projet (`<projet>`) et
  la branche qui y est extraite (souvent `main`) — ce que l'IDE ouvre, ce
  que la stack sert, ce sur quoi s'exécutent les tests. Les commandes
  webtest l'appellent « répertoire principal ».
- **Lot de travail** : ce qu'un worktree porte — une feature ou un
  ensemble de changements livrés ensemble (une branche, un push). Un
  worktree vit le temps de son lot.
- **Worktree de feature** : `<projet>/.worktrees/<répertoire>`, copie git
  parallèle où une session édite et committe son lot. Une session
  enchaîne les worktrees au fil de ses lots ; plusieurs sessions
  travaillent en parallèle, chacune dans son worktree.
- **Verrou d'essai** : `<projet>/.worktrees/.webtest.lock`, arbitre des
  essais concurrents (un seul à la fois) : propriétaire, jeton, horodatage.
- **Fenêtre** : période où un worktree est rapatrié dans la branche de
  travail, sous verrou — voir le modèle ci-dessous.

La terminologie est volontairement souple : d'autres formulations
(« récupérer le worktree », « remonter le code »…) renvoient aux mêmes
intentions. En cas de doute sur ce qui est demandé, l'agent demande
confirmation plutôt que d'interpréter.

## Modèle : trois états

1. **Worktree libre** — chacun travaille dans son worktree ; la branche de
   travail reste libre et propre pour les autres sessions.
2. **Fenêtre (sous verrou)** — « rapatrier le worktree dans la branche de
   travail » est un **échange de places** : le contenu du worktree (commits
   et fichiers modifiés) descend dans la branche de travail, la branche de
   la feature s'y trouve extraite, et le worktree physique est supprimé
   (une branche n'est extraite qu'à un seul endroit). La branche de travail
   devient le lieu de travail : édition, commits sur la branche de la
   feature, tests navigateur, visibilité IDE. Les autres worktrees
   attendent la libération.
3. **Libération** — les fichiers non commités remontent dans un worktree
   recréé sur la branche de la feature, puis la branche de travail reprend
   **l'état enregistré à l'ouverture de la fenêtre** (branche + SHA).

**Cycle de vie** : un worktree naît pour un lot de travail et ne lui
survit pas — création (`worktree add`), travail (libre ou en fenêtre),
puis **livraison** : le push de la branche clôt le lot (le commit seul ne
suffit pas — fixup, amend et retours de revue ne sont pas des fins de
travail), et le worktree est supprimé dès qu'il est strictement propre.
Un fichier non tracké ou ignoré (`vendor`, `core`, `settings`, `.env`…)
empêche la suppression automatique, qui est alors refusée : nettoyage
manuel via `worktree remove`. Le lot suivant démarre dans un nouveau
worktree. La suppression est balayée de façon opportuniste (`worktree
close`, `worktree prune`, et après `worktree add` / `worktree release`) ;
`worktree list` et `worktree status` signalent les lots livrés sans les
supprimer. Voir `modules/boilersuit/project-runner/rules/worktrees.md` pour les
garde-fous.

## Branche de travail : déclaration et contrôle

La branche de travail ne se devine pas : elle se déclare.

- **Déclaration** — `project-settings.yaml` porte la branche de travail
  usuelle (`conventions.default_branch`) et les branches principales avec
  leur contexte d'utilisation (`conventions.main_branches` : un nom et un
  descriptif par branche).
- **Au démarrage de session** :
  1. vérifier que la branche de travail est **propre** (aucune
     modification) ;
  2. sinon, signaler que la branche de travail actuelle n'est pas propre et
     qu'elle doit l'être, puis proposer de nettoyer (stash / commit /
     abandon des modifications) et de rechercher les sessions ayant produit
     les fichiers concernés (leur provenance éclaire le choix) ;
  3. proposer le choix de la branche de travail : la branche courante
     (proposée uniquement si elle est propre), les branches principales du
     dépôt (liste déclarée, complétée par les branches récentes détectées,
     avec leur descriptif), ou un champ libre pour repartir d'un tag ou
     d'un commit précis.
- **Confirmation** — au premier moment qui engage (réserve du verrou,
  rapatriement, première modification de code), confirmer la branche retenue
  (branche + SHA + propreté) avant de continuer.
- **Lieu de travail** — la branche de travail est la base des worktrees,
  pas un lieu de travail : le travail de la session se fait dans le
  worktree créé pour le lot ; les exceptions (livraison, demande
  explicite de l'utilisateur) se déclarent, motivées — voir
  `modules/boilersuit/project-runner/rules/worktrees.md`.
- Un tag ou un commit comme branche de travail sert de base aux worktrees
  (`worktree add --base <ref>`) ; la libération y retourne en HEAD détaché.
- **Changer de branche de travail en cours de session = fermer la fenêtre
  et en rouvrir une autre** : la restauration doit rester non ambiguë.

## Mécanisme actuel (transition)

En attendant l'outillage complet du swap (fichiers non commités, worktree
supprimé puis recréé), `webtest` implémente une variante plus restrictive :
seul le **code commité** du worktree est rapporté dans la branche de
travail, et le worktree reste en place. Deux modes, sélectionnés par
`mode=` dans `opencode-home/<id>/worktree.conf` :

- **`checkout` (défaut)** : `git checkout --detach <sha du worktree>` dans
  la branche de travail ; `restore` revient à la branche/SHA d'origine. Le
  contenu non tracké (core, vendor, settings…) reste en place — adapté aux
  docroots mixtes comme STGS où `public/` est en partie hors git. **Seul
  le code commité du worktree est testé** : committez avant `activate`.
- **`symlink`** : le point d'entrée (`public/` par défaut) est renommé en
  `.worktrees/.webroot-backup/` et remplacé par un lien vers le worktree.
  Nécessite un docroot complet dans le worktree.

Créez les worktrees **côté hôte** (`worktree add` ou `git worktree add`
depuis une session) : créés depuis le conteneur `app`, leur `gitdir` est
invalide côté hôte (`/var/www/...` au lieu du chemin hôte).

## Commandes

```text
worktree add <repo> <branche> [répertoire] [--base <réf>]
                                crée <repo>/.worktrees/<répertoire> sur la
                                branche (défaut : répertoire = branche avec
                                '/' → '-', ex. v2/1234-fix-login →
                                .worktrees/v2-1234-fix-login). --base <réf>
                                fixe le point de départ de la nouvelle branche
                                (main-v2, origin/main, un SHA…) ; sinon HEAD
                                courant du dépôt principal
worktree list <repo>            liste les worktrees et l'état du verrou
                                (et signale les lots livrés, sans rien
                                supprimer)
worktree remove <repo> <nom>    supprime un worktree (refusé si essai en cours)
worktree close <repo> <nom>     supprime un worktree de lot livré
                                (branche poussée, arbre strictement propre)
worktree prune <repo>           balaye les worktrees de lots livrés

worktree reserve <repo> --owner <session>
                                prend le verrou, retourne un jeton
worktree activate <repo> <nom> --token <jeton>
                                le code commité du worktree <nom> est reporté
                                dans la branche de travail (<nom> = nom du
                                répertoire, ex. v2-1234-fix-login)
worktree restore <repo> --token <jeton>
                                remet le webroot à l'état initial
worktree release <repo> --token <jeton>
                                libère le verrou (après restore)
worktree status <repo>          état du verrou et du point d'entrée
worktree force <repo> --owner <session>
                                reprend la main sur un verrou PÉRIMÉ (> 30 min)
```

## Protocole d'essai

```text
reserve → activate → tests → restore → release
```

C'est la forme outillée aujourd'hui (code commité uniquement). La forme
cible, une fois le swap implémenté, est
`reserve → rapatriement → travail, commits, tests → libération`, avec
remontée des fichiers non commités dans le worktree recréé — puis `push`
(livraison) et suppression du worktree si strictement propre ; le lot
suivant démarre dans un nouveau worktree.

- Un seul essai à la fois par projet (BDD et web partagés).
- **Committez avant `activate`** : seul le code commité est testé ; pendant
  la fenêtre, les tests s'exécutent depuis la racine (le code de la feature
  y est déjà).
- Si le verrou est `OCCUPÉ` : attendre, ou s'arrêter en le signalant.
- Toute commande qui exécute ou compile le code modifié (tests, drush,
  lint, build, migrations, Playwright) requiert le verrou ; les lectures
  et opérations git restent libres.
- Les agents utilisent les tools MCP `boilersuit/project-runner.webtest` et
  `boilersuit/project-runner.run` (flags `requires_lock` / `token`) — voir
  `modules/boilersuit/project-runner/rules/worktrees.md`.
- `restore` puis `release` sont systématiques en fin d'essai (fin de
  travail ou demande de l'utilisateur) : la branche de travail est rendue
  libre et propre pour les autres sessions.
- `force` n'est toléré que sur un verrou périmé (agent crashé).

## Remarques

- Point d'entrée (mode `symlink`) : `public/` par défaut ; surcharger via
  `entry_points=<liste>` dans `opencode-home/<id>/worktree.conf`.
- Un reset de cache (`drush cr` ou `vendor/bin/drush cr`) est tenté
  automatiquement à l'activation et à la restauration.
- En cas de crash pendant l'activation, `restore` (ou `force`) remet
  l'état initial (branche/SHA enregistrés en mode `checkout`, backup
  `.webroot-backup` en mode `symlink`).

---

# Contexte projet

Chaque instance OpenCode peut disposer d'un settings du projet structuré
(`project-settings.yaml`) décrivant les informations importantes du projet :

- nom et description ;
- URLs des environnements ;
- dépôt de forge (GitLab ou GitHub) et identifiants du projet ;
- intervenants ;
- conventions techniques (branche de travail, branches principales et leur
  contexte d'utilisation) ;
- conteneur applicatif (`app_container` : service Compose exécuté par le
  runner et utilisateur d'exécution, défaut `app` / `app` — à déclarer
  seulement si la stack du projet nomme autrement son service) ;
- suivi des tickets (tags du board, dans l'ordre d'avancement).

Le suivi des tickets est **strictement optionnel** : sans la liste
`tickets.labels`, l'agent ignore le suivi des tags (règle du module de
tickets activé : gitlab ou github).

La validation est déterministe et repose sur un schéma **assemblé en
fragments** (voir ci-dessous), validé par la bibliothèque `jsonschema` :
structure, types et formats (URI, email), propriétés inconnues refusées.
Les informations obligatoires et recommandées sont portées par les
extensions `x-required` / `x-recommended` (listes de chemins) ; une
valeur vide est considérée comme absente. Un chemin n'est exigé que si
le fragment qui le porte est **actif** : `repository.gitlab.url` n'est
obligatoire que pour les projets qui ont activé `git-base` (le module
gitlab le tire, par exemple).

Sous `urls`, les clés `local`, `staging` et `production` sont attendues ;
tout autre nom d'environnement y est accepté (minuscules, chiffres,
tirets — `pre-production`, `preprod`, ...), comme dans `environments`.

Le schéma sert aussi d'aide à la saisie dans les IDE (extension
`yaml-language-server`) : le squelette et le contexte de chaque instance
le référencent, à côté d'eux, dans une copie **générée** à chaque
synchronisation.

## Fragments de schéma

Le schéma n'est pas un fichier monolithique : il est **assemblé depuis
des fragments** (`settings/` à la racine du dépôt, `entreprise/settings/`
en complément). Un fragment porte sa contribution de schéma, de deux
natures :

- **de section** : il introduit une section à la racine du contexte
  (ex. `git-base` porte `repository.gitlab`) ;
- **d'extension** : il enrichit la structure apportée par un autre
  fragment (ex. `people-git-user` ajoute `gitlab_username` sous `people`).

```text
settings/
├── git-base/
│   ├── fragment.yaml   # description, default (socle), depends.settings
│   └── schema.json     # contribution partielle + x-required / x-recommended
└── people-git-user/
    ├── fragment.yaml   # depends: contexts: [people, git-base]
    └── schema.json     # arbre partiel : people.items.properties.gitlab_username
```

L'assemblage fusionne les contributions par union récursive (`properties`,
`required`, ...) ; deux fragments contradictoires sur un même mot-clé sont
une erreur de catalogue, détectée par `context check` — qui signale
aussi les dépendances inconnues ou cycliques, les extensions orphelines
et les chemins `x-*` fantômes. L'assemblage de tous les fragments
reproduit le schéma de référence `config/project-settings.schema.json`.

L'état des fragments est **dérivé** :
**(socle ∪ fermeture(assets actifs) ∪ enabled) − disabled**. Le manifeste
`settings.yaml` de la config d'instance ne porte que les **écarts** —
ajouts explicites hors fermeture, retraits explicites dans la fermeture
(le socle y est listé pour lisibilité). Il est généré systématiquement à
l'ajout du projet, **socle seul**. **Sans manifeste, l'état suit les
actifs** : la validation ne réclame que les données des outils réellement
actifs. Les dépendances vont **consommateur → fragment** (un asset déclare
les fragments qu'il exploite, `depends.settings`) et **fragment →
fragment** (ex. `git-tags` dépend de `git-base`) ; elles sont **souples** :
tirées par dérivation, jamais bloquantes, jamais cascadantes.

Une section remplie alors que son fragment est inactif est **tolérée,
non validée** : signalée par un avertissement, jamais rejetée.

```bash
./boilersuit asset list [<projet>] --type settings   # état des fragments
./boilersuit asset info git-base --type settings     # détail, consommateurs
./boilersuit asset enable <projet> git-tags
./boilersuit asset disable <projet> git-base --cascade
./boilersuit asset check                            # cohérence du catalogue
./boilersuit asset generate <projet>                # schéma assemblé (IDE)
```

## Saisie des données à l'activation

`boilersuit asset enable` complète les settings du projet : l'assistant
demande ce qui **manque** — ou ce qui mérite une décision — et signale
le reste :

- une valeur **déjà renseignée** n'est jamais demandée : elle est
  **signalée avec sa valeur**, conservée telle quelle ;
- une valeur **désactivée** (commentée, marqueur daté) est demandée,
  puisqu'il y a décision : `Entrée` = **réactiver**, `m` = modifier,
  `v` = laisser de côté (elle reste désactivée) ;
- une valeur **absente** : `m` = saisir, `Entrée` = laisser vide ;
- `v` = **vide** (recommandées et optionnelles seulement — sur un
  requis, la touche est refusée), `a` = **abandonner l'activation** :
  le processus s'interrompt **sans rien modifier** — ni le contexte, ni
  l'activation ; toute autre frappe rappelle les touches ;
- les valeurs **requises** (`x-required`) sont obligatoires : gardées
  ou saisies, jamais mises à vide ; les recommandées et optionnelles
  sont sautables ;
- une donnée non scalaire (liste, objet) ou sans clé correspondante ne
  se saisit pas au prompt : signalée pour un remplissage manuel.

`--review` reprend l'ancien **assistant complet** : toutes les valeurs
des fragments apportés par l'asset et ses dépendances (`depends.settings`)
sont repassées **une par une**, chaque valeur existante étant proposée
comme **valeur antérieure** (`Entrée` = garder, `m` = modifier).

Les valeurs sont écrites en place (commentaires et forme du fichier
préservés) ; l'état (`project-settings.status`) est régénéré et la copie
`agent/context/` resynchronisée en fin d'activation.

Hors interaction (script, CI, `--json`), pas d'assistant : une donnée
**requise** manquante fait échouer la commande **avant toute
modification d'état** — l'automatisation pré-remplit
`project-settings.yaml`. Les recommandées manquantes sont signalées.

### Valeurs désactivées

Quand un fragment est désactivé, `asset disable` **propose** de retirer
ses valeurs devenues orphelines (détenues uniquement par lui) : elles
sont commentées en place avec un marqueur daté qui garde leur chemin —
la valeur reste à sa place structurelle, y compris les champs dispersés
dans les listes (`people.*.gitlab_username`) :

```yaml
people:
  - name: "Jean"
    # [désactivée 2026-11-23 people.gitlab_username]     gitlab_username: "jdupont"
```

Invisible pour le parseur (aucune collision de schéma), réversible au
caractère près. À la réactivation du fragment, la **valeur désactivée**
est reproposée par l'assistant : `Entrée` la réactive — jamais rétablie
silencieusement.

## Fichiers

```text
config/
├── project-settings.schema.json       # schéma de référence (tous fragments)
└── project-settings.example.yaml      # squelette commenté

settings/                             # catalogue de fragments de schéma
├── <fragment>/fragment.yaml          # métadonnées (socle, dépendances)
└── <fragment>/schema.json            # contribution au schéma assemblé

opencode-home/
└── <instance>/
    └── .config/
        └── opencode/
            ├── project-settings.yaml        # contexte propre au projet
            ├── project-settings.schema.json  # schéma assemblé (généré, IDE)
            ├── project-settings.example.yaml # squelette de référence
            ├── settings.yaml                # manifeste d'état des fragments
            └── project-settings.status       # état validé (généré)
```

## Initialisation

Le squelette est créé automatiquement à la première commande `start`,
`restart` ou `sync`, **uniquement si** le fichier n'existe pas encore.

Les données propres au projet ne sont jamais écrasées par une synchronisation.

## Validation

```bash
./boilersuit validate-context /home/slavielle/workspace/selectour
```

Codes de sortie :

- `0` — contexte complet (avertissements éventuels : éléments recommandés
  absents, sections de fragments inactifs tolérées) ;
- `1` — contexte incomplet (information obligatoire manquante) ;
- `2` — contexte absent ;
- `3` — contexte invalide (YAML illisible, violation de schéma : type,
  format, propriété inconnue, structure).

Le fichier `project-settings.status` est régénéré à chaque `start`, `restart`,
`sync` et `validate-context` : l'état (`state=`), les chemins manquants
(`missing_required=`, `missing_recommended=`), les violations (`errors=`),
les sections tolérées non validées (`warnings=`) et les fragments actifs
(`fragments=`).

## Cycle de vie au démarrage

À chaque `start` ou `restart`, l'état du contexte est affiché **avant**
le démarrage du conteneur :

```text
Projet : /home/slavielle/workspace/selectour

Contexte projet :
✓ valide

[INFO] Démarrage du runner MCP...
```

Un contexte absent ou incomplet n'interrompt jamais le démarrage.

## Agent OpenCode

L'agent lit l'état validé (`project-settings.status`) et le contexte structuré
(`project-settings.yaml`) au début de chaque session.

Il ne juge jamais lui-même la complétude du fichier : il se fie à l'état
généré par `boilersuit`.

---

# OpenCode Desktop

Le serveur OpenCode de chaque instance est accessible sur son port dédié.

Par exemple :

```text
refonte-stgs
http://127.0.0.1:4101
```

et :

```text
selectour
http://127.0.0.1:4755
```

OpenCode Desktop doit être configuré pour utiliser le serveur correspondant au projet que l'on souhaite utiliser.

Le port est déterminé automatiquement par `boilersuit`.

Il ne faut donc pas supposer que le serveur écoute toujours sur `4096`.

Le port `4096` est uniquement le port de base utilisé lors de l'allocation.

---

# Vérifications

## Santé du serveur

Pour une instance donnée :

```bash
curl -s -u "opencode:$OPENCODE_PASSWORD" http://127.0.0.1:4101/api/info
```

Adapter le port au projet concerné. Le mot de passe est celui défini dans
`.env.d/<instance>.env` (`OPENCODE_PASSWORD`).

Réponse attendue :

```json
{"version":"2.3.2","pid":123,"urls":["http://127.0.0.1:4101"],"paths":{"tmp":"/tmp/opencode"},"capabilities":{"persistentPty":true}}
```

Le contrôle simple `curl -s http://127.0.0.1:<port>/` (UI web) répond `200`
sans authentification ; les routes `/api/*` exigent le Basic auth
`opencode:<password>`.

---

## Utilisateur du conteneur

```bash
docker compose exec opencode id
```

Résultat attendu :

```text
uid=1000 gid=1000 groups=1000
```

Lorsqu'une instance spécifique est manipulée manuellement avec Docker Compose, utiliser le même projet Compose que celui affiché par `boilersuit`.

Dans l'utilisation courante, il est préférable d'utiliser `boilersuit`.

---

## Répertoire courant

```bash
docker compose exec opencode pwd
```

Le résultat doit correspondre au projet monté dans l'instance.

---

## MCP

```bash
docker compose exec opencode opencode mcp list
```

Résultat attendu : un serveur `connected` par module actif de
l'instance, par exemple :

```text
✓ gitlab          connected
✓ github          connected
✓ mailmini        connected
```

---

## Binaire imap-draft-mcp

```bash
docker compose exec -T opencode \
  sh -c 'ls -l /usr/local/bin/imap-draft-mcp'
```

---

## Identifiants IMAP

Vérifier l'injection de la variable (sans jamais afficher sa valeur) :

```bash
docker compose exec -T opencode sh -c 'env | grep -c EMAIL_CREDENTIALS'
```

Le résultat attendu est `1`. Ne pas utiliser `cat`, `env | grep EMAIL_`
ou une commande équivalente qui afficherait le secret.

---

## Binaire Thunderbird MCP (optionnel)

```bash
docker compose exec -T opencode \
  sh -c 'ls -l /opt/thunderbird-mcp/thunderbird-mcp-linux-x86_64'
```

---

## Authentification Thunderbird MCP (optionnel)

Vérifier uniquement l'existence du fichier :

```bash
docker compose exec -T opencode \
  sh -c 'ls -l /tmp/opencode-home/.thunderbird-mcp-auth'
```

Ne pas utiliser `cat` ou une commande équivalente sur ce fichier.

---

# Commandes Docker utiles

Les commandes Docker Compose restent disponibles pour le diagnostic manuel.

Cependant, comme chaque instance possède son propre nom de projet Compose, il est préférable d'utiliser `boilersuit`.

Commandes génériques :

```bash
docker compose ps
```

```bash
docker compose logs -f opencode
```

```bash
docker compose build opencode
```

```bash
docker compose up -d --build
```

```bash
docker compose down
```

⚠️ Ces commandes génériques doivent être lancées avec le fichier
d'environnement de l'instance (`--env-file .env.d/<instance>.env` et
`-p <nom projet Compose>`), sans quoi Compose ne peut pas interpoler les
variables de `compose.yaml` (erreur du type « empty section between
colons »). Préférez `./boilersuit build`, `restart`, `status`, etc.
qui passent toujours le bon environnement.

Pour une instance donnée, le nom du projet Compose est calculé à partir du nom du projet et du hash de son chemin.

Exemple :

```text
opencode-refonte-stgs-985d7c
```

---

# Rebuild de l'image

Après une modification du `Dockerfile` ou une mise à jour d'OpenCode :

```bash
./boilersuit build /home/slavielle/workspace/mon-projet
```

Puis redémarrer l'instance concernée :

```bash
./boilersuit restart /home/slavielle/workspace/mon-projet
```

Le script utilise le même fichier `compose.yaml` pour toutes les
instances. Il passe systématiquement le fichier d'environnement de
l'instance à Docker Compose : une commande `docker compose …` tapée à la
main, sans `--env-file`, échouera (variables `OPENCODE_HOME` etc.
vides).

---

# Image d'outillage (mode container)

L'image d'outillage (`Dockerfile.outillage`) porte l'environnement
d'exécution Python du mode container : Python 3.13, les dépendances des
composants (runner MCP : `mcp[cli]` ; settings du projet : `jsonschema`) et
les outils système (docker-cli, git…). Le code de `tools/`
et `project-runner/` n'y est pas copié : il est monté depuis le checkout,
aux mêmes chemins que sur l'hôte.

```bash
./boilersuit outillage build
```

Passage en mode container — commande dédiée (enregistrée pour le
checkout) ou variable par commande :

```bash
./boilersuit runtime container     # active durablement
./boilersuit runtime               # mode effectif et sa source
./boilersuit runtime host          # bascule dans l'ancien mode (host)
```

```bash
OPENCODE_PROJECT_RUNTIME=container ./boilersuit start /chemin/du/projet
```

`OPENCODE_PROJECT_RUNTIME` vaut `host` ou `container` et **prime**
sur la préférence enregistrée (forçage ponctuel) ; puis la préférence du
checkout (`runtime container|host`, fichier `opencode-home/.runtime`) ;
puis `host` (défaut du lanceur tant qu'aucune préférence n'est
enregistrée). En
mode container, le runner MCP est lui aussi lancé dans l'image (conteneur
`opencode-runner-<instance>`). Les chemins sont montés identiques
(checkout, `$HOME`, `/tmp`, socket Docker — ouvert avec le groupe du
socket hôte via `--group-add`, car les droits de l'utilisateur ne se
transmettent pas au conteneur) ; `DISPLAY` et `XAUTHORITY` sont
transmis pour l'interpolation Compose de la stack OpenCode. Pour un
projet situé hors de
ces racines, ajouter ses montages avec
`OPENCODE_TOOLS_MOUNTS="-v /chemin:/chemin"`.

Le fonctionnement **nominal** est le mode container (full container) :
conteneur applicatif **et** conteneur d'outillage — CLI, runners et
outillage s'exécutent dans des conteneurs, **sans Python sur l'hôte**.
L'ancien mode classique (Python installé sur l'hôte) est **historique,
à éviter** : il ne dispense pas de Docker (le conteneur applicatif reste
requis) et ne subsiste que pour le développement de l'outil lui-même. Le
lanceur reste sur `host` tant qu'aucune préférence n'est enregistrée :
`./boilersuit runtime container` fait partie de l'installation
([INSTALL.md](INSTALL.md) § 2.2).

#### Ancien mode `host` : Python sur l'hôte (développement)

Venvs des runners, `jsonschema`, environnements sans Docker et mise à
jour des dépendances épinglées : [INSTALL-dev.md](INSTALL-dev.md).

---

# GitLab MCP

Le MCP GitLab est fourni par le serveur tiers
[`@zereight/mcp-gitlab`](https://www.npmjs.com/package/@zereight/mcp-gitlab),
plus complet que le MCP natif de GitLab. Il est packagé dans le module
`gitlab` (`modules/zereight/mcp-gitlab/`) — voir
[Modules](#modules-fonctionnalités-activables) pour l'activation.

Il parle directement à l'API REST v4 avec un PAT (scope `api`)
et expose de nombreux outils : merge requests et diffs, jobs et logs de
pipelines, issues, wiki, releases, GraphQL…

Le binaire est installé dans l'image Docker par `modules/zereight/mcp-gitlab/image/install.sh` :

```dockerfile
RUN npm install -g @zereight/mcp-gitlab
```

Il est déclaré comme serveur MCP local :

```jsonc
"gitlab": {
  "type": "local",
  "command": [
    "zereight-mcp-gitlab"
  ],
  "environment": {
    "GITLAB_PERSONAL_ACCESS_TOKEN": "{env:MCP_GITLAB_TOKEN}",
    "GITLAB_API_URL": "https://gitlab.makina-corpus.net/api/v4"
  }
}
```

L'authentification utilise un **jeton d'accès GitLab (PAT)** injecté par
variable d'environnement.

Par défaut, 40 outils sont exposés ; l'outil `discover_tools` du MCP
permet d'en activer d'autres par catégorie pour la session.

## Création du jeton

Sur GitLab : avatar → Edit profile → Access tokens → Add new token.

* nom : `OpenCode MCP` ;
* scope : `api` ;
* expiration : selon la politique de l'instance.

Le jeton n'est affiché qu'une seule fois. Le stocker dans :

```text
~/.config/opencode/zereight.gitlab-mcp.env
```

sous la forme :

```bash
MCP_GITLAB_TOKEN=glpat-xxxxxxxxxxxx
```

puis :

```bash
chmod 600 ~/.config/opencode/zereight.gitlab-mcp.env
```

Ce fichier est hors versioning. Il est injecté dans le conteneur par
`compose.yaml` (fichier `env_file`).

Vérifier un jeton sans démarrer la stack :

```bash
source ~/.config/opencode/zereight.gitlab-mcp.env
curl -s -o /dev/null -w '%{http_code}\n' \
  https://gitlab.makina-corpus.net/api/v4/user \
  -H "Authorization: Bearer $MCP_GITLAB_TOKEN"
```

`200` : jeton accepté. `401` : jeton invalide ou expiré.

## Vérifier son état

```bash
./boilersuit status /home/slavielle/workspace/refonte-stgs
```

ou :

```bash
./boilersuit diagnose /home/slavielle/workspace/refonte-stgs
```

Le `diagnose` vérifie notamment le jeton (présence du fichier, test
contre l'API GitLab).

Après un changement de jeton :

```bash
./boilersuit restart /home/slavielle/workspace/refonte-stgs
```

Le `restart` recrée le conteneur avec le nouveau jeton.

---

# Penpot MCP

Le MCP Penpot est le **serveur distant officiel** de Penpot, hébergé par
l'instance (`design.penpot.app`). Il est packagé dans le module `penpot/penpot`
(`modules/penpot/penpot/`) — voir
[Modules](#modules-fonctionnalités-activables) pour l'activation.

Il permet à l'agent de lire **et de modifier** les maquettes (outils
`execute_code`, `high_level_overview`, `penpot_api_info`, `export_shape`,
`import_image`…), toujours sur la page en cours de focus dans Penpot.

Il est déclaré comme serveur MCP distant :

```jsonc
"penpot": {
  "type": "remote",
  "url": "https://design.penpot.app/mcp/stream?userToken={env:PENPOT_MCP_KEY}",
  "oauth": false
}
```

L'authentification utilise une **clé MCP personnelle** injectée par
variable d'environnement.

## Création de la clé

Dans Penpot : Votre compte → Intégrations → MCP Server.

1. Activer l'interrupteur **Status** ;
2. **Generate MCP key** — la clé n'est affichée qu'une seule fois ;
3. l'URL serveur affichée est celle utilisée par le module
   (`…/mcp/stream?userToken=…`).

La clé seule se stocke dans :

```text
~/.config/opencode/penpot.penpot-mcp.env
```

sous la forme :

```bash
PENPOT_MCP_KEY=xxxxxxxxxxxx
```

puis :

```bash
chmod 600 ~/.config/opencode/penpot.penpot-mcp.env
```

Ce fichier est hors versioning. Il est injecté dans le conteneur par
`compose.yaml` (fichier `env_file`).

En cas d'expiration ou de fuite : **Regenerate MCP key** dans Penpot
(révocque immédiate de l'ancienne clé), puis mettre à jour le fichier
et redémarrer l'instance.

## Connexion à une maquette

À chaque session de travail sur une maquette :

1. ouvrir la maquette dans le navigateur ;
2. **Fichier → MCP Server → Connecter** dans cette maquette ;
3. laisser l'onglet Penpot ouvert et actif — le MCP agit sur la page en
   focus, et un onglet mis en veille par le navigateur coupe la connexion.

## Vérifier son état

```bash
./boilersuit status /home/slavielle/workspace/<projet>
```

ou :

```bash
./boilersuit diagnose /home/slavielle/workspace/<projet>
```

Le `diagnose` vérifie notamment la clé (présence du fichier, poignée de
main `initialize` contre le serveur MCP Penpot).

Après un changement de clé :

```bash
./boilersuit restart /home/slavielle/workspace/<projet>
```

Le `restart` recrée le conteneur avec la nouvelle clé.

---

# MCP florianbuetow/imap-mini-mcp

Le serveur `mailmini` est déclaré comme MCP local :

```jsonc
"mailmini": {
  "type": "local",
  "command": [
    "node",
    "/opt/mailmini/dist/index.js"
  ]
}
```

Le binaire est installé et compilé dans l'image au build (script du
module, exécuté par le Dockerfile uniquement si le module est actif) :

```text
/opt/mailmini/dist/index.js
```

Les identifiants IMAP sont fournis par :

```yaml
env_file:
  - path: ${HOME}/.config/opencode/florianbuetow.mailmini-mcp.env
    required: false
```

Le fichier d'identifiants n'est jamais versionné. Les outils du module
couvrent la lecture, l'organisation et les brouillons — ni l'envoi ni la
suppression : c'est structurel, pas une convention.

---

# MCP zedong-peng/imap-draft-mcp

Le serveur `mail-imap` est déclaré comme MCP local :

```jsonc
"mail-imap": {
  "type": "local",
  "command": [
    "/usr/local/bin/imap-draft-mcp"
  ]
}
```

Le binaire est installé dans l'image au build (script du module, exécuté
par le Dockerfile uniquement si le module est actif) :

```text
/usr/local/bin/imap-draft-mcp
```

Les identifiants IMAP sont fournis par :

```yaml
env_file:
  - path: ${HOME}/.config/opencode/zedong-peng.imap-mcp.env
    required: false
```

Le fichier d'identifiants n'est jamais versionné. Les trois outils
(`search`, `read`, `draft`) ne couvrent ni l'envoi ni la suppression :
c'est structurel, pas une convention.

---

# MCP Thunderbird (optionnel)

Le serveur Thunderbird est déclaré comme MCP local :

```jsonc
"thunderbird": {
  "type": "local",
  "command": [
    "/opt/thunderbird-mcp/thunderbird-mcp-linux-x86_64"
  ]
}
```

Le binaire est fourni au conteneur par :

```yaml
- ${HOME}/thunderbird-mcp:/opt/thunderbird-mcp:ro
```

Le fichier d'authentification est fourni par :

```yaml
- ${HOME}/.thunderbird-mcp-auth:/tmp/opencode-home/.thunderbird-mcp-auth:ro
```

Les deux montages sont en lecture seule.

---

# Sécurité

L'objectif de cette configuration est de fournir une isolation pratique pour un usage local. Elle ne constitue pas une sandbox de sécurité absolue.

Les principales mesures d'isolation sont :

* chaque projet dispose de son propre conteneur ;
* seul le projet courant est monté ;
* le `$HOME` complet de l'utilisateur n'est pas monté ;
* le conteneur utilise l'UID/GID de l'utilisateur ;
* `no-new-privileges` est activé ;
* le serveur OpenCode est accessible localement ;
* le binaire imap-draft-mcp est téléchargé au build avec vérification SHA256 (empreinte épinglée) ;
* les MCP mail (`mailmini`, `mail-imap`) ne savent ni envoyer ni supprimer de messages ;
* les identifiants IMAP sont fournis par un fichier `env_file` non versionné ;
* le binaire Thunderbird MCP est monté en lecture seule ;
* le secret Thunderbird MCP est monté en lecture seule ;
* le jeton GitLab est fourni par un fichier `env_file` non versionné ;
* les données d'instance sont séparées par projet.

Le fichier :

```text
~/.thunderbird-mcp-auth
```

est un secret d'authentification et doit rester strictement privé.

Les fichiers de jetons situés sur l'hôte sont également sensibles :

```text
~/.config/opencode/zereight.gitlab-mcp.env
~/.config/opencode/florianbuetow.mailmini-mcp.env
~/.config/opencode/zedong-peng.imap-mcp.env
~/.config/opencode/mimo-token-plan.env
```

La base SQLite d'OpenCode de chaque instance :

```text
opencode-home/<instance>/.local/share/opencode/opencode.db
```

contient les sessions et les données OpenCode. Elle est sensible, ne
doit jamais être versionnée, et aucune commande du script ne la
supprime.

---

# Git et fichiers locaux

Les fichiers de configuration et de code du projet sont versionnés.

Les données générées localement par les instances OpenCode ne doivent pas être versionnées.

Le `.gitignore` ignore notamment :

```gitignore
# OpenCode - données locales / runtime
opencode-home/*
!opencode-home/.gitkeep

# Configuration locale
.env

# IDE
.idea/

# OS
.DS_Store
Thumbs.db

# Logs
*.log

# Temporary files
*.tmp
*.temp
```

À versionner notamment :

```text
compose.yaml
Dockerfile
README.md
.gitignore
boilersuit
config/opencode.jsonc
skills/
```

À ne pas versionner :

```text
.env
opencode-home/*
```

à l'exception de :

```text
opencode-home/.gitkeep
```

Le fichier :

```text
~/.thunderbird-mcp-auth
```

est situé en dehors du dépôt et ne doit jamais être copié dans celui-ci.

Le répertoire :

```text
~/thunderbird-mcp/
```

est également situé en dehors du dépôt.

Même règle pour les fichiers d'identifiants des modules mail :

```text
~/.config/opencode/florianbuetow.mailmini-mcp.env
~/.config/opencode/zedong-peng.imap-mcp.env
```

---

# Workflow normal

Pour démarrer un projet :

```bash
./boilersuit start /home/slavielle/workspace/mon-projet
```

Le script :

```text
Projet
  │
  ▼
Calcul du hash
  │
  ├── HOME dédié
  ├── port dédié
  └── projet Compose dédié
  │
  ▼
Conteneur OpenCode
  │
  ├── Projet courant
  ├── GitLab MCP
  └── mailmini MCP
  │
  ▼
OpenCode Desktop
```

Pour arrêter :

```bash
./boilersuit stop /home/slavielle/workspace/mon-projet
```

Pour redémarrer :

```bash
./boilersuit restart /home/slavielle/workspace/mon-projet
```

Pour vérifier :

```bash
./boilersuit status /home/slavielle/workspace/mon-projet
```

Pour diagnostiquer :

```bash
./boilersuit diagnose /home/slavielle/workspace/mon-projet
```

Pour supprimer l'instance OpenCode tout en conservant le projet source :

```bash
./boilersuit forget /home/slavielle/workspace/mon-projet
```

---

# État actuel

OpenCode Server :

```text
2.3.2
```

Base de l'image Docker :

```text
Debian Bookworm Slim
```

imap-mini-mcp (module `florianbuetow/imap-mini-mcp`) :

```text
commit 950d7327
```

imap-draft-mcp (module `zedong-peng/imap-draft-mcp`, en retest) :

```text
0.2.0
```

github-mcp-server (module `github/github-mcp-server`) :

```text
2.2.0
```

Thunderbird (module `mareurs/thunderbird-mcp`, optionnel) :

```text
140.7.1 ESR
```

Thunderbird MCP (module `mareurs/thunderbird-mcp`, optionnel) :

```text
0.1.1
```

MCP configurés :

```text
GitLab
GitHub
mailmini
mail-imap (en retest)
Penpot (optionnel)
Thunderbird (optionnel)
```

Port de base :

```text
4096
```

Port Thunderbird MCP (module optionnel) :

```text
45678
```

Les ports OpenCode sont attribués automatiquement à partir du port de base et conservés dans :

```text
opencode-home/.ports
```

Plusieurs instances OpenCode peuvent fonctionner simultanément.

---
