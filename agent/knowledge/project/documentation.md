# Documentation du projet

> Première rédaction : 2026-11-24 (initiation de la documentation
> utilisateur). Concerne `docs/`, `README.md`, `INSTALL.md`,
> `INSTALL-dev.md`.
> Mise à jour : 2026-11-24 — ajout du guide `developpeur/skill-repositories.md`.
> Mise à jour : 2026-11-24 — deux INSTALL distinctes (nominal /
> développement, décision utilisateur).
> Mise à jour : 2026-12-02 — formalisme des références aux tickets
> (règle `style-doc`).
> Mise à jour : 2026-12-02 — ajout du guide
> `developpeur/activation-assets.md` (filtrage et activation des
> assets).
> Mise à jour : 2026-12-03 — arborescence `utilisateur/` étendue à
> 6 guides (validation utilisateur), rédaction de l'ensemble ; section
> « La philosophie de l'outil » dans le sommaire (déploiement dockerisé
> et redéploiement, travail en commun — tout le cycle du projet et
> toutes les personnes qui collaborent, pratiques de l'entreprise,
> outils normaux, cadre mixte IA / non-IA —, cadre de travail).
> Mise à jour : 2026-12-18 — ajout des guides `utilisateur/modules.md`
> et `developpeur/modules.md` (documentation de la partie modules :
> ce qu'un module embarque — MCP, partie logicielle, montage dans le
> conteneur — et anatomie d'un module pour ses auteurs).

## En bref

La documentation est organisée dans `docs/` autour de **deux publics
distincts** — utilisateurs et contributeurs — avec un **glossaire
partagé** (`docs/concepts.md`). Le README reste la référence technique ;
la documentation utilisateur le digère progressivement, avec des liens
inter-docs systématiques dans les deux sens. Principe : **un contenu, un
endroit**.

## En détail

### Arborescence

```text
docs/
├── index.md            accueil : les deux entrées, le glossaire
├── concepts.md         glossaire des notions (vocabulaire partagé)
├── utilisateur/        guides pour utiliser l'outil
│   ├── README.md       sommaire : philosophie de l'outil, parcours de
│   │                   lecture, état des guides
│   ├── module-gitlab.md  le jeton d'accès du module zereight/mcp-gitlab
│   ├── session-de-travail.md  le cycle de vie d'une session (profil,
│   │                   ticket, branche, commits, fin de session)
│   ├── projets.md      piloter ses projets et ses instances
│   ├── lots-et-fenetres.md  lots, worktrees, verrou, fenêtres
│   ├── assets.md       activer/désactiver règles, modules, skills ;
│   │                   profils de session
│   ├── modules.md      ce qu'est un module (MCP, logiciel embarqué,
│   │                   montage) et ce que fait son activation
│   ├── settings-projet.md  saisir et valider les settings
│   └── depannage.md    cas courants
└── developpeur/        guides pour contribuer à l'outil
    ├── README.md       sommaire
    ├── skill-repositories.md  le registre des repositories de skills
                        connus (découverte, futur import)
    ├── activation-assets.md  le filtrage et l'activation des assets
                        (manifestes, socle, dépendances, profils)
    └── modules.md      développer un module : anatomie du paquet,
                        embarquement du logiciel du MCP, montage
                        Compose, checklist
```

### Deux publics, deux entrées (décision, 2026-11-24)

- **Utilisateur** — pilote des projets et des sessions de travail, sans
  contribuer au code de l'outil.
- **Contributeur** — développe l'outil ou y ajoute des éléments (règles,
  skills, modules, fragments de settings).

Les deux entrées ne se mélangent pas : chaque guide porte son public,
chaque section du glossaire l'indique, et chaque document renvoie à
l'entrée de l'autre public quand le lecteur pourrait en avoir besoin.

### Rôles des documents

