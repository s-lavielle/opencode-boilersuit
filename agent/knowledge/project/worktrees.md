# Worktrees : lots de travail et suppression à la livraison

> Première rédaction : 2026-11-12. Concerne `tools/worktrees/` —
> conduite dans `modules/boilersuit/project-runner/rules/worktrees.md`, référence
> (cycle de vie, branche de travail, outillage) dans le skill
> `worktrees-modele`, liste des commandes dans le README.
> Mise à jour : 2026-11-26 — modes d'activation webtest (réintégration
> de `CONTEXT.md`).
> Mise à jour : 2026-12-01 — pièges : base d'un worktree, `close` sans
> remote.
> Mise à jour : 2026-12-02 — pièges : `restore` sans `activate`,
> péremption du verrou en fenêtre longue, livraison racée, récidive
> `close` sans remote.
> Mise à jour : 2026-12-07 — lieu de travail par défaut : le worktree du
> lot ; exceptions déclarées (livraison, demande explicite).
> Mise à jour : 2026-12-07 — sondage des worktrees natifs OpenCode
> (placement, HEAD détaché, verrou indépendant) ; décision : noter et
> attendre.

## En bref

Un worktree porte un **lot de travail** (une feature ou un ensemble de
changements livrés ensemble) et ne lui survit pas : le **push** de la
branche clôt le lot, et le worktree est supprimé dès qu'il est
strictement propre. La suppression est automatique et opportuniste
(balayage aux moments d'action) ; un worktree qui traîne reste à
supprimer à la main. Le verrou d'essai unique arbitre l'accès à la
branche de travail partagée (fenêtres de test). Le lieu de travail par
défaut est le worktree du lot : la branche de travail n'en est pas un,
hors fenêtre et hors exception déclarée (livraison, demande explicite).

## En détail

### Pourquoi ces choix (validés)

- **Le lieu de travail par défaut est le worktree du lot** — la branche
  de travail (typiquement `main`) est la base des worktrees et l'état
  restauré à la libération, pas un lieu de travail. Les exceptions
  (travail dans la branche de travail hors fenêtre) se déclarent
  motivées : livraison (merge du lot, non couvert par le verrou) et
  demande explicite de l'utilisateur ; l'agent n'en propose jamais de
  lui-même. Validé le 2026-12-07 : des ouvertures de session proposaient
  de travailler dans `main`, branche de travail déclarée — le skill
  `demarrer-session-developpement` ne bouclait pas sur le worktree du lot ; corrigé
  dans le skill et la règle `worktrees.md`.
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
- **`boilersuit/project-runner.webtest` ne déclenche pas la purge** : le MCP du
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

### Worktrees natifs OpenCode V2 — sondage (2026-12-07)

OpenCode V2 embarque un mécanisme worktree natif : réglage
`worktree.directory` dans `opencode.jsonc` + outils `worktree_create` /
`worktree_list` / `worktree_remove` (+ `session_move`), stratégie git par
défaut. **Aucun réglage n'est posé** (ni dans `config/opencode.jsonc`, ni
dans l'`opencode.jsonc` des instances) ; le modèle reste l'outillage
hôte (`boilersuit worktree add` sous `<projet>/.worktrees/`).

Constats du sondage empirique (worktree natif créé puis supprimé) :

- **Sans réglage, placement hors du projet** : data directory du serveur,
  `~/.local/share/opencode/worktree/<6 car. de l'ID projet>/`. Le «
  canonical checkout » est la racine du projet : le worktree natif est
  bien enregistré dans le dépôt principal (`git worktree list`), donc le
  SHA reste résolvable par `webtest` — mais `activate` échoue sur
  l'emplacement (`.worktrees/<nom>` codé en dur dans `webtest.py`), et le
  balayage ne le voit pas (scan de `<repo>/.worktrees/` uniquement).
- **Création en HEAD détaché** : `worktree_create` ne crée pas de branche
  — incompatible avec le modèle (un lot = une branche, le push clôt le
  lot, `worktree close` exige une branche poussée avec amont) sans
  `git checkout -b` post-création.
- **Pas d'équivalent documenté de `--base`** : le piège « base d'un
  nouveau worktree = HEAD de la branche de travail » n'est pas gérable
  nativement.
- **Le verrou est indépendant du mécanisme de création** :
  `.worktrees/.webtest.lock` + jeton + péremption 30 min arbitrent la
  branche de travail partagée ; `reserve`/`release` fonctionnent quel que
  soit l'origine du worktree. Ce qui dépend du placement : la bascule
  (`activate`) et le balayage des lots livrés.
- **Orphelins** : plus de 50 worktrees natifs accumulés dans le data
  directory (dont des noms d'anciennes sessions) — le mécanisme est
  réellement utilisé par ailleurs (CLI `--worktree` / GUI) mais jamais
  intégré au modèle ni balayé. `worktree_remove` natif ne supprime que
  les worktrees de son propre registre, et échappe au système de
  permissions (voir knowledge `profils-session.md`).

Décision (2026-12-07, utilisateur) : **noter et attendre** — pas de
règle ni de réglage pour l'instant. Options tranchées plus tard :
(i) verrouiller le modèle hôte dans la conduite (natif hors modèle,
création par l'alias hôte) ; (ii) adoption du natif avec
`worktree.directory: .worktrees` + branchement systématique + gestion de
la base + garde-fous de suppression + nettoyage des orphelins.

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
