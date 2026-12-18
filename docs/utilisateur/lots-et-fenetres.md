# Lots de travail, worktrees et fenêtres

> Public : **utilisateurs** d'opencode-boilersuit — ceux qui pilotent des
> projets et des sessions de travail. Vocabulaire détaillé :
> [../concepts.md](../concepts.md) § Le travail git. Première rédaction :
> 2026-12-03.

## En bref

Le travail s'organise en **lots** : un worktree par lot, une feature ou un
ensemble de changements livrés ensemble. La règle tient en une phrase :
**tu as le verrou, ton code est dans la branche de travail ; tu n'as pas
le verrou, tu travailles dans ton worktree.** C'est le **push** qui clôt
un lot — le commit seul ne suffit pas. Pour visualiser dans l'IDE ou
tester dans le navigateur, le worktree est **rapatrié dans la branche de
travail** sous **verrou d'essai** : c'est la fenêtre de travail, ouverte
et refermée par les skills `ouvrir-fenetre` / `liberer-fenetre`.

Deux exceptions au « tout dans le worktree », jamais proposées par
l'agent de lui-même : le **merge de livraison** dans la branche de
travail (non couvert par le verrou) et le travail **sur votre demande
explicite** (ex. hotfix direct).

## En détail

### Le modèle : trois états

1. **Worktree libre** — chaque session travaille dans son worktree
   (`<projet>/.worktrees/<répertoire>`) ; la branche de travail reste
   libre et propre pour les autres.
2. **Fenêtre (sous verrou)** — le contenu du worktree descend dans la
   branche de travail (échange de places : la branche de la feature s'y
   trouve extraite, le worktree physique est supprimé). La branche de
   travail devient le lieu de travail : édition, commits sur la branche
   de la feature, tests, visibilité IDE. Les autres worktrees attendent
   la libération.
3. **Libération** — les fichiers non commités remontent dans le worktree
   (recréé), puis la branche de travail reprend **l'état enregistré à
   l'ouverture** (branche + SHA).

La stack applicative du projet (Compose, Dockerfile, configuration) n'est
**jamais** modifiée : seul le code de la feature y est basculé pendant la
fenêtre.

### Le cycle de vie d'un lot

- **Création** — `boilersuit worktree add <projet> <branche>` crée le
  worktree sur une branche neuve. **Attention à la base** : le point de
  départ est le HEAD de la branche de travail — si celle-ci porte déjà un
  lot en cours, le nouveau worktree hérite de ses commits ; `--base
  <réf>` est alors obligatoire pour partir d'ailleurs (`main`, un tag,
  un SHA…).
- **Travail** — dans le worktree : édition et commits y vivent le temps
  du lot.
- **Livraison** — le **push de la branche clôt le lot**. Fixup, amend et
  retours de revue ne sont pas des fins de travail.
- **Nettoyage** — le worktree est supprimé dès qu'il est **strictement
  propre**, fichiers ignorés compris (`vendor`, `.env`, `settings`… y
  portent du local dont la perte serait invisible). Sinon, la suppression
  automatique est refusée : nettoyage manuel (`worktree remove`). Le
  balayage est opportuniste (`worktree close`, `worktree prune`, et après
  `worktree add` / `worktree release`) ; `worktree list` et `worktree
  status` **signalent** les lots livrés sans rien supprimer.
- **Le lot suivant** démarre dans un nouveau worktree.

Garde-fous : jamais de suppression pendant un essai ou une bascule, ni du
worktree qui contient le répertoire courant de la session.

### La fenêtre de travail

Pour visualiser le travail dans l'IDE ou le tester dans le navigateur :

1. **Ouvrir** (skill `ouvrir-fenetre`) — vérifier que le verrou est libre
   (s'il est occupé par une autre session : attendre, jamais le voler),
   le **réserver** (un jeton en est délivré — il est exigé par toute la
   suite, gardez-le), puis rapatrier le worktree dans la branche de
   travail.
2. **Pendant la fenêtre** — la branche de travail est le lieu de
   travail ; les commits atterrissent sur la branche de la feature. Un
   seul essai à la fois par projet (base et web sont partagés).
3. **Libérer** (skill `liberer-fenetre`) — remonter les fichiers non
   commités dans le worktree, restaurer la branche de travail à l'état
   enregistré, libérer le verrou. `restore` puis `release` sont
   **systématiques** en fin de fenêtre.

Le verrou porte un **horodatage** (péremption 30 min) : une fenêtre
trop longue perd son jeton, et `force` — toléré **uniquement** sur un
verrou périmé — reprend la main. Visez des fenêtres courtes.

Le vocabulaire est souple (« rapatrier », « récupérer », « remonter »…
désignent les mêmes intentions) ; en cas de doute sur ce qui est demandé,
l'agent confirme plutôt que d'interpréter.

### Le protocole d'essai

```text
reserve → activate → tests → restore → release
```

- **Committez avant `activate`** : seul le code commité est testé.
- Toute commande qui exécute ou compile le code modifié (tests, lint,
  build, migrations, Playwright…) **requiert le verrou** ; les lectures
  et opérations git restent libres.
- En cas de crash pendant la bascule, `restore` (ou `force` sur verrou
  périmé) remet l'état initial.

### Où en est le travail

Skill `consulter-etat` : lecture seule — détenteur du verrou, ancienneté,
fenêtre ouverte ou non, branche de travail (branche, SHA, propreté),
worktrees et leurs branches. Utile avant d'ouvrir une fenêtre, ou quand
on se demande « qui occupe la branche ? ».

### Pièges à connaître

- `worktree close` exige une **branche poussée** (avec amont) : sur un
  dépôt sans remote, un lot livré par merge local se nettoie à la main
  (`worktree remove`, avec confirmation).
- `git worktree prune` (git) n'est pas `boilersuit worktree prune` : le
  premier nettoie des métadonnées, le second supprime les lots livrés.
- `restore` sans `activate` ne fait rien : sans bascule préalable, il
  n'y a rien à restaurer.
- **La livraison (merge) n'est pas couverte par le verrou** : deux
  sessions peuvent livrer en même temps. Revérifier l'état de la branche
  de travail juste avant le merge ; sur refus, attendre ou signaler —
  jamais de stash ou de commit forcé sur le travail d'un autre.

## Pour aller plus loin

- Le cycle de vie d'une session : [session-de-travail.md](session-de-travail.md).
- Commandes complètes des worktrees : [README.md](../../README.md) §
  Worktrees et essais verrouillés.
- Conduite détaillée et garde-fous : `modules/boilersuit/project-runner/rules/worktrees.md`
  et le skill `worktrees-modele`.
