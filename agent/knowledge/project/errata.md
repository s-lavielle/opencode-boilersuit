# Errata

> Corrections de cas particuliers et défauts connus. Un point qui
> revient devient une proposition de règle, de test ou de check — un
> principe général n'est écrit qu'après ratification.

## `boilersuit` lancé depuis un worktree : une instance fantôme

**Constaté** : 2026-12-14 et 2026-12-15 (session « volet git »), **deux
fois** — une `sync` lancée depuis `.worktrees/feature-volet-section-git`
a écrit dans `…/opencode-home/opencode-boilersuit-b2bfbf/` (le worktree),
et le même piège a failli faire relancer l'instance depuis le mauvais
checkout.

`boilersuit` dérive `HOME_BASE` de la racine du script
(`tools/common/paths.py`) : lancé depuis un worktree, il vise l'instance
**du worktree** (qu'il crée au besoin), pas celle du projet. Le warning
« Template hors branche 'main' » existe mais ne dit pas ce déplacement de
cible. **Contournement** : toujours lancer `boilersuit` depuis le
checkout principal. **Proposition** (à ratifier) : refuser ou signaler
explicitement un lancement depuis un chemin sous `.worktrees/`, ou dériver
l'instance de la racine du dépôt principal plutôt que de celle du script.

## « `instructions` n'est pas chargé » était faux — double injection

**Constaté** : 2026-11-28 (session « compte rendu du contexte de
démarrage »), mesure à l'appui (`opencode.db`, tables
`instruction_blob` / `session_message`).

