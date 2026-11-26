# Gestion des évolutions

> Première rédaction : 2026-11-26 (passage des idées aux issues GitHub).

## En bref

Les idées d'évolution et les points restant à faire sont portés par les
**issues GitHub** du dépôt (`s-lavielle/opencode-boilersuit`). Ce qui est
abouti est archivé dans `CHANGELOG.md`. L'ancien réceptacle `IDEAS.md` a été
supprimé le 2026-11-26 ; l'ancien `BACKLOG.md` est devenu `CHANGELOG.md` le
même jour (il ne contenait plus que des entrées abouties).

## En détail

### Du côté des issues

- Une idée d'évolution devient une **issue GitHub** : titre descriptif, corps
  en sections `## Contexte` / `## Piste` (le pourquoi et le comment
  envisagé).
- Les issues **ne portent pas de numéro `IDEA-xxx`** : l'identifiant ne vit
  que dans `CHANGELOG.md`.
- Aucun label particulier pour l'instant.
- Une idée « parapluie » devient une **issue parent** avec ses **sous-issues**
  (ex. issue « Couverture du cycle de vie » et ses phases).

### Du côté de CHANGELOG.md

- Quand un point est abouti (réalisé ou abandonné), une entrée est archivée
  dans `CHANGELOG.md` § Historique : identifiant `IDEA-xxx` (unique dans le
  fichier, ordre d'arrivée conservé), statut `faite` / `abandonnée`, et une
  **note de réalisation** dans la piste (ce qui a été fait, les ajustements de
  périmètre).
- Le numéro de l'issue GitHub d'origine se note au champ **Ticket**.
- Les consignes d'usage et le gabarit d'entrée sont portés par `CHANGELOG.md`
  lui-même.

### Vérification de l'état réel

Une entrée annoncée comme réalisée ne l'est pas toujours : avant de clore un
point, vérifier le code (ex. 2026-11-26 : `requires.env` était déclaré mais
jamais vérifié, et l'invite de substitution n'avait pas été reformulée —
devenus les issues #10 et #14). Une idée n'est « faite » qu'après contrôle.
