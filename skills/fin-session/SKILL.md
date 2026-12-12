---
name: fin-session
description: Clôture la demande en cours quand la session est achevée et qu'il n'y a plus rien à faire : marque la fin de sujet dans le titre (checkmark), pose la question « autre demande » ; la réponse « Non » déclenche systématiquement les opérations de fin de session (sauvegardes de contexte et de knowledge proposées puis exécutées) avant de confirmer la fin — un « Non » hors de cette question ne déclenche rien.
---

# Fin de session : question « autre demande », clôture sur « Non »

## Quand l'invoquer

Quand la demande est achevée et qu'il n'y a plus rien à faire : le
parcours type de la session est intégralement **traité ou refusé** par
l'utilisateur — plan (optionnel), implémentation, commit, merge —
et le rapport de vérification a été donné. La production de la session y
est **réglée** (règle `cloture-session-developpement`) : commitée — et
poussée quand `origin` existe — le lot livré (mergé dans la branche de
travail) ou son sort tranché avec l'utilisateur — ou refusée explicitement.

Tous ces points étant vus, et soit effectués soit refusés, rien ne reste
à faire : c'est le moment de clore.

Ne pas l'invoquer tant qu'un point du parcours reste en attente. Ne pas
s'en servir pour remplacer le rapport de vérification. Les skills
`sauve-context` / `maj-knowledge` ne s'exécutent pas d'eux-mêmes ici :
ils sont **proposés** à l'utilisateur (étape 2), jamais supposés acquis.

## Étape 0 — Production réglée, puis checkmark du titre

**Contrôle de complétude** d'abord (règle
`cloture-session-developpement`) : `git status --short` ne montre aucune
production de session, le commit est présent sur la branche travaillée,
l'écart `HEAD` / `origin/<branche>` est vérifié quand `origin` existe, et
le sort du lot est tranché avec l'utilisateur (mergé dans la branche de
travail, ou différé/abandonné sur sa décision). Ce qui traîne se
**règle** d'abord — commit (découpage et contenu validés : règle
`commits`), push (canal de livraison, branche explicite), synchronisation
du checkout, livraison du lot (si et où merger : décision de
l'utilisateur) — ou reçoit un **refus explicite** de l'utilisateur, qui
vaut décision.

Puis poser la checkmark « ✓ » du titre — `opencode.session_rename`
(marqueur, cas particuliers et retrait : règle `titre-session.md`).
Quelle que soit la suite (« Non », nouvelle demande, absence de réponse),
le statut de l'onglet est déjà juste.

## Étape 1 — Question pivot « autre demande »

Appeler l'outil `question` avec une seule question :

- **question** : « La session semble terminée. Avez-vous une autre
  demande ? » ;
- **deux choix** :
  - « Autre demande » — la zone de saisie libre sert à décrire la
    nouvelle demande, en lien avec cette session ;
  - « Non » — clore la session : déclenche les opérations de fin de
    session (étape 2).

## Étape 2 — Sur « Non » : opérations de fin de session

La réponse « Non » **déclenche systématiquement** les opérations de fin
de session, dans cet ordre :

1. **Checkmark** : s'assurer qu'elle est posée (étape 0) ; la poser si ce
   n'est pas le cas.
2. **Sauvegardes en attente** — les proposer, puis les exécuter si elles
   sont acceptées. Une sauvegarde est **en attente** si les deux
   conditions tiennent :
   - son skill est **disponible** dans la session : `sauve-context`
     (contexte de session) et/ou `maj-knowledge` (knowledge du projet) ;
   - elle n'a **ni été faite ni refusée** depuis le début de la session —
     après une nouvelle demande, une sauvegarde antérieure ne couvre plus
     le travail nouveau : elle redevient en attente.

   Pour `sauve-context`, n'ajouter la proposition que si un ticket GitLab
   est identifié pour la session : sans ticket, le skill est
   inapplicable.

   S'il y a quelque chose à proposer, appeler l'outil `question` avec
   **une question par sauvegarde proposée**, chacune avec les choix
   « Oui » et « Non » :

   - « La demande est achevée. Voulez-vous sauvegarder le contexte de la
     session (skill `sauve-context`) ? » ;
   - « La demande est achevée. Voulez-vous mettre à jour la knowledge du
     projet (skill `maj-knowledge`) ? »

   Pour chaque « Oui », exécuter le skill correspondant dans la foulée.
   Un « Non » vaut refus : ne plus re-proposer cette sauvegarde de la
   session.

   Le déclenchement est **idempotent** : « systématique » garantit la
   complétude, pas la répétition — ce qui est déjà fait ou refusé n'est
   pas re-proposé.
3. **Confirmation de fin** : annoncer que la session est terminée — la
   production est réglée (contrôle de l'étape 0). Cela vient **après**
   les propositions ci-dessus : les deux opérations (checkmark,
   sauvegardes) sont toujours traitées avant que la fin de session soit
   considérée acquise.

## Autres réponses

- **« Autre demande » avec texte** (zone libre) : traiter la nouvelle
  demande dans le cadre de cette session — premier geste du nouveau
  sujet : retirer la checkmark du titre (règle `titre-session.md`) — puis
  refaire ce skill à l'issue : le cycle se referme de la même façon, les
  sauvegardes redevenues en attente étant re-proposées lors du prochain
  « Non ».
- **« Autre demande » sans texte** : demander quelle est la nouvelle
  demande.
- **Pas de réponse** : la question reste ouverte, c'est le marqueur de
  fin — ne rien relancer, ne rien entreprendre.

## Fallback : « Non » hors de la question pivot

Le déclenchement automatique ne vaut **que** pour le « Non » explicite
donné à la question pivot de ce skill, quand la demande courante est
achevée. Partout ailleurs — « Non » en conversation, réponse à une autre
question, demande encore en cours — c'est une réponse ordinaire : rien ne
se déclenche.

Si la clôture se joue **hors skill** (« la session est terminée »,
« ne fait plus rien », refus de le jouer) : le contrôle de complétude
s'applique aussi (étape 0), puis poser la checkmark (règle
`titre-session.md`) et proposer les sauvegardes restantes, puis confirmer
la fin — le même enchaînement que l'étape 2. Si un « Non » est reçu alors
que la question pivot n'a pas été posée dans ce contexte, ne rien clore :
si la fin de session est visée, enclencher ce skill normalement.

## Pourquoi

« Avez-vous une autre demande ? » est la dernière question posée à
l'utilisateur : y répondre « Non » doit suffire à faire tout le reste.
Déclencher les opérations de fin de session sur ce « Non » — plutôt que
de les faire avant et de laisser la question en suspens — évite les
clôtures à moitié faites (sauvegarde oubliée, titre non marqué). La
question pivot est toujours posée en fin de session : le déclenchement
systématique y est sûr ; le fallback couvre les « Non » hors contexte et
les clôtures constatées hors skill.
