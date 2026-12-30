# Session de travail

Une session est une **conversation OpenCode** dans l'instance d'un
projet : elle y travaille sur le projet monté, et vit dans le `HOME` de
l'instance — elle survit au `stop`, disparaît avec le `forget`. Son
fonctionnement (historique, onglets, reprise) est celui d'OpenCode :
[doc OpenCode](https://opencode.ai/docs/).

## Ouvrir une session

Les deux clients (OpenCode Desktop, navigateur), le lien d'appairage et
le mot de passe d'instance : [projets.md](projets.md) § Accéder à
l'instance. Chaque instance ayant son propre serveur, l'appairage se
répète pour chaque projet ; plusieurs sessions peuvent vivre dans une
même instance.

## Ce que la session peut faire

C'est une session OpenCode normale sur le projet monté (fichiers, git,
historique) — les capacités : [doc OpenCode](https://opencode.ai/docs/).
Deux outils de l'instance s'y ajoutent : l'outil `run` du
project-runner, qui exécute une commande dans le conteneur applicatif
du projet, et les **alias pré-déclarés** du host-runner (`host_run`,
jamais de ligne de commande libre sur l'hôte). Le détail de ces deux
runners : [runners.md](runners.md).

## Le périmètre

Une session travaille sur **un projet** (celui de son instance) et **un
sujet**. Un sujet qui concerne un autre projet ne s'y traite pas : il se
signale, et c'est une session ouverte sur l'instance du bon projet qui
le reçoit.

## La conduite que l'agent se donne

Chaque instance embarque un `AGENTS.md` (remis à jour à chaque
amorçage) qui fixe le cadre : ne jamais modifier les fichiers de la
stack Docker du projet, signaler le mode dégradé plutôt que tenter de
le réparer, passer par les runners et la CLI `boilersuit` pour
l'outillage. Comment OpenCode prend en compte ces instructions :
[instructions](https://opencode.ai/docs/instructions/). Vous pouvez
compléter ce cadre projet par projet — le fichier vivant dans le `HOME`
de l'instance, il ne concerne que ce projet.

## Fin de session

Rien à faire de particulier : les sessions sont conservées dans le
`HOME` de l'instance et reprises telles quelles à la prochaine
connexion. `boilersuit forget <projet>` — après confirmation — supprime
l'instance et **ses sessions** ; `stop` les conserve.

## Pour aller plus loin

- Piloter ses instances : [projets.md](projets.md).
- Quand ça ne va pas : [depannage.md](depannage.md).
- Référence technique : [README.md](../../README.md).
- La documentation OpenCode : [opencode.ai/docs](https://opencode.ai/docs/).
