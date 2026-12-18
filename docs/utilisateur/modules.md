# Les modules : un MCP complet, branché en une activation

> Public : **utilisateurs** d'opencode-boilersuit — ceux qui équipent
> leurs projets de fonctionnalités. Vocabulaire détaillé :
> [../concepts.md](../concepts.md) § Les assets enfichables. Première
> rédaction : 2026-12-18.

## En bref

Un **module** est un MCP et **tout ce qu'il lui faut** : la définition de
ses outils, sa partie logicielle quand il en a une (le binaire ou
l'implémentation du MCP), et la solution qui monte ces éléments dans le
conteneur OpenCode. Le tout est packagé dans un seul répertoire du
catalogue : **une simple activation suffit** — `boilersuit asset enable` —
pour installer le logiciel, monter les volumes et brancher le MCP. Rien à
copier à la main, rien à configurer au cas par cas.

## En détail

### Ce qu'un module embarque

Un module est « un service et tout ce qui l'accompagne » :

1. **La définition du MCP** — ses outils, sa commande de démarrage ou son
   URL, ses variables d'environnement ;
2. **La partie logicielle du MCP, si nécessaire** — binaire, paquet ou
   dépendances que le MCP a besoin de tourner ;
3. **La solution de montage** — comment ces éléments logiciels arrivent
   dans le conteneur OpenCode : installation dans l'image Docker,
   montages de volumes, fichiers de configuration ;
4. **Ce qui va avec** — consignes de session (règles), plugins, et
   vérifications de diagnostic.

Un module **non activé n'existe pas pour le projet** : ni processus MCP,
ni outil, ni règle.

### Les trois façons d'apporter le logiciel du MCP

Selon le MCP embarqué, la partie logicielle arrive dans le conteneur de
trois façons — le module déclare la sienne, l'activation l'applique :

| Variante | Principe | Exemples |
|---|---|---|
| **Installé dans l'image** | `image/install.sh` installe le logiciel au build de l'image Docker (paquet npm, binaire vérifié téléchargé…) | `zereight/mcp-gitlab`, `github/github-mcp-server`, `microsoft/playwright-mcp` |
| **Monté depuis l'hôte** | un fragment Compose monte le logiciel déjà présent sur votre machine dans le conteneur (lecture seule) | `mareurs/thunderbird-mcp` |
| **Distant ou sidecar** | rien à installer : le MCP tourne ailleurs (service web officiel, conteneur annexe) | `penpot/penpot`, `s-lavielle/skill-distiller` |

Quand il n'y a rien à monter (MCP distant), le module se réduit à sa
définition et à ses réglages : c'est encore « une activation et c'est
prêt ».

### Ce que fait l'activation

Une seule commande équipe le projet :

```sh
./boilersuit asset enable <projet> <auteur>/<bibliotheque>
```

Elle met en place, en une fois :

- le **branchement du MCP** dans la configuration OpenCode (bloc `mcp`) ;
- les **éléments logiciels** : installation dans l'image et/ou montages
  Compose, selon la variante du module ;
- les **consignes** et **plugins** du module, chargés en même temps que
  lui ;
- le **suivi** : le choix est enregistré (manifeste), stable aux
  synchronisations suivantes.

Deux suites parfois nécessaires, annoncées par `asset list` (colonne
NOTES) :

- **`rebuild image`** — le module s'installe dans l'image :
  `./boilersuit build <projet> && ./boilersuit restart <projet>` ;
- **`restart`** — un fragment Compose ou une nouvelle image : un
  `./boilersuit restart <projet>` suffit.

### Prérequis : ce que le module attend de vous

Un module déclare ses **prérequis** (variables d'environnement, fichiers
hôte, binaires) : l'activation les vérifie et `asset check` les signale —
au niveau avertissement, jamais bloquant. Les secrets ne sont jamais
stockés dans le catalogue : les jetons vivent dans des fichiers de votre
répertoire home (ex. `~/.config/opencode/zereight.gitlab-mcp.env`),
montés au conteneur par le fragment Compose du module. Le détail est dans
`asset info <auteur>/<bibliotheque> --type module` — par exemple le jeton
GitLab : [module-gitlab.md](module-gitlab.md).

### Une compétence, plusieurs fournisseurs possibles

Chaque module déclare une ou plusieurs **compétences** (`forge`,
`mailer`, `browser`…) : deux modules de même compétence sont des
**alternatives**, et le projet en choisit un fournisseur — pas les deux.
Vue d'ensemble : `boilersuit capability list <projet>`. Le choix d'un
second fournisseur propose une substitution motivée.

### Le module en session

L'activation équipe le **projet** ; le **profil** choisi en ouverture de
session décide ce qui est **chargé** ([session-de-travail.md](session-de-travail.md)).
La nuance compte : un profil qui mentionne un module **inactif** ne
l'active pas — ses outils restent absents jusqu'à l'activation. Ce que le
module apporte en session (outils, consignes de conduite) se lit avec
`profile list` / `profile info`.

## Pour aller plus loin

- Créer ou modifier un module : [../developpeur/modules.md](../developpeur/modules.md).
- Le mécanisme d'activation : [../developpeur/activation-assets.md](../developpeur/activation-assets.md).
- Activer / désactiver les quatre familles d'assets : [assets.md](assets.md).
- Commandes complètes et catalogue : [README.md](../../README.md) § Modules.
