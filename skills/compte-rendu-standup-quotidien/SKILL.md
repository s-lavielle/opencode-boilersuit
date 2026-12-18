---
name: compte-rendu-standup-quotidien
description: Prépare le support du stand-up meeting à partir de l’activité quotidienne de l’utilisateur : collecte GitLab (commits, MR, notes de tickets) et mails (envoyés et reçus), isole ce qui relève du projet, regroupe les événements par thématique dans l’ordre chronologique et référence chaque ticket par un lien vers la forge. À utiliser quand l’utilisateur prépare son stand-up ou demande un compte rendu de son activité quotidienne.
---

# Compte rendu d'activité quotidienne — support de stand-up

## En bref

Le livrable est le **support oral du stand-up** : ce que l'utilisateur a fait
la veille, organisé pour être présenté en quelques minutes.

Pour la période demandée (par défaut : la veille) :

1. collecter l'activité GitLab de l'utilisateur (commits, MR, notes de tickets) ;
2. collecter ses mails (reçus **et** envoyés) et isoler ceux qui relèvent du projet ;
3. rattacher chaque événement à son ticket quand il est déductible ;
4. regrouper par **thématique** (la principale d'abord), **ordre chronologique**
   à l'intérieur de chaque thématique, mails et événements GitLab mélangés ;
5. conclure par un **fil rouge** (2-3 lignes), puis les **points à porter au
   stand-up** : livraisons, attentes en cours, blocages.

## En détail

### 1. Périmètre

- Période : celle demandée ; par défaut la veille du jour courant, heure
  locale du projet.
- Utilisateur : l'identité Git (`git config user.name`) et le compte
  GitLab (`whoami`) — le compte rendu porte sur **son** activité.
- Périmètre projet : les tickets et mails du projet de la session
  (settings `repository.gitlab.*`). Un sujet d'un autre projet ne s'y
  rattache pas (règle périmètre de session).

### 2. Collecte GitLab (MCP `zereight/mcp-gitlab`)

- `list_commits` sur la période, auteur = l'utilisateur ;
- `list_merge_requests` (tous états) mis à jour sur la période : retenir
  celles qu'il a créées, mergées, ou revues (ses notes) ;
- pour chaque ticket impliqué : `list_issue_discussions` (paginer) et les
  notes de l'utilisateur sur la période ;
- conserver pour chaque ticket son **titre exact** et son `web_url` (utiles
  pour les références) — jamais les reformuler de mémoire.

### 3. Collecte des mails (MCP `zedong-peng/imap-draft-mcp`)

- `search` sur la période dans `INBOX` et dans le dossier `Sent` (les dates
  peuvent être en UTC : ramener à l'heure locale avant de trancher le jour) ;
- `read` les candidats pour en déduire le sujet et le ticket rattaché ;
- isoler ce qui relève du projet : correspondants des settings (`people`),
  mentions du projet, numéros de tickets, sujets métier ;
- le reste (spam, outillage interne, agenda, personnel) : signalé en une
  ligne « hors projet », jamais détaillé.
- Si le module `zedong-peng/imap-draft-mcp` n'est pas chargé : le dire et proposer un
  changement de profil (ex. `developpement`) ; à défaut, s'appuyer sur les
  échanges déjà tracés dans GitLab.

### 4. Rattachement aux tickets

- **Chaque événement porte son ticket** quand il est déductible : mention
  `#N` (commit, MR, note), fil « Ticket N/M » d'un mail, contenu métier.
- Une couverture multi-tickets d'un même événement (ex. fil « Ticket 57/7 »)
  se découpe par contenu, un volet par thématique.
- Déduction incertaine : le dire plutôt qu'inventer. Aucun ticket
  déductible : marquer « sans ticket ».

### 5. Mise en forme

Une section par thématique, la plus importante d'abord ; à l'intérieur,
tableau chronologique **sans distinction de type** :

```markdown
## 🎯 Thématique 1 — <intitulé> — [#N|<titre exact>](<url>) *(thème principal)*

| Heure | Événement |
|---|---|
| 08:56 | **Mail reçu** (expéditeur) : <contenu> |
| 12:26 | **Merge de la MR !433** « <titre> » dans `main` |
```

- Événements mélangés : mails (reçu/envoyé), commits, MR, notes de ticket ;
  le type est dans la formulation de l'événement, pas dans sa place.
- Un événement qui franchit minuit est daté du jour réel (ex. `01:39 (J+1)`).
- Terminer par le **fil rouge** : le thème dominant de la période, ce qui l'a
  déclenché et ce qui a été livré, les thèmes secondaires en une phrase.

### 6. Points à porter au stand-up

Après le fil rouge, faire ressortir ce qui mérite d'être dit à l'oral, en
une ligne par point :

- **Livré / prêt à valider** : ce qui est terminé ou mergé ;
- **En cours / attendu** : ce qui attend une réponse (client, revue,
  déploiement) ;
- **Bloqué / à surveiller** : les points qui freinent ou demandent une
  décision (ex. alerte sécurité à traiter).

Rester factuel : ces points sont tirés des événements ci-dessus, jamais
inventés. S'il n'y a rien dans une catégorie, ne rien écrire.

### 7. Références de tickets — obligatoire

Toute référence à un ticket est un lien vers l'issue dans la forge
(règle `style-doc`), jamais le numéro seul :

    [#<numéro>|<titre exact>](<web_url>)

- `<titre exact>` et `<web_url>` viennent du ticket lu via le MCP — jamais
  reformulés, jamais inventés (y compris leurs coquilles) ;
- URL introuvable ou référence incertaine : le dire plutôt que produire une
  référence fausse.

### 8. Sortie

- Produire la synthèse dans la réponse, prête à être présentée au stand-up.
- Proposer ensuite un format de diffusion si utile : mail de point
  d'avancement (brouillon `zedong-peng/imap-draft-mcp.draft`, jamais d'envoi automatique)
  ou note GitLab sur le ticket concerné.
