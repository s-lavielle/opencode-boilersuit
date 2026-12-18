---
name: preparer-point-hebdo-client
description: Prépare le document de travail du point hebdomadaire client (bilan de la semaine écoulée, semaine à venir, points à trancher, suivi des échéances) à partir de GitLab, du wiki CR client et des informations fournies par l'utilisateur. À utiliser quand l'utilisateur prépare son point hebdomadaire client.
---

# Préparation du point hebdomadaire client

## Objectif

Produire un document de travail (markdown) pour le point hebdomadaire avec le
client : bilan de la semaine écoulée, semaine à venir, points à trancher et
suivi de l'avancement vs les échéances convenues. Le document est destiné à
être annoté par l'utilisateur avant la réunion.

## Fenêtre de reporting

Le point a lieu un jour fixe (en pratique : le jeudi). Chaque bilan couvre du
jour de point précédent au jour de point courant, inclus.

Un événement peut donc légitimement apparaître dans deux comptes rendus
consécutifs : c'est acceptable, ne rien « dédoublonner » de force.

Ne pas écrire cette convention dans le document : elle est destinée à
l'agent, pas au compte rendu.

## Collecte (avant rédaction)

Croiser systématiquement plusieurs sources, et signaler ce qui reste
inaccessible :

- **GitLab** (MCP zereight/mcp-gitlab) : tickets et MR mis à jour dans la fenêtre
  (livraisons, fermetures, tickets en cours, en recette / « To test »),
  releases/tags récents, milestone en cours. Lire les discussions des tickets
  clés pour retrouver les retours client et les questions ouvertes.
- **Wiki CR-Réunion-client** du projet : échéances convenues avec le client,
  décisions des ateliers, actions attendues (avec responsables).
- **Informations détenues par l'utilisateur** : événements commerciaux,
  verbatims de mails, retours hors GitLab. Lui demander ou exploiter ce qu'il
  fournit — et ne jamais inventer ce qui n'est dans aucune source.
- **Sécurité** : si des incidents de sécurité sont en cours, vérifier les
  derniers avis publiés (recherche web) avant la réunion.

## Structure du document

Ordre de référence — l'utilisateur peut le réorganiser à sa guise :

1. **Événements** : livraison de version, événement contractuel, lancement de
   recette… les faits marquants de la semaine.
2. **Livraisons** : regroupées par destination (production / préprod-recette).
3. **Incidents de la semaine** : sous-sections « Sécurité » et « Remontés par
   le client ».
4. **Suivi spécifique** : le dossier en cours (ex. grand chantier de
   souscription) avec l'avancement des points bien cadrés.
5. **Semaine à venir** : livraisons attendues, déploiements, développements.
6. **Points à trancher / attendus du client** : validations en attente,
   décisions ouvertes, blocages.
7. **Suivi de l'avancement vs échéances** : tableau reprenant la planification
   convenue (démarche, livraison, recette, MEP, état constaté).
8. **Limites de la synthèse** : ce qui n'a pas pu être vérifié, à recouper.

## Références de tickets et de MR

- Chaque référence #xxx devient un lien GitLab dont le libellé est « #xxx :
  titre du ticket », avec le titre exact du ticket — jamais de nom court ni de
  reformulation en libellé, pas de doublon de nom à côté du lien.
- Même chose pour les MR : « !xxx : titre de la MR ».
- URL issues du web_url renvoyé par l'API (…/-/work_items/{iid} ou
  …/-/issues/{iid}, …/-/merge_requests/{iid}).
- Échapper les crochets des titres dans le libellé markdown : \[ et \].

## Rédaction

- Formulations commerciales neutres pour tout ce qui touche au contractual :
  pas de montants, pas d'outils ni de documents commerciaux internes ; parler
  de « périmètre transmis » et « validé par le client ».
- Ton orienté client : faits, dates, états ; les zones d'ombre vont dans
  « Limites », jamais comblées par des suppositions.
- Les conventions de travail de l'agent (fenêtre glissante, organisation
  interne) ne figurent pas dans le document.

## Travail itératif avec l'utilisateur

- Déposer le document dans le répertoire d'échange du projet (réglage
  `conventions.exchange_dir`, défaut `tmp`), en le signalant : il est fait pour
  être annoté.
- Annotations [! commentaire ] : les traiter (chercher l'information demandée,
  l'intégrer au texte, retirer l'annotation), puis rendre compte de ce qui a
  été fait et de ce qui n'a pas pu l'être.
- Corrections directes de l'utilisateur : les prendre en compte sans les
  écraser ; signaler les coquilles ou incohérences (ex. numérotation, inversion
  de tickets) plutôt que de les corriger en silence.
- Après chaque modification, proposer les ajustements restants et attendre son
  retour.
