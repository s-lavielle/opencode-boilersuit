---
name: maj-knowledge
description: Met à jour la documentation de <projet>/agent/knowledge/ (business et project) à partir des informations pertinentes collectées pendant la session. À déclencher en fin de session, ou quand l'utilisateur demande de vérifier ou de mettre à jour la knowledge du projet.
---

# Mise à jour de agent/knowledge/

## Objectif

Confronter les informations pertinentes collectées pendant la session aux
documentations existantes, puis ajouter ce qui manque et corriger ce qui a
changé.

Deux destinations :

- `<projet>/agent/knowledge/business/` : notions métier, lisibles par le
  client, les développeurs et les agents.
- `<projet>/agent/knowledge/project/` : documentation fonctionnelle et
  technique, destinée aux développeurs et aux agents uniquement.

`<projet>` est la racine du projet courant (OPENCODE_PROJECT).

## Étape 1 — Inventorier l'existant

 Liste les fichiers des deux répertoires, puis lis-les intégralement :

    <projet>/agent/knowledge/business/
    <projet>/agent/knowledge/project/

Crée les répertoires manquants si nécessaire. S'ils sont vides ou absents,
considère que toute information pertinente de la session est à créer.

## Étape 2 — Extraire les informations pertinentes de la session

Parcours mentalement tout ce qui a été appris, décidé ou confirmé pendant la
session, et classe chaque information :

Vers `business/` (notions métier) :

- définitions et concepts métier du domaine du projet ;
- règles de gestion, cas d'usage, parcours métier ;
- vocabulaire métier, correspondances métier ↔ technique.

Vers `project/` (fonctionnel et technique) :

- fonctionnalités du projet et comportements attendus ;
- architecture, structure des répertoires, modules ;
- commandes utiles, configuration, environnements ;
- conventions techniques, choix de conception validés.

## Étape 3 — Classer chaque information

Pour chaque information extraite, détermine :

- **absente** → à créer dans un fichier dédié ou existant par thème ;
- **à corriger** → contredit ou précise ce qui est déjà documenté ;
- **déjà couverte** → ne rien faire ;
- **hors périmètre** → ignorer.

Hors périmètre (n'entre JAMAIS dans knowledge) :

- avancement de la session, ressentis, méthodologie de travail → c'est le
  rôle du skill `sauve-context` ;
- secrets, tokens, identifiants sensibles ;
- informations non validées, suppositions, hypothèses non confirmées par
  l'utilisateur ou par le code.

## Étape 4 — Appliquer les changements

- Mets à jour les fichiers existants plutôt que d'en créer un nouveau :
  un fichier par thème, regroupe les informations liées.
- Crée un nouveau fichier uniquement pour un thème nouveau. Nomme-le en
  minuscules avec des tirets, par exemple `gestion-commandes.md`.
- Style : factuel, structuré avec des titres de sections, sans jargon
  interne dans `business/`. Daté utilement si l'information peut évoluer.
- N'invente jamais : seules les informations réellement collectées pendant
  la session (ou déjà présentes dans le code) sont documentées.
- Ne duplique pas un même contenu dans les deux répertoires : `business/`
  pour le quoi et le pourquoi métier, `project/` pour le comment technique.

Si l'utilisateur a demandé uniquement une **vérification** (sans mise à
jour), t'arrête à cette étape : présente le plan des ajouts / corrections
proposés et attends son accord avant d'écrire.

Sinon, applique directement les changements.

## Étape 5 — Promouvoir les leçons récurrentes

Les frictions consignées par `sauve-context` (section « Frictions &
corrections ») ne restent pas des notes. Règle de promotion : le même
problème deux fois, ou 2 à 3 déblocages humains sur le même thème, devient
une proposition concrète —

- comportement récurrent à corriger → une règle ;
- bug ou incident répété → un test de non-régression (avec sa docstring
  « pourquoi », voir `pourquoi.md`) ;
- contrôle mécaniquement détectable → un check.

Les corrections de cas particuliers vont dans un errata
(`agent/knowledge/project/errata.md`) et ne deviennent un principe général
qu'après ratification explicite par une personne : le GC propose, l'humain
ratifie. Présente la proposition dans le compte rendu ; n'écris le principe
général qu'après accord. Ce qui concerne les guides d'opencode-boilersuit hors
de portée se signale (règle `entretien-guides.md`), sans rien modifier.

## Étape 6 — Rendre compte

Présente à l'utilisateur, de façon concise :

- les fichiers créés ;
- les fichiers mis à jour, avec la nature du changement ;
- les promotions proposées (règle, test, check) et leur état : proposée ou
  ratifiée ;
- les informations ignorées et pourquoi (hors périmètre / déjà couvertes).

Si rien n'était à faire, dis-le explicitement : ne crée ni ne modifie aucun
fichier pour rien.
