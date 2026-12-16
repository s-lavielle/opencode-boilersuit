---
name: deleguer-session
description: Délègue une nouvelle demande à une session OpenCode dédiée — quand la demande s'écarte du sujet de la session courante ou qu'un contexte léger est à préserver, propose le relais à l'utilisateur, transmet le contexte utile à la nouvelle session, ouvre son onglet, puis clôt la session courante. À utiliser quand une session estime qu'une demande de l'utilisateur vaudrait mieux être traitée dans une session distincte, ou quand l'utilisateur demande de déléguer la suite du travail.
---

# Passage de relais vers une session dédiée

La nouvelle session est **autonome** : une fois le contexte passé, elle
vit sa vie. Aucune information ne doit transiter en retour vers la
session d'origine — le but est précisément de préserver un contexte
léger des deux côtés.

## Déroulé

1. **Détection** — les cas sont ceux de la règle `delegation-sessions` :
   - **doit proposer** quand la demande nécessite des outils, des modules
     ou des compétences que le profil actif ne charge pas (profil
     inadapté) ;
   - **doit proposer** quand la demande s'écarte du sujet de la session
     courante (autre périmètre, autre livrable, autre projet) et que la
     session est de taille importante (contexte déjà chargé) ;
   - **peut proposer** quand la demande s'écarte du sujet dans une
     session encore légère : seulement quand le bénéfice (contexte
     léger, parallélisme) est clair.
   Hors des cas obligatoires, ne pas proposer systématiquement.

2. **Accord de l'utilisateur** (outil `question` si disponible, sinon
   question en texte) : « Cette demande mérite une session dédiée pour
   préserver un contexte léger. Déléguer à une nouvelle session ? » —
   choix : **Déléguer** / **Traiter ici**.

   Cet accord est **obligatoire avant tout lancement de session
   interactive** : sans « Déléguer » explicite de l'utilisateur de la
   session mère, ne rien créer ni lancer. Un accord ne vaut que pour la
   demande présentée : un périmètre différent demande un nouvel accord.

3. **Sur « Traiter ici »** : traiter la demande dans la session
   courante, comme d'habitude.

4. **Sur « Déléguer »** — l'accord de l'étape 2 est acquis :
   1. **Créer la session** — sans `parentID` (session indépendante,
      jamais une sous-session), `location` = répertoire du projet :

      ```sh
      opencode api post /api/session --data '{
        "title": "<titre de la demande déléguée>",
        "agent": "build",
        "location": {"directory": "<répertoire du projet>"}
      }'
      ```

      Les champs `agent` et `model` sont **facultatifs** : sans eux, la
      session prend l'agent `build` et le modèle du projet — ce qui
      suffit le plus souvent. `agent` choisit un agent de l'instance
      (`opencode api get /api/agent` — attention, `general` ne peut pas
      poser de questions), `model` un modèle configuré
      (`{"providerID": "…", "id": "…"}`, à vérifier avant : l'API accepte
      un modèle inconnu sans le valider).

   2. **Transmettre le contexte** en UN message de démarrage complet :
      la demande de l'utilisateur telle qu'elle a été formulée, plus les
      éléments utiles (décisions déjà prises, liens, contraintes,
      emplacements à connaître). Commencer par « pas de profil. » si la
      session ne doit pas être interrogée sur son profil. Un condensé
      suffit : ne pas dupliquer l'historique de la session d'origine,
      ne jamais transmettre de secrets.

   3. **Ouvrir son onglet** (plugin `session-tabs`, voir le skill
      `repartir-missions` pour la vérification du plugin) :

      ```sh
      opencode api post /api/rpc/session-tabs/request \
        --data '{"input":{"sessionID":"ses_…","focus":true}}'
      ```

   4. **Ne pas attendre sa fin** : elle est autonome. L'onglet est chez
      l'utilisateur ; c'est là qu'il la suit et répond si elle lui pose
      des questions.

   5. **Clore la session courante** : skill `fin-session` (la demande
      courante est terminée — le relais est fait).

## Rappels

- La session déléguée reçoit la demande **initiale** de l'utilisateur :
  la relayer fidèlement, sans la reformuler dans un autre sens.
- Ne jamais faire de la nouvelle session une sous-session : pas de
  `parentID`, pas de rapport de retour vers la session d'origine.
- Si l'utilisateur refuse le relais, oublier l'idée : ne pas la
  re-proposer à chaque message.
- Jamais de lancement de session sans l'accord explicite de
  l'utilisateur de la session mère (outil `question` si disponible) :
  la création de la session et l'envoi de la demande ne se font qu'après
  cet accord.
