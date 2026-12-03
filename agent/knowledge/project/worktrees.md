# Worktrees : lots de travail et suppression à la livraison

> Première rédaction : 2026-11-12. Concerne `tools/worktrees/` —
> conduite dans `modules/project-runner/rules/worktrees.md`, référence
> (cycle de vie, branche de travail, outillage) dans le skill
> `worktrees-modele`, liste des commandes dans le README.
> Mise à jour : 2026-11-26 — modes d'activation webtest (réintégration
> de `CONTEXT.md`).
> Mise à jour : 2026-12-01 — pièges : base d'un worktree, `close` sans
> remote.
> Mise à jour : 2026-12-02 — pièges : `restore` sans `activate`,
> péremption du verrou en fenêtre longue, livraison racée, récidive
> `close` sans remote.

## En bref

Un worktree porte un **lot de travail** (une feature ou un ensemble de
changements livrés ensemble) et ne lui survit pas : le **push** de la
branche clôt le lot, et le worktree est supprimé dès qu'il est
strictement propre. La suppression est automatique et opportuniste
(balayage aux moments d'action) ; un worktree qui traîne reste à
supprimer à la main. Le verrou d'essai unique arbitre l'accès à la
branche de travail partagée (fenêtres de test).

## En détail

### Pourquoi ces choix (validés)

- **Le push, pas le commit, clôt un lot** : fixup, amend et retours de
  revue ne sont pas des fins de travail ; le push marque le travail
  enregistré upstream, donc récupérable sans le worktree.
- **« Strictement propre » inclut les fichiers ignorés** : `vendor`,
  `core`, `settings`, `.env`… sont souvent gitignorés mais portent du
  local ; leur perte serait invisible dans `git status`. Décision : la
  suppression automatique est **refusée** tant qu'il en reste
  (nettoyage manuel `worktree remove`) — la sécurité d'abord, quitte à
  ce que l'automatique bloque souvent.
- **`worktree list` / `worktree status` restent en lecture seule** : ils
  signalent les lots livrés sans rien supprimer. Une commande
  d'affichage n'a pas d'effet de bord (garantie du skill
  `consulter-etat`).
- **Balayage opportuniste, pas de hook** : git n'a pas de hook
  post-push. La suppression a lieu au prochain moment d'action —
  `worktree close` (immédiat), `worktree prune` (balayage), et
  automatiquement après `worktree add` et `worktree release` :
  légèrement différée, mais sans magie.

### Garde-fous

- jamais de suppression pendant un essai (verrou actif) ni une bascule
  (webroot déplacé) ;
- jamais le worktree contenant le répertoire courant de la session :
  déplacer la session d'abord, sinon elle travaille dans un répertoire
  supprimé ;
- jamais depuis le conteneur `app` (gitdir invalide côté hôte), ni sur
  le worktree d'un autre agent.

### Pièges à connaître

- **La base d'un nouveau worktree est le HEAD de la branche de
  travail** — pas `main`. Si la branche de travail est elle-même une
  branche de feature (lot en cours), le nouveau worktree hérite de ses
  commits : `--base <ref>` est alors **obligatoire** pour partir
  d'ailleurs (constaté le 2026-12-01 : lot créé par erreur sur
  `feature/profil-mailer`, refait avec `--base main`).
- **`worktree close` exige une branche poussée** (avec amont) : sur un
  dépôt **sans remote**, un lot livré par merge local dans la branche de
  travail ne passe pas `close` (« branche sans amont ») — la voie est
  manuelle : `worktree remove`, avec confirmation (constaté le
  2026-12-01, de nouveau le 2026-12-02 ; historique dans `errata.md`).
- **`git worktree prune` n'est pas `worktree prune`** : la commande git
  nettoie les métadonnées des worktrees déjà disparus ; notre
  `worktree prune` supprime les worktrees de lots livrés.
- **`project-runner.webtest` ne déclenche pas la purge** : le MCP du
  runner ne couvre que les actions de verrou. C'est aujourd'hui le seul
  canal depuis une session de projet géré — voir
  `architecture-execution.md`.
- **`restore` sans `activate` est un no-op** : `_restore_checkout`
  n'écrit les champs `head`/`branch` de restauration qu'à l'activation —
  sans bascule préalable, `restore` répond « rien à faire » et ne touche
  ni aux commits faits en fenêtre ni aux fichiers en cours (lu dans
  `project-runner/src/webtest.py`, 2026-12-02).
- **Une fenêtre longue périmé son verrou** (30 min) : le jeton est
  refusé par `restore`/`release` ; `force` — toléré sur verrou périmé
  uniquement — reprend la main (et restaure au passage). Le temps de
  conversation fait vieillir la fenêtre : viser une fermeture rapide, ou
  `force` en fin de travail (constaté le 2026-12-02 : verrou de 97 min,
  jeton refusé).
- **La livraison (merge dans `main`) n'est pas couverte par le verrou**
  : deux sessions peuvent livrer en même temps, et `main` peut être sale
  ou porter des modifs non commitées d'une autre session — un merge peut
  alors refuser d'écraser son travail (constaté le 2026-12-02 : merge
  bloqué sur `worktrees.md` édité par une autre session, repassé propre
  après ses commits). Re-vérifier `git status` de la branche de travail
  juste avant le merge ; sur refus, attendre ou signaler — jamais de
  stash ou de commit forcé sur le travail d'un autre.

### Modes d'activation webtest (`checkout` / `symlink`)

`opencode-home/<id>/worktree.conf` choisit le mode de bascule
(`mode=`), avec `entry_points=<liste>` pour les points d'entrée (défaut
`public/`) — implémentation dans `project-runner/src/webtest.py` :

- **`checkout` (défaut)** : `git checkout --detach <sha>` dans l'arbre
  principal ; `restore` = retour à la branche/SHA d'origine. Le contenu
  non tracké (core, vendor, settings…) **reste en place** — indispensable
  là où le docroot est mixte (STGS : `public/` en partie hors git,
  `index.php`/`core/` non trackés). Seul le code **committé** du worktree
  est testé (le dirty-check refuse un arbre principal sale). Le SHA se
  résout via `refs/heads/<branche>` du dépôt principal, pas via le
  worktree : résilient au `gitdir` invalide.
- **`symlink`** : le point d'entrée est renommé (`.webroot-backup/`) et
  remplacé par un lien vers le worktree — PHP résout `__DIR__` à travers
  le lien. Nécessite un docroot complet dans le worktree : inapplicable
  sur docroot mixte (cas STGS), validé au bac à sable.
- Le `cache_clear` (`drush cr`) est tenté à l'activation et à la
  restauration, en best effort.
