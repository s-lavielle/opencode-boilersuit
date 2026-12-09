---
name: tickets-non-livres
description: Liste les tickets GitLab portés par des commits présents sur la branche principale mais pas encore en production — comparaison au dernier tag réellement déployé en prod, contenus déjà livrés exclus par équivalence de patch — avec l'état et le milestone de chaque ticket (homogénéité des milestones contrôlée et divergences signalées) ; les merge requests sans ticket identifié sont regroupées en MR orphelines, avec des suggestions de rattachement. À utiliser quand l'utilisateur veut savoir ce qui est sur main mais pas encore livré en production, ou ce qui reste à livrer.
---

# Tickets sur main non encore livrés en production

Répond à la question : « qu'est-ce qui est sur `main` mais pas encore en
production ? » sous forme de **tickets**, pas de commits bruts.

## Pourquoi ce n'est pas un simple `git log <tag>..main`

Le tag livré n'est pas forcément un ancêtre de la branche principale : selon
le modèle de livraison (cherry-pick sur une branche de release, rebase,
backport…), le même contenu arrive en production sous un **commit différent**.
La comparaison par ancestralité git compte alors ces commits à tort comme
« non livrés ». Le modèle de livraison ne se présume pas : la procédure s'y
affranchit en filtrant par **équivalence de patch** (`git cherry`), jamais par
simple `git log`.

Autre piège : le dernier tag *créé* n'est pas forcément le dernier tag
*déployé*. C'est le déploiement qui fait foi.

## Déroulé

1. **Dernier tag livré en production** — MCP `gitlab.list_deployments`
   (`project_id` = `repository.gitlab.project_id` des settings, environnement
   de production — `prod`, `production`… : `list_environments` le trouve — ,
   `status: success`, tri `updated_at` décroissant) : le premier résultat est
   le dernier déploiement réussi. Retenir son `ref` (le tag), son `sha` et sa
   date.

2. **Commits candidits** — `git log <tag>..<branche principale>` (branche des
   settings, `conventions.default_branch` ; ex. `origin/main`). Noter la date
   de la ref distante locale : sans accès fetch (souvent le cas en
   conteneur), la liste s'arrête au dernier état connu — le signaler.

3. **Filtrage par patch** — `git cherry -v <tag> <branche>` :
   - `-` : équivalent déjà dans le tag (contenu déjà livré, quel que soit le
     chemin de portage) → **exclure** ;
   - `+` : réellement absent de la production → **garder**.
   Si le tag est posé sur une branche divergente (branche de release),
   contrôle complémentaire : seuls les commits empilés au-dessus du
   merge-base y sont des portages (`git log --first-parent <tag>` +
   `git merge-base <tag> <branche>`) ; ils doivent correspondre aux `-` de
   `git cherry`.

4. **Regroupement par ticket** — extraire les références `#\d+` des sujets
   des commits `+`, regrouper les commits par ticket. Les commits sans
   référence trouvée sont des **commits orphelins** : les mettre de côté, ils
   sont traités à l'étape suivante (MR orphelines).

5. **MR orphelines et rattachement** — pour chaque commit orphelin, retrouver
   la **merge request** qui l'a introduit :
   - `git log --merges --ancestry-path --reverse <sha>..<branche> | head -1` :
     le premier merge sur le chemin du commit vers la branche ; son sujet
     nomme la branche source (`Merge branch '<source>' into '<cible>'`) ;
   - à défaut, côté GitLab, les MR associées au commit.
   Regrouper les commits par MR, puis deux cas :
   - la MR identifie un ticket (branche `<ligne>/<ticket>-…`, autre commit de
     la MR portant la référence, description de la MR) : le commit orphelin
     **rejoint la ligne de ce ticket** dans le tableau principal — ce n'est
     pas une suggestion ;
   - sinon c'est une **MR orpheline** : tenter de la rattacher à un ticket :
     - référence dans le nom de branche, le titre ou la description de la MR
       → **indice fort** ;
     - recherche des tickets proches (mots-clés du titre ou du sujet des
       commits, `list_issues` avec `search` — attention, il renvoie un
       tableau nu, pas `{issues: […]}`) → **indice faible**, à confirmer.
   Les raccords trouvés restent des **suggestions** : les proposer dans le
   tableau des MR orphelines, ne jamais les appliquer (aucune modification de
   MR ni de ticket sans accord de l'utilisateur). Sans aucun ticket trouvé,
   proposer la **création** d'un ticket plutôt que de laisser une MR sans
   suivi.

6. **Détail des tickets** — MCP `gitlab.get_issue` pour chaque ticket, en
   parallèle : titre, état, labels d'avancement, **milestone**. Contrôler
   l'**homogénéité des milestones** : normalement tous les tickets partagent
   le même. Toute divergence est signalée ; les tickets qui semblent erronés
   (hors milestone majoritaire, sans raison visible comme un ticket déjà clos
   sur une livraison antérieure) se voient proposer une **correction**
   (alignement sur le milestone attendu) — jamais appliquée sans accord.

7. **Restitution** — un tableau : ticket (lien), titre, état, milestone,
   commits non livrés. **Le tableau des MR orphelines vient après le tableau
   principal**, jamais dedans : MR (lien), commits concernés, ticket suggéré
   avec l'indice qui l'a fait trouver et sa force (fort / faible), sinon
   « à rattacher » ou « ticket à créer ». Signaler toute **divergence de
   milestone** et les corrections proposées. Puis les réserves. Préciser le
   périmètre analysé (tag de référence, plage, date de la ref).

## Réserves à toujours signaler

- **Patch, pas contenu** : un portage modifié (squash, adaptation) échappe à
  `git cherry` ; croiser avec l'historique de la branche de release.
- **Fraîcheur de la ref** : `origin/<branche>` peut être en retard sur le
  dépôt distant si le fetch est indisponible.
- **Postulat** : la production tourne sur le dernier déploiement `success`
  de l'environnement de production.

## Sortie attendue

Un tableau « ce qui est sur main et pas encore en production » : une ligne
par ticket (avec milestone). Puis, **après le tableau**, le tableau des
**MR orphelines** — MR sans ticket identifié, avec les tickets suggérés,
l'indice de chaque suggestion et sa force (une suggestion n'est jamais
appliquée d'office). Le cas échéant, les **divergences de milestone** avec
les corrections proposées. Puis les réserves. Si l'utilisateur veut exporter
la liste, proposer le répertoire d'échange ou un commentaire de ticket —
jamais écrire dans le dépôt sans accord.
