---
description: "Fichiers d'échange et de travail (répertoire d'échange daté)"
default: true
depends:
  settings:
    - exchange-dir
---

# Fichiers d'échange et fichiers de travail

Un agent produit parfois des fichiers pour des besoins d'échange ou de
travail : briefs destinés à une autre session, patches, exports, captures,
données temporaires. Ces fichiers ne sont pas du contenu projet : ils n'ont
pas leur place dans les répertoires de code, ni dans un autre projet.

## Emplacement

Les déposer dans le **répertoire d'échange** du projet. Son chemin est lu
dans les paramètres du projet (`project-settings.yaml`, champ
`conventions.exchange_dir`) ; absent ou vide, il vaut `tmp` par défaut. Il
n'est jamais écrit en dur dans les assets : toujours passer par le réglage.

Dans ce répertoire, **un sous-répertoire par jour** : les fichiers déposés
le même jour partagent `<répertoire d'échange>/<AAAA-MM-JJ>/` (date du
jour au format ISO 8601, ex. `2026-12-02`). Ce nommage est fixe : il
n'est pas paramétrable.

La date du jour est celle de l'environnement **au moment du dépôt** : une
session peut traverser plusieurs jours. Ne jamais se calquer sur un
sous-répertoire déjà présent.

**Famille de fichiers** — un travail en cours (document, ses versions, ses
notes de revue) reste groupé dans le sous-répertoire où il a été déposé :
la cohérence de la famille prime pour les fichiers qui s'y rattachent. Les
dépôts indépendants suivent la date du jour.

Ce répertoire est **exclu du versionné** : vérifier qu'il figure dans le
`.gitignore` du projet, et l'y ajouter sinon (en respectant la règle des
commits).

Jamais ailleurs :

- ni dans les répertoires de code ou de configuration du projet ;
- ni dans un autre projet, ni dans le home d'une autre instance OpenCode ;
- ni hors de la racine du projet, sauf accord explicite de l'utilisateur.

## Durée de vie et signalement

- Ces fichiers sont **éphémères** : ils servent un échange, pas une archive.
  Ce qui doit durer va dans le ticket GitLab (commentaire) ou dans
  `agent/context/` (skill `sauve-context`).
- Signaler systématiquement à l'utilisateur les fichiers déposés et leur
  emplacement, **avec le chemin complet, date incluse** (ex.
  `tmp/2026-12-04/mon-fichier.md`) : un signalement daté se vérifie d'un
  coup d'œil.
- En fin de session : les laisser en place (l'utilisateur les récupère) ou
  les effacer sur demande. Ne jamais les promouvoir silencieusement en
  contenu projet.