La doc (`AGENTS.md`, README, `architecture-outillage.md`) déclarait le
champ `instructions` du `opencode.jsonc` accepté mais jamais consommé
par OpenCode (issue upstream #51341) — d'où l'assemblage des règles
dans la région `loaded-rules` du `AGENTS.md`. Or OpenCode v2.0.29 les
charge bien : les fichiers de règles apparaissaient **deux fois** en
contexte (blocs « Instructions from: » à côté du même texte assemblé),
soit 5 670 caractères ≈ 1 620 tokens payés deux fois à chaque session.
**Corrigé** : retrait de la région à la génération
(`remove_loaded_rules`), mise à jour des trois documents, test de
non-régression (`test_rule_config`), contrôle `diagnose`. **Leçon** : un
contournement documenté doit être revérifié quand la version amont
change — la note « retour arrière prévu » était restée lettre morte.

## `worktree close` refuse la suppression auto sur ce dépôt (doc-gap)

**Constaté** : 2026-11-27 (session module s-lavielle/skill-distiller), **deux fois**
— un par lot livré (`feature/module-skill-distiller`,
`feature/module-skill-distiller-service`). Récidive à chaque lot livré
du dépôt depuis (constaté les 2026-12-01, 2026-12-02 et 2026-12-12,
toujours résolu par `worktree remove` confirmé).

La suppression automatique d'un worktree de lot livré exige « branche
poussée » (`boilersuit.worktree.close` : « branche sans amont (non
poussée) »). Or ce dépôt n'a **pas de remote** (`workflow-git.md`) : la
livraison est le merge local dans `main`, jamais un push — le critère ne
sera donc **jamais** satisfait ici, et chaque lot livré finit en
suppression manuelle confirmée (`worktree remove`), alors que le worktree
est strictement propre et sa branche intégralement dans `main`. Deux
documents se contredisent : le skill `worktrees-modele` (« le push clôt
le lot ») et `workflow-git.md` (« aucun push »).

**Pour la suite** : en attendant arbitrage, la voie manuelle est
normale — merger dans `main`, déplacer la session hors du worktree, puis
`worktree remove` avec confirmation. **Proposition de promotion** (pas
encore ratifiée) : élargir le critère de `worktree close` à « branche
intégralement contenue dans la branche de travail » (merge local) quand
le dépôt est sans remote, ou à défaut aligner le skill
`worktrees-modele` sur la réalité locale. Suivi :
[#17|`worktree close` refuse la suppression auto d'un lot livré sur dépôt sans remote](https://github.com/s-lavielle/opencode-boilersuit/issues/17).

## Pluriel « settingss » dans `profile info` (cosmétique)

**Constaté** : 2026-11-27 (session règle `revue-code`, vérifications du
profil `revue`).

La sortie « tire aussi (dépendances) » de `profile info` pluralise le
nom de type en lui ajoutant un `s` (`tools/profile_config/cli.py`,
`{kind}s`) : le type `settings` s'affiche « settingss ». **Sans effet
fonctionnel** : lecture, fermeture de dépendances et synchro conformes
(vérifiées sur le profil `revue`). **Correctif possible** : libellé par
type (comme `fmt`) plutôt que `{kind}s` — à joindre au prochain passage
sur `profile_config`.

## Renommage en masse : les casses silencieuses (doc-gap)

**Constaté** : 2026-11-25 (renommage « contexte projet » → « settings »,
redéveloppé après une première tentative jamais atterrie sur la ligne
exécutée par les instances).

Un renommage de vocabulaire laisse des casses que la suite de tests ne
montre pas — quatre cas confirmés cette fois :

- `asset_flags()` pointait l'ancien sous-répertoire `contexts/` : le
  catalogue settings se chargeait **vide** dans `asset`, `sync`,
  `inspect` — les tests unitaires, eux, passent leurs répertoires en
  direct et ne voyaient rien (test de non-régression ajouté depuis) ;
- le plugin `ticket-question` **lisait** le miroir projet à l'ancien
  chemin — même mécanisme que le dysfonctionnement Refonte STGS ;
- cinq textes pointaient un miroir hybride
  `agent/context/project-settings.yaml` (ni l'ancien ni le nouveau
  chemin) ;
- le nettoyage des squelettes legacy ne jouait pas sur le cas réel :
  la valeur par défaut du gabarit (`exchange_dir: "tmp"`) comptait pour
  une donnée.

S'y ajoutent deux cas déjà connus de la première tentative : les tests
exigeant `jsonschema` sont **sautés** hors image d'outillage (rejouer la
suite avec pour valider un renommage), et les appels restés sur une
option renommée ne se voient qu'à la relecture.

**Pour la suite** : avant de valider un renommage — (1) rejouer la suite
**avec** `jsonschema` ; (2) grepper les anciens noms dans le contenu
actif (code, règles, docs — hors mentions historiques et alias
dépréciés) ; (3) rejouer un `sync` sur une instance réelle et lire les
messages de migration. **Promotion proposée : check de non-régression
de renommage** (anciens noms actifs + suite rejouée avec `jsonschema`)
— **ratifiée le 2026-11-25** et implémentée :
  `tools/tests/test_rename_guard.py` (balayage des anciens noms + mode
  strict `STRICT_TESTS=1`).

**Second cas, 2026-11-27** (session règle `revue-code`) : deux fiches de
knowledge parlaient encore la clé à l'ancien nom — `depends.contexts`
(`systeme-dependances.md`) et `includes.contexts` (`profils-session.md`)
— alors que les catalogues et le parseur utilisent `settings`. La garde
ne les voyait pas : `LEGACY_TOKENS` vise les formes en pointé
(`depends.contexts`, `includes.contexts`) mais pas la clé nue
`contexts` en prose ni en exemple YAML. Fiches corrigées ;
**promotion candidate** : enrichir `LEGACY_TOKENS` des formes nues
(`contexts:` en exemple, `` `contexts` `` en prose) — proposition, à
ratifier.

**Troisième cas, 2026-12-01** (session `settings-entites`) : les
assertions des tests du validateur (`test_project_settings.py`)
demandaient « Contexte projet complet/incomplet/invalide » alors que le
CLI dit « Settings du projet … » depuis le 2026-11-25. Dérive invisible
: les tests sont sautés sans `jsonschema`, et la garde ne balaye que les
identifiants techniques (`project-context`, `contexts.yaml`…), jamais
les formulations de messages. Réparé (commit `fix(tests)` du merge
`27ae0e7`) ; **promotion candidate** : enrichir `LEGACY_TOKENS` des
formulations de messages abandonnées (« Contexte projet ») —
proposition, à ratifier.

## Documentation : composants listés sans leur localisation (doc-gap)

**Constaté** : 2026-11-24 (vérification du README à la demande
utilisateur).

Les listes de composants du README (« Environnement utilisé », « État
actuel », listes MCP) donnaient les dépendances à plat, sans dire où
elles vivent : l'impression en a été que le README était **obsolète**
(« des dépendances qui ont depuis été intégrées à une image Docker »),
alors que le fond était exact — les binaires des modules s'installent
bien dans l'image au build. La confusion venait de la présentation, pas
du contenu.

**Pour la suite** : toute liste de composants indiquer sa localisation
(hôte / image / monté) — voir `image-docker.md`. **Correctif possible**
si le cas revient : règle `style-doc` « tout composant listé indique où
il vit » — proposition, à ratifier avant d'en faire un principe.

## INSTALL.md décrivant l'organisation d'avant les modules (doc-gap)

**Constaté** : 2026-11-24 (audit d'INSTALL.md à la demande utilisateur).

La doc d'installation décrivait des mécanismes **remplacés** sans que le
fond des procédures change : env files et montages localisés dans
`compose.yaml` (désormais fragments `modules/<auteur>/<bibliotheque>/compose.yaml`), blocs
MCP édités à la main dans `config/opencode.jsonc` (région générée `//
BEGIN modules`, pilotée par `boilersuit asset enable|disable`), ancien
script bash mentionné (supprimé), ouverture de lien par un alias
`host-commands` (remplacée par le démon `urlrelay`, voir
`ouverture-url.md`), `GITLAB_API_URL` au mauvais endroit, modules
`gortex` et `penpot` absents. Corrigé par le commit `b241fc4`
(`INSTALL.md`).

**Pour la suite** : toute évolution de mécanisme (fragment Compose,
région générée, commande CLI, script d'installation) met à jour
`INSTALL.md` dans le même changement. **Second** écart de doc du jour
(voir l'entrée ci-dessus) — promotion candidate : check ou règle « la
doc d'installation ne référence que des fichiers et commandes qui
existent » (contrôle mécanique des références `config/`, `compose.yaml`,
commandes `boilersuit`) — proposition, à ratifier avant d'en faire un
principe.

## Prérequis listant des composants qui ne demandent rien (doc-gap)

**Constaté** : 2026-11-24 (relecture utilisateur de la documentation
d'installation).

Le tableau « Prérequis sur l'hôte » listait `imap-mini-mcp` et autres
binaires de modules — installés **automatiquement dans l'image au
build**, sans aucune action de l'utilisateur : « je ne comprends pas
pourquoi on a des références à imap-mini-mcp, ce n'est pas censé
s'installer automatiquement dans un container docker ? ». La lecture en
était que l'utilisateur devait les installer lui-même. Corrigé par le
commit `395df6b` (tableau limité aux prérequis hôtes, note « installés
au build, aucune action », détail de pinning renvoyé dans
`INSTALL-dev.md`).

**Pour la suite** : une liste de prérequis n'exige **que ce qui exige
un geste sur l'hôte** ; les composants auto-installés sont décrits à
part. **Troisième** écart de doc du jour, même thème que les deux
entrées ci-dessus : les promotions candidates « composant = localisation
» et « prérequis = action » peuvent se consolider en une règle
`style-doc` unique (« toute liste de composants dit où il vit et ce qui
exige une action ») — proposition, à ratifier avant d'en faire un
principe.

## Jargon interne non défini dans la doc d'installation (doc-gap)

**Constaté** : 2026-11-24 (relecture utilisateur de la liste des
étapes).

L'étape « Passer le checkout en mode nominal (container) : image
d'outillage » employait trois notions internes sans les définir ni dire
l'action à faire : « ce n'est vraiment pas clair ». Corrigé par le
commit `44494aa` (commandes nommées, « image d'outillage » définie en
langage courant, au premier usage).

**Pour la suite** : dans les docs destinées à être suivies pas à pas,
toute commande est nommée telle quelle et **tout terme technique est
défini à sa première occurrence**. Quatrième leçon de clarté du jour :
à joindre aux promotions `style-doc` ci-dessus lors de la ratification —
proposition, pas un principe écrit.

## Marqueurs de région dupliqués : « marqueurs introuvables » trompeur

**Constaté** : 2026-11-21 (session saisie du contexte à l'activation,
essai sur instance fabriquée à la main).

Un `opencode.jsonc` écrit à la main avec un marqueur de région
approximatif (ex. `// BEGIN module-rules — généré (ne pas éditer)`, ni
courant ni historique) ne fait pas échouer la génération : le repli
(`find_top_level_key`, `module_config/regions.py`) insère une région
bien formée **à côté** de l'erronée, et le fichier garde deux `BEGIN`
(deux `END`). L'`asset generate` suivant échoue alors dans `splice`
avec « marqueurs introuvables » — alors que des marqueurs sont
présents : le `find` du `END` tombe sur celui de la région erronée,
**avant** le `BEGIN` de la bonne.

**Pour la suite** : pour fabriquer une instance de test, copier les
marqueurs exacts (constantes `BEGIN_*` de
`tools/module_config/regions.py`) — une instance réelle
(`boilersuit start`) les pose correctement. **Correctif possible** si
le cas revient : message « marqueurs dupliqués ou mal ordonnés » plutôt
que « introuvables », ou déduplication à la lecture.

## Virgule avalée dans le commentaire de fin de région (cosmétique)

**Constaté** : 2026-11-11 (session assets enfichables, test sur
copie de l'instance refonte-stgs).

Quand `asset generate --type rule` crée la région `rules` **après** une région
`module-rules` existante, la virgule séparatrice atterrit dans le
commentaire de fin de la région précédente :

```text
    // END module-rules,
    // BEGIN rules — …
```

**Sans effet** : le parseur JSONC de l'outillage et celui d'OpenCode
tolèrent les virgules finales ; les entrées portent leur propre
virgule, le document reste valide (vérifié : chargement OK, 21
entrées). **Correctif possible** : ne jamais poser de séparateur après
une ligne de marqueur (placer la virgule sur une entrée ou laisser le
parseur gérer la virgule finale).

## gortex : crash d'indexation sur dépôts volumineux

**Constaté** : 2026-11-13 (session runtime-container, projet
refonte-stgs) — indépendant du mode d'exécution (les MCP tournent dans
le conteneur OpenCode dans les deux modes).

Le MCP `zzet/gortex` s'arrête (`failed: Connection closed: MCP server
process exited`, ou `Request timed out`) sur les dépôts très
volumineux : indexation de ~34 000 fichiers / ~9,9 Go avec un budget
mémoire borné (~3 Go, `GOMEMLIMIT`) alors qu'un « large direct parse »
demande ~24 Go. Les garde-fous du wrapper (`GORTEX_MAX_FILE_SIZE`
50 Mo, exclusions d'archives) ne couvrent pas une **masse** de fichiers
moyens (données, médias, dumps).

**Atténuation** (mécanismes du wrapper, voir
`modules/zzet/gortex/image/install.sh`) : exclusions projet
`gortex config exclude add` à la racine du projet (ex. dumps SQL,
uploads) ; seuils ajustables `GORTEX_MAX_FILE_SIZE` et
`GORTEX_MEMLIMIT`. Session dédiée à venir ; si le point revient →
proposition de check ou de garde-fou.

## Dépendance vers un fragment non satisfaite à la génération (corrigé)

**Constaté** : 2026-11-17 (refactorisation « assets », lecture de
`_generate_rules` / `sync_skills`).

Les générateurs de règles et de skills passaient aux actives un
ensemble **partiel** (sans les fragments de settings) : une règle ou un
skill dont la dépendance était un fragment actif (ex.
`rules/fichiers-echange.md` → `exchange-dir`) était classée « en
attente » et **jamais installée sur une instance neuve**, alors que
`list` l'affichait installable (`_pending_map`, lui, passait toutes les
familles). Les actifs déjà en place n'étaient pas purgés : le défaut ne
se voyait pas sur une instance existante.

**Corrigé** par la refactorisation : les actives sont désormais les
ensembles présents de **toutes** les familles, pour l'affichage comme
pour la synchro — les deux calculs coïncident par construction.
Non-régression : `tools/tests/test_assets_cli.py`
(`test_dependance_fragment_active_installe_la_regle`).

## ticket-question sans test automatisé (missing-test)

**Constaté** : 2026-11-20 (portage multi-fournisseur du plugin).

Le plugin `plugins/ticket-question/` porte un comportement riche —
rappel d'ouverture, rappel de périmètre, renommage de session avec garde
anti-écrasement, garde une fois par session, auto-garage par contexte et
MCP — sans aucun test intégré à `tools/tests/`. Le portage gitlab →
multi-fournisseur a été validé par un test de fumée ad hoc (ctx mocké,
4 scénarios : enregistrement de l'outil, rappel ciblant la bonne règle,
MCP inactif, « pas de ticket », forge absente), **non conservé** (choix
explicite de la session).

Si le comportement évolue → intégrer un test de non-régression
(`tools/tests/` exécutant node, sauté si node absent). Si le point
revient → en faire un check.

## MCP mail : appels d'outils qui échouent après le premier appel

**Constaté** : 2026-11-19 → 2026-11-20 (instances refonte-stgs puis
opencode-boilersuit, module `zedong-peng/imap-draft-mcp` puis `mail-mini`).

L'appel d'un outil mail depuis `execute` renvoie
`Unable to execute <serveur>_<outil>` **sans aucun détail**. Patron
reproductible : le premier appel après une (re)connexion passe, tous les
suivants échouent jusqu'au redémarrage de l'instance. Constaté pour
**trois produits mail différents** — `imap-draft-mcp` (SDK Go récent),
`imap-mini-mcp` (SDK ancien) et `thunderbird` — donc indépendant du
binaire et du SDK ; les MCP non-mail (`gitlab`, `github`, `penpot`)
fonctionnent par le même chemin de code. Le stdio direct du même binaire
fonctionne (appels consécutifs, résultats conformes aux `outputSchema`).

**Cause racine non identifiée** : le message provient du wrapper MCP
d'OpenCode, qui remplace toute erreur non applicative par ce texte
(bug amont [#60102](https://github.com/anomalyco/opencode/pull/60102),
corrigé en 2.2.1 — absent de notre 2.0.29). Pistes amont encore
ouvertes : [#63555](https://github.com/anomalyco/opencode/issues/63555)
et PR [#63881](https://github.com/anomalyco/opencode/pull/63881)
(actions de permission à tiret non normalisées) — **non confirmées**.

**Atténuation** : redémarrer l'instance (réarme le premier appel).
Test de non-régression : deux appels d'outils consécutifs. Retest de
`mail-imap` prévu après la montée d'OpenCode (≥ 2.2.1), qui rendra
l'erreur lisible — voir `opencode-contexte-session.md` pour la montée.

**État 2026-11-20** : la montée à 2.3.2 est commitée (branche
`feature/montee-opencode-2.3.2`) ; le retest (deux appels consécutifs +
brouillon, puis `mail-imap`) reste à dérouler sur l'hôte après
build/restart — procédure dans `tmp/runbook-montee-opencode-2.3.2.md`.
En cas d'échec persistant, l'erreur lisible (correctif #60102) doit
permettre de cibler le composant fautif.

**Résolu le 2026-11-21** : la montée est effectuée et les MCP mail
fonctionnent — la correction du comportement des envois de mails est
confirmée par constat utilisateur (« avec la nouvelle version les MCP
mails semblent fonctionner »). La cause racine n'a pas été identifiée,
mais elle est désormais bornée : défaut du chemin MCP d'OpenCode
≤ 2.0.29, corrigé en amont dans la montée (2.3.2) — #60102 ne rendait
que l'erreur lisible. Si le défaut revient, l'erreur est désormais
lisible : la capturer pour cibler le composant fautif.

## MCP connecté mais tool invisible de l'agent (bug amont 1.18.18)

**Constaté** : 2026-10 (infra opencode-docker ; épisode réintégré depuis
`CONTEXT.md` le 2026-11-26).

Sur OpenCode `1.18.18`, tout semblait en ordre — serveurs MCP connectés,
`opencode mcp list` complet, `project-runner` répondant, `tools/list`
retournant bien `run` — et pourtant l'agent ne voyait pas le tool MCP et
ne l'utilisait pas. Le passage à `1.18.32` a suffi à résoudre le
problème : défaut du chemin MCP d'OpenCode v1, de la même famille que
l'incident MCP mail ci-dessus (≤ 2.0.29).

**Pour la suite** : « le MCP est connecté » ne prouve pas que « l'agent
voit le tool » — deux vérifications distinctes. Face à un tool MCP
inexploité : (1) valider la chaîne hors agent (`tools/list`,
`tools/call` — voir `diagnostic.md`) ; (2) demander à l'agent ce qu'il
voit ; (3) ne suspecter le code maison qu'après ces deux constats.

## Token de provider exposé dans une sortie de diagnostic

**Constaté** : 2026-10 (infra opencode-docker ; épisode réintégré depuis
`CONTEXT.md` le 2026-11-26).

Un token de provider OVH AI est apparu en clair dans la sortie d'une
commande de diagnostic (`opencode debug config`) pendant la mise au
point. Le sujet avait été laissé de côté à la demande de l'utilisateur ;
l'exposition reste une dette connue.

**Pour la suite** : les commandes de diagnostic affichent les valeurs
**résolues** de la configuration — une variable `{env:…}` n'y est plus
protégée. Ne jamais recopier une telle sortie dans la documentation ou
dans git ; retirer le prompt de l'historique du shell ; et si un
exposition avérée survient, révoquer le token. Les tokens des providers
vivent dans `~/.config/opencode/*.env` (hors versionné), jamais dans un
fichier commité.

## `project-settings.status` : `state=invalid` sans erreur listée (doc-gap)

Le fichier d'état peut porter `state=invalid` avec `errors=` **vide** et
aucune autre trace : la validation a échoué pour cause d'environnement
(ex. bibliothèque `jsonschema` absente, Docker indisponible pour le mode
container), pas pour cause de schéma. Mécanisme lu dans
`tools/project_settings/cli.py` et `report.py` (2026-12-02) : l'exception
d'environnement est affichée sur stdout à la génération
(`print_summary(error=…)`) mais `write_status_file` **n'a pas de champ
pour elle** — le fichier d'état ne garde que les violations de schéma
(`errors=`), d'où la ligne vide (constaté le 2026-12-02, `generated_at`
du 2026-12-01).

**Pour la suite** : `state=invalid` avec `errors=` vide = soupçonner
l'environnement avant le schéma, et relancer la validation dans un
environnement outillé (`./boilersuit validate-settings <projet>` avec
`jsonschema` installé). **Proposition de promotion** (pas encore
ratifiée) : persister la raison dans le fichier d'état (champ `error=`
ou état dédié) pour que le lecteur distingue « schéma violé » de
« validation non exécutable ».
