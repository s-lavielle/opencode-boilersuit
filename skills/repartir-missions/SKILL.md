---
name: repartir-missions
description: Répartit des missions entre plusieurs sessions OpenCode interactives — découpage validé avec l'utilisateur, création de vraies sessions indépendantes, ouverture de leurs onglets, missions envoyées, puis interrogation des sessions au besoin sans compte rendu formalisé. À utiliser quand l'utilisateur veut déléguer plusieurs missions en parallèle à des sessions distinctes, ou coordonner un groupe de sessions de travail.
---

# Répartition de missions sur plusieurs sessions interactives

Chaque « fille » est une **vraie session OpenCode** (propre historique,
propre contexte, onglet dédié) — jamais un sous-agent, jamais une
conversation simulée dans la session courante.

## Déroulé

1. **Découpage et accord** : identifier les missions (une par session) et
   proposer le découpage à l'utilisateur (outil `question` : périmètre
   de chaque mission, titre de chaque session). L'accord de l'utilisateur
   de la session mère est **obligatoire avant tout lancement de session
   interactive** : chaque session n'est créée et lancée qu'après son
   accord explicite, recueilli avec l'outil `question` si disponible
   (sinon question en texte — jamais une décision implicite). L'accord
   sur le découpage ne vaut que pour les missions présentées : toute
   session ajoutée ou modifiée en cours de route demande un nouvel
   accord.

2. **Contraintes par défaut des filles** :
   - agent classique `build` par défaut, **sans `parentID`** ;
   - `location` : le répertoire du projet courant ;
   - mission d'analyse ⇒ verrous `edit: deny` et `subagent: deny` + la
     consigne « lecture seule » ; mission de développement ⇒ pas de
     verrou `edit` ;
   - première phrase du prompt : « pas de profil. » (évite la question
     d'ouverture de profil) ;
   - consigne explicite : ne jamais utiliser de sous-agents ; consigne de
     ne modifier aucun fichier quand la mission est en lecture seule.

   **Agent et modèle — facultatifs**, à ne préciser que si la mission le
   mérite : sans ces champs, la fille hérite de l'agent `build` et du
   modèle du projet, ce qui suffit le plus souvent.

   - `"agent"` : un agent de l'instance (`opencode api get /api/agent`).
     `explore` = exploration en lecture seule, `plan` = planification en
     lecture seule, `build` = par défaut. Piège : `general` ne peut pas
     poser de questions — à éviter dès que la fille devra solliciter
     l'utilisateur ;
   - `"model"` : `{"providerID": "…", "id": "…"}`, un modèle configuré
     pour l'instance (providers du `opencode.jsonc`). L'API accepte un
     modèle inconnu **sans le valider** : vérifier sa disponibilité
     avant, l'échec ne survient qu'au premier tour.

3. **Création d'une session** — uniquement pour une mission couverte par
   l'accord de l'étape 1 :

   ```sh
   opencode api post /api/session --data '{
     "title": "<titre de la mission>",
     "agent": "build",
     "location": {"directory": "<répertoire du projet>"},
     "permissions": [
       {"action": "edit", "resource": "*", "effect": "deny"},
       {"action": "subagent", "resource": "*", "effect": "deny"},
       {"action": "read", "resource": "*", "effect": "allow"},
       {"action": "glob", "resource": "*", "effect": "allow"},
       {"action": "grep", "resource": "*", "effect": "allow"},
       {"action": "shell", "resource": "*", "effect": "allow"},
       {"action": "question", "resource": "*", "effect": "allow"}
     ]
   }'
   ```

   Garder les identifiants (`id`) renvoyés : ils servent partout après.

4. **Onglet dans le client graphique** (plugin `session-tabs`) :

   ```sh
   opencode api post /api/rpc/session-tabs/request \
     --data '{"input":{"sessionID":"ses_…","focus":false}}'
   ```

   Vérifier d'abord que le plugin est actif (`opencode api get
   /api/plugin`) : s'il est absent, le signaler et proposer son
   installation (`plugins/session-tabs/` du dépôt, puis
   `boilersuit asset generate <projet> --type module`). Sans lui, la
   session existe mais ne s'ouvre pas seule en onglet.

5. **Mission** : `opencode api post /api/session/<id>/prompt --data
   '{"text":"<mission>"}'`. L'appel répond dès l'acceptation du message ;
   le tour se déroule ensuite côté serveur.

6. **Suivi d'une fille** :
   - état : `GET /api/session/<id>/message` — le dernier message de type
     `idle` marque la fin d'un tour ;
   - dernière réponse : dernier message `assistant`, texte dans
     `content[].text` ;
   - questions humaines en attente : `GET /api/session/<id>/form` —
     **les laisser à l'utilisateur** (il répond dans l'onglet de la
     fille) ; une fille en attente d'une réponse humaine ne bloque ni la
     session principale ni les autres.

7. **Interroger une fille au besoin** : envoyer un `prompt` court
   (« Réponds en une phrase : … »), attendre l'`idle` suivant, lire la
   réponse. Aucun format de compte rendu imposé : la conversation des
   filles reste naturelle et consultable dans leurs onglets.

8. **État de groupe** : quand l'utilisateur demande où en est le
   travail, résumer en une ligne par session (mission, dernier état,
   question humaine éventuelle en attente). Pas de rapport formalisé
   sauf demande explicite.

## Rappels

- Aucune session interactive (création ou envoi de mission) sans accord
  explicite de l'utilisateur de la session mère — l'outil `question` est
  la voie privilégiée pour le recueillir.
- Ne jamais utiliser le mécanisme de sous-agents : les filles sont des
  sessions indépendantes, visibles dans le client graphique.
- Ne pas relancer une fille « au cas où » : interroger l'utilisateur en
  cas de doute sur une mission.
- Chaque fille consomme des tours de modèle : annoncer le nombre de
  sessions créées.
- Quand une fille attend une réponse humaine, le relais est chez
  l'utilisateur — ne jamais répondre à sa place, sauf demande explicite.
