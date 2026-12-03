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
│   └── README.md       sommaire (guides à venir : session-de-travail,
│                       assets, depannage)
└── developpeur/        guides pour contribuer à l'outil
    ├── README.md       sommaire
    ├── skill-repositories.md  le registre des repositories de skills
                        connus (découverte, futur import)
    └── activation-assets.md  le filtrage et l'activation des assets
                        (manifestes, socle, dépendances, profils)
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
| `modules/<nom>/README.md` | Documentation de chaque **élément optionnel** : ce qu'il fait, activation, prérequis, identifiants, vérification, dépannage, désactivation. |
| `docs/` | Documentation utilisateur et contributeur ; digère progressivement le README en renvoyant vers lui pour le détail. |

### Conventions

- **Modèle socle / éléments optionnels** (décision, 2026-11-24) : le
  **socle** est le minimum pour que l'outil fonctionne ; tout ce qui
  s'active ou se désactive à la demande est un **élément optionnel**
  (les modules), relevant de la **configuration** — documenté dans
  l'élément lui-même (`modules/<nom>/README.md`), jamais dans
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

### Guides à venir (état 2026-12-02)

Écrit depuis : `developpeur/activation-assets.md` (2026-12-02) — le
filtrage et l'activation des assets (catalogues, manifestes, socle,
dépendances, profils, mécanismes OpenCode). Né d'une doc-gap constatée
en session : le mécanisme n'était documenté que dans le README et la
knowledge, la doc développeur l'annonçant « à venir ».

Reste à écrire :

- `utilisateur/session-de-travail.md` — profil, ticket, branche de
  travail, fenêtres, commits ;
- `utilisateur/assets.md` — activer / désactiver règles, modules, skills ;
- `utilisateur/depannage.md` — cas courants ;
- `developpeur/ajouter-un-asset.md` — frontmatter, `depends`, activation ;
- `developpeur/architecture.md` — outillage `tools/`, régions générées,
  tests.
