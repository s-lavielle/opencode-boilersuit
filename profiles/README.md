# Profils textuels — source des profils de session

Ce répertoire porte les **profils textuels** : un Markdown par profil,
simple description de ce qu'il est et du travail qu'il porte. C'est la
**source de vérité** des profils de session. Le catalogue
`profiles.yaml` (racine du dépôt) en est **composé** par l'agent —
skill `generer-profils` — et ne s'édite jamais à la main.

Pourquoi des textes : un profil se décrit par son intention, pas par une
liste d'assets. Comprendre ce que le travail demandé exige, le recouper
avec les briques disponibles et composer la charge la plus juste —
c'est le travail de l'agent, pas une transcription.

## Format d'un profil

Un fichier `profiles/<nom-du-profil>.md`, **sans frontmatter**. Le nom
du fichier est la clé du profil dans `profiles.yaml`. Deux éléments :

- `# <nom-du-profil>` — le nom du profil, identique au nom de fichier ;
- une **prose libre** : ce qu'est le profil, pour quel travail, quand
  l'utiliser — et les activités de ce travail (ce qu'il faut pouvoir y
  faire, ce qui n'y a pas sa place).

Aucune liste, aucune clé de YAML, aucun nom d'asset : le texte parle du
travail, pas de sa facture. Sa première phrase résume le profil ; elle
sert de base à la `description` du YAML.

## Ce que l'agent en compose

Le skill **`generer-profils`** mène le travail : il **déduit** du texte
la charge du profil et compose `profiles.yaml` (clés `description`,
`default`, `hide_tools`, `includes`), en recoupant avec les catalogues
d'assets et leurs dépendances, et en confirmant avec l'utilisateur les
choix douteux. Voir son SKILL.md pour la procédure complète.

Rappel : `profiles.yaml` est un artefact composé — toute modification
passe par un profil textuel, puis par une nouvelle composition.
