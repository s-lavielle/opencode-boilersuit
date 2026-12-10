---
name: generer-profils
description: Compose le catalogue profiles.yaml à partir des descriptions textuelles de profiles/ — déduction de la charge de session, recoupement avec les assets disponibles, confirmation interactive des choix douteux. À utiliser quand un profil textuel est créé ou modifié, ou quand l'utilisateur demande de créer, composer ou revoir un profil de session.
---

# Composition des profils de session

`profiles/` est la source de vérité : un Markdown par profil, simple
description du travail qu'il porte. `profiles.yaml` n'en est **pas une
transcription** : il est **déduit**. L'agent comprend ce que le profil
demande, le recoupe avec les briques disponibles et compose la charge de
session **la plus juste possible** — ni large par défaut, ni insuffisante
: chaque asset a un coût de contexte, payé à chaque appel LLM.

## Ce que la tâche demande

Trois gestes, dans cet ordre :

- **Comprendre** — lire le texte du profil : quel travail, quels moments,
  quelles activités, quelles limites. Le texte parle du travail, jamais
  des assets ;
- **Recouper** — confronter cette lecture aux briques du dépôt :
  catalogues de règles, skills, modules et fragments de settings, leurs
  compétences et leurs **dépendances**. Un asset listé tire les siennes
  (moteur `tools/deps/`) : ne pas prévoir ce que la dépendance apportera
  déjà ;
- **Synthétiser** — retenir la couverture la plus juste, arbitrer quand
  plusieurs briques couvrent le même besoin, et confirmer avec
  l'utilisateur ce qui reste douteux.

## Déroulé

1. **Relevé de référence** — `./boilersuit profile list`, `profile info
   <nom>`. Pour un profil existant, la charge en place est un point de
   départ, **pas une vérité** : c'est le texte qui décide.
2. **Lecture des textes** — `profiles/*.md` (convention :
   `profiles/README.md`). Pour un profil **nouveau**, rédiger d'abord sa
   description textuelle d'après la demande, puis continuer ici.
3. **Recoupement** — inventaire des briques disponibles
   (`./boilersuit asset list`, `asset info <nom>`, catalogues `rules/`,
   `skills/`, `modules/`, `settings/`) : compétences plutôt que modules
   nommés quand c'est possible ; inconnus, en attente et dépendances
   non satisfaites signalés.
4. **Déduction et composition** — pour chaque profil, retenir :
   - `description` : courte, synthétisée du texte (sa première phrase
     s'y prête) ;
   - `default : true` seulement si le texte dit qu'il est le socle
     d'ouverture ;
   - `hide_tools` : les outils qui ne servent pas à ce travail, masqués
     pour alléger la session (repères : génération d'images, `models` et
     resources MCP ne servent jamais ; worktrees et `session_move` ne
     restent visibles que là où le travail se fait dans des worktrees) ;
   - `includes` : les briques **justifiées par le texte**
     (`modules`/`capabilities`, `skills`, `rules`, `settings`).
5. **Doutes → confirmation interactive** — l'outil `question`, **par
   lots** (une question à choix multiples par famille de doutes, jamais
   une question par asset) :
   - un besoin du texte couvrable de plusieurs façons — quelle brique
     retenir ?
   - une brique faiblement justifiée par le texte — la garder, l'ôter,
     ou enrichir le texte si l'activité manque vraiment ?
   - un profil existant dont la charge déduite diffère de la charge en
     place — valider la différence ?
   - un besoin sans couverture dans les catalogues — asset à créer, ou
     périmètre assumé ?
   Ne jamais trancher seul un ajout ou un retrait d'asset.
6. **Écriture du YAML** — réécrire `profiles.yaml` entièrement, forme
   canonique :
   - en-tête « généré depuis `profiles/` », avec le rappel des clés ;
   - ordre des profils : `minimal` (socle) en tête, puis ordre
     alphabétique ;
   - clés d'un profil dans l'ordre : `description`, `default`,
     `hide_tools`, `includes` ;
   - `includes` dans l'ordre : `modules`, `skills`, `rules`, `settings`,
     `capabilities` ; une famille vide est omise ; listes en forme bloc
     uniquement (le parseur YAML minimal refuse les listes en ligne).
7. **Contrôle et présentation** — `./boilersuit profile list` passe sans
   erreur de parse. Puis présenter, profil par profil, la charge retenue
   **et sa justification** (« ce texte demande X → briques Y ») et toute
   différence avec la charge précédente. L'objectif est une charge
   **juste** : dire quand un profil paraît surchargé ou insuffisant au
   regard de son texte.
8. **Rapport** — profils composés, choix confirmés, diff du YAML. La
   règle `commits` s'applique ensuite (découpage et contenu validés).

## Garde-fous

- `profiles.yaml` ne s'édite jamais à la main : tout changement passe
  par un profil textuel, puis la composition.
- Un texte vague donne une charge discutée : les doutes se confirment,
  ils ne se devinent pas.
- Ne jamais inventer une brique qui n'existe pas.
- Ne jamais supprimer un profil textuel sans confirmation explicite.
- Une instance déjà installée rafraîchit sa charge par
  `boilersuit profile generate <projet>` : action humaine, la signaler
  quand la composition change la charge d'un profil.