| Document | Rôle |
|---|---|
| `README.md` | Référence technique détaillée (architecture, commandes, MCP, configuration). |
| `INSTALL.md` | Installation du **socle** pas à pas : prérequis hôtes, jetons des fournisseurs, mode nominal, démarrage, vérifications, dépannages socle. Rien sur les modules. |
| `INSTALL-dev.md` | Développement de l'outil et maintien : ancien mode `host` (Python, venvs), sandboxes sans Docker, dépendances épinglées des modules. |
| `modules/<auteur>/<bibliotheque>/README.md` | Documentation de chaque **élément optionnel** : ce qu'il fait, activation, prérequis, identifiants, vérification, dépannage, désactivation. |
| `docs/` | Documentation utilisateur et contributeur ; digère progressivement le README en renvoyant vers lui pour le détail. |

### Conventions

- **Modèle socle / éléments optionnels** (décision, 2026-11-24) : le
  **socle** est le minimum pour que l'outil fonctionne ; tout ce qui
  s'active ou se désactive à la demande est un **élément optionnel**
  (les modules), relevant de la **configuration** — documenté dans
  l'élément lui-même (`modules/<auteur>/<bibliotheque>/README.md`), jamais dans
  l'installation.
- **Deux INSTALL distinctes** (décision, 2026-11-24) : `INSTALL.md` ne
  contient que le socle ; le volet développement (Python, venvs,
  dépendances épinglées) vit dans `INSTALL-dev.md`. Corollaire : **une
  liste de prérequis n'exige que des actions** — les composants
  installés automatiquement (binaires de modules dans l'image) sont
  décrits à part, jamais dans les prérequis (voir `errata.md`).
- **Dérogation « En bref » / « En détail » sur les INSTALL** (décision,
  2026-11-24) : la règle `style-doc` « En bref avant En détail » ne
  s'applique pas aux documents d'installation — un parcours pas à pas
  n'a pas de synthèse à part. Ne pas la réintroduire dans `INSTALL.md`
  ni `INSTALL-dev.md`.
- **Liens inter-docs systématiques** dans les deux sens (README →
  `docs/`, `docs/` → README/INSTALL/knowledge). Ne jamais dupliquer un
  contenu d'un document à l'autre : le renvoyer.
- **Vocabulaire « settings »** dans `docs/` : les paramètres du projet
  s'appellent « settings » (ex-« settings du projet », renommage du
  2026-11-23) ; le mot « contexte » ne désigne que le contexte de
  session. Le glossaire porte une note d'ancien vocabulaire pour les
  lecteurs de documents plus anciens.
- **Glossaire d'abord** : `docs/concepts.md` est le socle des guides —
  sans vocabulaire partagé, chaque guide redéfinirait les mêmes notions.
  Les guides pratiques se construisent ensuite dans `utilisateur/` et
  `developpeur/`.
- Style : règle `style-doc` (concis, « En bref » avant « En détail »,
  introduire les concepts avant le détail).
- **Références aux tickets** (décision, 2026-12-02) : toute référence à
  un ticket — réponse de l'agent ou document MD généré (rapport,
  synthèse) — est un **lien vers l'issue dans la forge utilisée** :
  `[#<numéro>|<titre>](<url>)`, titre exact de la forge, lien jamais
  facultatif. Formalisme codifié dans `rules/style-doc.md` (section
  « Références aux tickets ») ; il unifie deux usages coexistants
  (numéro nu ou lien selon l'appréciation) constatés dans les documents
  produits.

### Guides à venir (état 2026-12-03)

Écrit depuis : `developpeur/activation-assets.md` (2026-12-02) — le
filtrage et l'activation des assets (catalogues, manifestes, socle,
dépendances, profils, mécanismes OpenCode). Né d'une doc-gap constatée
en session : le mécanisme n'était documenté que dans le README et la
knowledge, la doc développeur l'annonçant « à venir ».
Les 6 guides `utilisateur/` (2026-12-03) — arborescence étendue le même
jour (validation utilisateur : guides séparés pour projets,
lots/fenêtres et settings, plutôt que tout dans les 3 guides annoncés),
puis rédaction complète en une session.
Les guides `modules` (2026-12-18) — `utilisateur/modules.md` et
`developpeur/modules.md`, nés d'une demande explicite : la partie
modules n'était décrite que dans le README (référence), sans dire ce
qu'un module est ni comment son logiciel entre dans le conteneur.

Reste à écrire :

- `developpeur/ajouter-un-asset.md` — frontmatter, `depends`, activation ;
- `developpeur/architecture.md` — outillage `tools/`, régions générées,
  tests.
