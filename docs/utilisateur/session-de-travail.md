# Session de travail

> Public : **utilisateurs** d'opencode-boilersuit — ceux qui pilotent des
> projets et des sessions de travail. Première rédaction : 2026-12-03.
> Adaptée au socle : 2026-12-18.

## En bref

Une session est une **conversation OpenCode** dans l'instance d'un
projet : elle y travaille sur le projet monté — fichiers, git, et
exécutions dans le conteneur applicatif. Elle s'ouvre depuis OpenCode
Desktop ou le navigateur (lien d'appairage), et vit dans le `HOME` de
l'instance : elle survit au `stop`, disparaît avec le `forget`.

## En détail

### Ouvrir une session

- **OpenCode Desktop** — `boilersuit pair <projet>` affiche un lien
  d'appairage à usage unique ; acceptez l'ouverture dans le navigateur
  (`y`) ou copiez le lien dans le client. Répétez l'opération pour
  chaque projet : chaque instance a son propre serveur.
- **Navigateur** — l'interface web de l'instance répond sur son port
  (`status` le donne), protégée par le mot de passe de l'instance
  (`.env.d/<instance>.env`, `OPENCODE_PASSWORD`).
- Plusieurs sessions peuvent vivre dans une même instance (onglets) ;
  chacune a son historique.

### Ce que la session peut faire

- **Fichiers et git** — dans le checkout du projet monté : c'est son
  terrain de travail normal.
- **Exécutions dans le conteneur applicatif** — l'outil `run` du
  project-runner exécute une commande dans le service `app` du projet
  (tests, build, CLI métier…) et en rapporte la sortie. C'est le mode
  nominal d'exécution : sans le conteneur applicatif en marche, la
  session passe en **mode dégradé** (git, fichiers) et le signale.
- **Commandes sur l'hôte** — **uniquement des alias pré-déclarés**, jamais
  de ligne de commande libre : l'outil `host_run` du host-runner exécute
  les alias du catalogue `host-commands.yaml` à la racine du projet, et
  la famille de confiance `boilersuit.*` (`boilersuit.list`,
  `boilersuit.git.push`, `boilersuit.web.open`). Chaque alias indique ses
  paramètres autorisés (`host_list`) ; l'exécution est sans shell et
  journalisée. `boilersuit hostcheck <projet>` valide le catalogue.
- **Ouvrir une page** — `boilersuit.web.open` ouvre une URL dans le
  navigateur par défaut de l'hôte (relais d'ouverture).

Le README détaille ces deux runners : [README.md](../../README.md) § Les
runners.

### Le périmètre

Une session travaille sur **un projet** (celui de son instance) et **un
sujet**. Un sujet qui concerne un autre projet ne s'y traite pas : il se
signale, et c'est une session ouverte sur l'instance du bon projet qui
le reçoit.

### La conduite que l'agent se donne

Chaque instance embarque un `AGENTS.md` (resynchronisé par
`boilersuit sync`) qui fixe le cadre : ne jamais modifier les fichiers
de la stack Docker du projet, signaler le mode dégradé plutôt que tenter
de le réparer, passer par les runners et la CLI `boilersuit` pour
l'outillage. Vous pouvez compléter ce cadre projet par projet — le
fichier vivant dans le `HOME` de l'instance, il ne concerne que ce
projet.

### Fin de session

Rien à faire de particulier : les sessions sont conservées dans le
`HOME` de l'instance et reprises telles quelles à la prochaine
connexion. `boilersuit forget <projet>` — après confirmation — supprime
l'instance et **ses sessions** ; `stop` les conserve.

## Pour aller plus loin

- Piloter ses instances : [projets.md](projets.md).
- Quand ça ne va pas : [depannage.md](depannage.md).
- Référence technique : [README.md](../../README.md).
