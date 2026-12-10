---
name: generer-profils
description: Génère le catalogue profiles.yaml à partir des profils textuels du répertoire profiles/ (un Markdown par profil) — composition du YAML, confirmation interactive des assets incertains, contrôle de structure. À utiliser quand un profil textuel est créé ou modifié, ou quand l'utilisateur demande de créer, régénérer ou vérifier un profil de session.
---

# Génération des profils de session

`profiles/` (racine du dépôt) est la **source de vérité** des profils de
session : un Markdown par profil, rédigé pour être lu. `profiles.yaml`
en est **généré** et ne s'édite jamais à la main. Ce skill mène la
génération, du texte au YAML validé.

## Prérequis

- La convention des textes : `profiles/README.md` (format des fichiers,
  mapping sections → clés YAML).
- Le catalogue généré : `profiles.yaml` (clés `description`, `default`,
  `hide_tools`, `includes` — listes en forme bloc uniquement).

## Déroulé

1. **Relevé de référence** — `./boilersuit profile list` avant toute
   modification : la charge de chaque profil sert de comparaison finale.
2. **Lecture des textes** — `profiles/*.md` et `profiles/README.md`.
   Pour un profil **nouveau** : rédiger d'abord son fichier texte
   d'après la demande (intention, quand l'utiliser, charge pressentie),
   puis continuer ici.
3. **Composition du YAML** — traduction des sections (détail dans
   `profiles/README.md`) :
   - nom du fichier → clé du profil ;
   - paragraphe sous le titre → `description`, **tel quel** ;
   - `## Contexte chargé` → `includes` (`modules`, `skills`, `rules`,
     `settings`, `capabilities`) — l'ordre des noms est conservé ;
   - `## Outils masqués` → `hide_tools` ;
   - `## Statut` → `default: true` si socle, clé absente sinon.
   Jamais de liste en ligne : le parseur YAML minimal les refuse.
4. **Doutes → confirmation interactive** — les trancher avec l'outil
   `question`, **par lots** (une question à choix multiples par famille
   de doutes, jamais une question par asset) :
   - un asset suggéré par la prose mais absent des listes — l'ajouter ?
   - un nom listé absent du catalogue (`./boilersuit asset list`) —
     orthographe, asset à créer, ou nom à retirer ?
   - un module désigné par son nom (signalé « à migrer ») — migrer vers
     la compétence correspondante, ou garder le nom direct ?
   - un profil nouveau — a-t-il sa place dans la charge d'autres
     profils (règles ou skills partagés) ?
   Ne jamais trancher seul un ajout ou un retrait d'asset.
5. **Écriture du YAML** — réécrire `profiles.yaml` entièrement, forme
   canonique :
   - en-tête « généré depuis `profiles/` », avec le rappel des clés ;
   - ordre des profils : `minimal` (socle) en tête, puis ordre
     alphabétique ;
   - clés d'un profil dans l'ordre : `description`, `default`,
     `hide_tools`, `includes` ;
   - `includes` dans l'ordre : `modules`, `skills`, `rules`, `settings`,
     `capabilities` ; une famille vide est omise.
6. **Contrôle de structure** — `./boilersuit profile list` doit passer
   sans erreur de parse, puis comparer profil par profil avec le relevé
   de l'étape 1 : toute différence de charge est **présentée** — et
   confirmée si elle n'a pas été demandée à l'étape 4. `./boilersuit
   profile info <nom>` donne le détail d'un profil douteux.
7. **Rapport** — résumer : profils créés ou modifiés, assets ajoutés ou
   retirés (avec les confirmations obtenues), et le diff du YAML. La
   règle `commits` s'applique ensuite : découpage et contenu validés
   avant tout commit.

## Garde-fous

- `profiles.yaml` ne s'édite jamais à la main : tout changement passe
  par un texte de profil, puis la génération.
- Un profil textuel à charge vide est valide : un profil peut n'être que
  procédure et masquage (comme `minimal`).
- La `description` du YAML reste courte : le détail vit dans « Quand
  l'utiliser », jamais dans le YAML.
- Ne jamais supprimer un profil textuel sans confirmation explicite.
- Une instance déjà installée rafraîchit sa charge par
  `boilersuit profile generate <projet>` : action humaine, la signaler
  quand la génération change la charge d'un profil.
