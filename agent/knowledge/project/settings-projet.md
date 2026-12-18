# Settings du projet — validation

> Première rédaction : 2026-11-12 (IDEA-010). Concerne
> `tools/project_settings/` et `config/project-settings.schema.json`.
> Mise à jour : 2026-11-17 — schéma **modulaire en fragments** (ancien
> catalogue `contexts/`, devenu `settings/` ;
> `tools/project_settings/{catalog,assembly,state}.py`,
> `tools/settings_config/`).
> Mise à jour : 2026-11-20 — fragments de forge (`github-base`),
> `git-tags` indépendant de la forge.
> Mise à jour : 2026-11-21 — saisie des données manquantes à
> l'activation d'un asset (`project_settings/{fill,edit}.py`,
> `common/prompt.py`).
> Mise à jour : 2026-11-22 — saisie **obligatoire** : sans interaction,
> un requis manquant refuse l'activation ; TTY conditionnel du lanceur
> container. Mise en sommeil des valeurs des fragments désactivés
> (commentaire en place avec marqueur daté, re-proposition à la
> réactivation).
> Mise à jour : 2026-11-23 — **assistant complet** : toutes les valeurs
> repassées une par une (existante = défaut), `a` = abandonner (aucune
> modification), requis = rempli ou abandon. Vocabulaire « valeur
> désactivée ».
> Mise à jour : 2026-11-25 — **renommage « contexte projet » →
> « settings »** : les paramètres du projet sont les *settings* (masculin
> invariable), le mot « contexte » reste au contexte de session (blocs
> `<context>`, sauvegardes par ticket) ; migration automatique des
> instances, état mixte traité (voir « Migration des instances »).

## En bref

Le `project-settings.yaml` de chaque instance est validé par un vrai
**JSON Schema** (Draft 2020-12), **assemblé depuis le catalogue de
fragments `settings/`** selon l'état d'activation de l'instance et
contrôlé par la bibliothèque `jsonschema`. L'assemblage de tous les
fragments reproduit `config/project-settings.schema.json` (référence,
test d'équivalence). Deux validations complémentaires : la **présence**
(extensions `x-required` / `x-recommended`, listes de chemins points) et
la **conformité** (types, formats, structure). Une valeur vide est une
valeur absente : elle relève de la présence, jamais de la typisation.
La bibliothèque est portée par l'hôte (`pip install --user
'jsonschema[format]'`, mode classique) ou par l'image d'outillage (mode
container) — voir `architecture-outillage.md`.

## En détail

### Répartition des contrôles

| Contrôle | Source | Absence / violation → |
|---|---|---|
| présence obligatoire | `x-required` (chemins points) | `incomplete`, code 1 |
| présence recommandée | `x-recommended` | avertissement, code 0 |
| types, formats, structure | JSON Schema (`jsonschema`) | `invalid`, code 3 |
| YAML ou schéma illisible | parseur / chargement | `invalid`, code 3 |

Les violations de schéma dominent : des settings à la fois incomplets et
en violation sortent `invalid` (3). Le fichier d'état garde les deux
listes (`missing_*`) et y ajoute les violations (`errors=`), les
sections tolérées non validées (`warnings=`) et les fragments actifs
(`fragments=`).

**Le fichier d'état est un instantané** (constat 2026-12-12) : il ne dit
que la **dernière** validation. Un `state=invalid` sans `errors=` ni
`missing_*` est un instantané périmé ou incohérent, pas une nouvelle
catégorie d'erreur : relancer `boilersuit validate-settings <projet>`
avant de chercher plus loin — le fichier se régénère avec les vraies
listes (observé : `invalid` sans détail → `incomplete` avec
`missing_required`/`missing_recommended` renseignés). Cause du
détail vide non résolue ; si ça régresse, la validation de ce cas-là
manque.

### Fragments de schéma (2026-11-17)

**Pourquoi.** Le schéma monolithique liait tout le monde à tout :
`repository.gitlab.url` était exigé même sans outillage GitLab, et une
section lue par un asset précis (`tickets.labels` par la règle du
module zereight/mcp-gitlab) vivait dans le même bloc que l'identité du projet. Le
découpage en fragments relie chaque bout de contexte aux assets qui
l'exploitent, et rend la présence obligatoire **conditionnelle à
l'outillage réel**.

**Mécanique.** Un fragment (`settings/<nom>/`) porte `fragment.yaml`
(description, socle `default`, `depends.settings`) et `schema.json`
(contribution partielle + `x-required`/`x-recommended`). Deux natures :
**de section** (introduit `repository.gitlab`, `repository.github`) et
**d'extension**
(enrichit la structure d'un autre fragment — `people-git-user` ajoute
`gitlab_username` sous `people`, avec dépendances `people` **et**
`git-base`). L'assemblage est une union récursive (contraintes
identiques ou erreur de catalogue, `required` unifié) ; le schéma
d'instance (IDE) est généré à la synchro.

**Forges multiples (2026-11-20).** `git-base` (GitLab) et `github-base`
(GitHub) sont des fragments de section **symétriques**
(`repository.gitlab` / `repository.github`) : un projet déclare la
forge qui l'héberge, jamais les deux pour de vrai. `git-tags`
(vocabulaire `tickets.labels`) est **indépendant de la forge** — les
labels du board ont le même rôle chez les deux — et ne dépend plus de
`git-base` (dépendance retirée le 2026-11-20 : elle imposait un dépôt
GitLab à un projet GitHub qui voulait suivre ses tickets). Chaque
module de forge déclare son fragment de dépôt et les deux consomment
`git-tags` — voir `project/modules-forge.md`.

**État et dépendances.** État **dérivé** :
`(socle ∪ fermeture(assets actifs) ∪ enabled) − disabled` — la validation
ne réclame que les données des outils réellement actifs. Le manifeste
`settings.yaml` ne porte que les **écarts** (ajouts explicites hors
fermeture, retraits explicites dans la fermeture ; socle listé pour
lisibilité) et est généré systématiquement à l'ajout du projet, socle
seul. **Sans manifeste, l'état suit les actifs** (piège « tous actifs »
réglé le 2026-11-23 : refonte-stgs se voyait réclamer
`repository.github.url` sans module github/github-mcp-server). Les dépendances suivent le
moteur commun (`tools/deps/`) : **consommateur → fragment**
(`depends.settings` dans `module.yaml`/`skill.yaml`/frontmatter) et
**fragment → fragment** ; elles sont **souples** : tirées par dérivation,
jamais bloquantes, jamais cascadantes — un fragment peut être retiré
avec un consommateur actif (dérogation portée par le manifeste).

**Vigilance — « exploite » vs « exige ».** `depends.settings` active le
fragment, donc ses chemins `x-required` deviennent exigés : ne déclarer
un tel fragment que si l'asset assume l'exigence (les modules de forge
déclarent leur fragment de dépôt — `git-base`, `github-base` ;
`perimetre-projet`, lecteur souple « si renseigné »,
ne déclare rien). Les fragments sans `x-required` sont sans risque.

**Tolérance.** Une section remplie alors que son fragment est inactif
est acceptée mais **non validée** (squelette de noms sans contrainte),
signalée dans `warnings=` par le chemin le plus externe détenu seul par
le fragment (les nœuds partagés — `conventions` — ne sont pas sondés).

### Entités intervenantes (2026-12-01)

**Pourquoi.** Les settings nommaient les personnes (`people`) sans dire
à quelle entité elles appartiennent, ni décrire les organisations,
équipes et services impliqués dans le projet.

**Mécanique.** Deux fragments du socle, comme `people` : `entities`
(section — liste plate d'entités, `name` requis + `role`) et
`people-entity` (extension — `people[].entity`, rattachement par nom).
Les liens entre entités se lisent dans le `role` de chaque entité, en
texte court nommant les autres (« Prestataire de ACME sur la partie
Snowflake »).

**Arbitrage (2026-12-01).** Pas de graphe de relations dédié (pas de
`relations: {from, to, type}`) : les listes restent plates et le `role`
porte « qui fait quoi avec qui ». La référence `entity` vers un nom
d'entité n'est jamais vérifiée mécaniquement — la rigueur vient de la
saisie.

### Saisie des données à l'activation (2026-11-21)

**Pourquoi.** Les chemins `x-required` manquants n'étaient signalés
qu'après coup (`validate-context`, fichier d'état) : on activait un
asset dont les données de contexte manquaient sans que rien ne le dise
au moment utile.

**Mécanique (révisé 2026-12-11).** `asset enable` demande ce qui
**manque** — ou ce qui mérite une décision — parmi les valeurs des
fragments apportés et de leurs dépendances (fermeture `tools/deps`,
`depends.settings`) : feuilles déclarées plus chemins `x-*` (l'exigence
vient de là). Valeur **déjà active** = signalée avec sa valeur, jamais
demandée ; valeur **désactivée** = demandée (`Entrée` = **réactiver**,
`m` = modifier, `v` = laisser de côté — elle reste en sommeil) ; valeur
**absente** = `m` = saisir, `Entrée` = laisser vide ; `a` = **abandonner
l'activation**, interruption totale **sans rien modifier** ; un requis
n'est jamais vidé ni sauté (gardé, saisi, ou abandon). Toute autre
frappe rappelle les touches. Par élément de liste, un prompt par
occurrence avec son libellé. `--review` reprend l'ancien assistant
complet : toutes les valeurs repassées, l'existante proposée comme
valeur antérieure (`Entrée` = garder). Chaîne :
`tools/project_settings/fill.py` (assistant — `review_entries`,
confrontation, récapitulatif), `common/prompt.py` (saisie `ask`,
isatty), `project_settings/edit.py` (écriture ciblée, valeurs
désactivées). La confrontation utilise `check_paths` : « manquant » veut
dire exactement `missing_required=` du fichier d'état. Après
l'activation, l'état est régénéré et la copie `agent/settings/`
resynchronisée par la couche CLI.

**Révision (2026-12-11).** L'assistant complet (2026-11-21) repassait
**toutes** les valeurs, y compris les renseignées : une donnée connue
exigeait une confirmation muette (`Entrée`) — une série de touches sans
information, dénoncée par les utilisateurs (« la valeur est déjà
présente, pourquoi la demande-t-il ? »), et qui masquait la vraie
décision : réactiver une valeur désactivée était un effet de bord
invisible (le réveil de fin de parcours l'écrivait sans le dire).
Désormais : les valeurs actives sont **signalées avec leur valeur**,
seules les manquantes et les désactivées sont demandées (le prompt
désactivée dit « Entrée = réactiver »), et la relecture complète reste
derrière `--review`.

**Replis — saisie obligatoire (2026-11-22, 2026-11-23).** Sans
interaction possible (script, CI, `--json`, EOF), un **requis** manquant
fait échouer l'activation **avant toute modification d'état** — un repli
silencieux (« liste puis on continue ») laissait activer un asset en
contexte incomplet, exactement ce que la saisie devait empêcher.
L'automatisation pré-remplit `project-settings.yaml`. En interactif, un
requis n'est jamais sauté : gardé, saisi, ou **abandon** (interruption
totale sans modification). Restent de simples avertissements : les
recommandés manquants et les données non scalaires (`people`, une
liste) ou sans clé correspondante — jamais saisies au prompt, signalées
pour un remplissage manuel. En mode container, le lanceur `boilersuit`
n'alloue le TTY Docker que si l'appelant en a un : les prompts marchent
depuis un terminal, un pipe reste non interactif.

**Tests.** `tools/tests/test_project_settings_edit.py` (écriture
ciblée), `tools/tests/test_project_settings_fill.py` (collecte, replis,
intégration `cmd_enable`).

### Valeurs désactivées (2026-11-22, vocabulaire 2026-11-23)

**Pourquoi.** Un fragment désactivé laissait ses valeurs dans le
contexte : tolérées par la validation, mais sans statut — et perdues si
on les supprimait. Le besoin : les **retirer sans les détruire**, et
les **reproposer à la réactivation**.

**Mécanique.** `asset disable` propose (confirmation `[o/N]`, jamais
silencieux ; hors TTY : simple signalé) de retirer les valeurs
orphelines — chemins les plus externes remplis, détenus **seul** par un
fragment désactivé (un chemin encore porté par un fragment actif ne
bouge pas). La valeur est commentée en place :

    # [désactivée 2026-11-23 repository.gitlab.url]   url: "https://…"

Le marqueur garde date **et chemin** ; la ligne d'origine est capturée
verbatim (indentation comprise), la réversibilité est au caractère près
(« retiré » est la forme historique du 2026-11-22, toujours lue). À la
réactivation, la valeur désactivée redevient simplement **la valeur par
défaut de l'assistant** (voir ci-dessus) — aucun traitement particulier,
le réveil des unités est mécanique et le texte n'est pas écrit en cas
d'abandon. Granularité y compris les champs dispersés des listes
(`people.*.gitlab_username`, un prompt par intervenant avec son libellé).

**Choix de conception (pourquoi le commentaire, et pas…).**
- **Préfixe `_` sur la clé** : le schéma est strict
  (`additionalProperties: false`) — `_url` deviendrait une propriété
  inconnue (`invalid`) ; et une liste ne se préfixe pas proprement.
- **Réserve latérale** (fichier à part) : la valeur sort de sa place
  structurelle — pour un champ de liste il faudrait la réassocier par
  index ou par identité (fragile). Le commentaire en place n'a aucune
  coordonnée à mémoriser.
- **Supprimer** : la perte de données de contexte est une douleur déjà
  connue (valeurs effacées par une resync) — jamais.

**Garde-fous (piège structurel).** Jamais commenter une ligne isolée
**dans** un bloc désactivé ni **une ligne d'item de liste** (`- name: …`
est l'item lui-même : le commenter ferait disparaître l'item et
casserait la liste — `edit.retire` refuse, le bloc parent couvre ce
cas). Un bloc désactivé est rétabli **en entier** (le réveil est
mécanique) ; la relecture, elle, reste valeur par valeur.

**Tests.** `SommeilTest` (edit : aller-retour caractère près,
marqueurs, garde-fous) et les tests de `test_project_settings_fill.py`
(assistant complet, abandon transactionnel, valeurs désactivées
reproposées, champs de liste par élément, désactivation).

### Choix de conception (pourquoi)

- **JSON Schema plutôt qu'une liste de chemins** : types, formats
  (uri, email), structure des sous-éléments (`people`,
  `conventions.main_branches`, `tickets.labels`), propriétés inconnues
  refusées
  (`additionalProperties: false`, strictesse validée — elle attrape les
  fautes de frappe) — plus l'aide à la saisie dans les IDE
  (`yaml-language-server`).
- **`urls` ouvert aux noms d'environnements libres** : un projet peut
  avoir un environnement hors triptyque local/staging/production (ex.
  `pre-production`) et doit pouvoir donner son URL ; `environments`
  accepte déjà les noms libres. Les clés de `urls` sont donc validées
  par un motif (minuscules, chiffres, tirets) et non par une liste
  fermée ; les trois clés canoniques restent exigées en présence
  (`x-required`). Le motif les exclut explicitement (lookahead) : elles
  sont décrites dans `properties` (aide à la saisie des IDE) et, le
  motif les couvrant aussi sinon, une valeur fautive produirait deux
  violations identiques pour un même chemin.
- **Extensions `x-required` / `x-recommended`** : JSON Schema ne connaît
  que `required` (clés directes d'un objet), alors que la sémantique
  historique obligatoire/recommandée s'exprime en chemins points
  (`repository.gitlab.url`) et alimente le fichier d'état lu par les
  agents. `required` standard est donc réservé aux structures
  imbriquées (clé obligatoire dans un élément de `people`) ; une clé
  imbriquée manquante rend le contexte `invalid`, pas `incomplete`.
- **Schéma en `.json`, pas en YAML** : le parseur YAML minimal
  (`project_settings/yaml.py`) refuse les collections flow, formes
  naturelles en JSON Schema (`type: [string, "null"]`) ; le JSON est lu
  par la bibliothèque standard.
- **Valeur vide = absente** (convention du squelette) : toute violation
  portant sur une valeur absente (null, chaîne vide, collection vide)
  est ignorée par la conformité. `""` sur un champ `format: uri` ne
  produit donc pas d'erreur de format, seulement un chemin obligatoire
  manquant — le squelette neuf reste `incomplete`, jamais `invalid`.

### Migration des instances (2026-11-25)

**Pourquoi.** Le renommage « contexte projet » → « settings » a laissé
des instances en **état mixte** : une génération d'outillage antérieure
recopie l'ancien squelette à côté des nouveaux fichiers, et les
sessions lisaient le squelette vide au lieu des settings remplis
(constaté sur Refonte STGS : dépôt GitLab déclaré mais « non renseigné »,
ticket bloqué à tort).

**Mécanique.** Au premier `start`/`restart`/`sync`,
`migrate_instance_settings` (`tools/instance/settings.py`) :

- renomme les anciens fichiers (`project-context.*` →
  `project-settings.*`) dans la config d'instance **et** les miroirs
  (`agent/context/project-*` → `agent/settings/` — `agent/context/`
  reste dédié aux contextes de session) ; l'ancien manifeste
  `contexts.yaml` devient `settings.yaml`, **reseté au socle** (ses
  listes reflétaient l'ancien défaut « tous actifs », pas des choix
  délibérés — les garder figées reproduiraient l'exigence de données
  hors cible) : les retraits explicites sont conservés et les entrées
  retirées listées dans le rapport, à re-expliciter via
  `asset enable --type settings` ;
- en **état mixte** (les deux générations présentes) : la copie
  régénérée (`.status`, `.example`, `.schema`) et le **squelette** sont
  retirés — squelette = valeurs vides ou identiques au gabarit
  (`_is_skeleton` confronte `project-settings.example.yaml` : sans ce
  comparatif, `exchange_dir: "tmp"` compte pour des données et le
  nettoyage ne joue pas — cas réel de STGS) ; toute **donnée divergente
  est conservée et signalée** (« comparaison humaine requise »), jamais
  supprimée ;
- retire la copie de règle périmée `rules/contexte-projet.md` quand
  `rules/settings-projet.md` est installée (la génération ne purge pas
  les copies de règles) ;
- lit l'ancien nom en repli (`_settings_file`) : `validate-settings`
  avant migration ne dit jamais « absent ».

Tests : `tools/tests/test_settings_migration.py` (10 tests).

### Pièges à connaître

- **`format: uri` silencieux sans l'extra `format`.** La bibliothèque
  `jsonschema` seule ne vérifie pas uri : le `FormatChecker` a besoin de
  l'extra `[format]` (`pip install 'jsonschema[format]'`, voir
  INSTALL.md). Sans lui, la validation URI laisse passer n'importe quoi
  **sans signaler quoi que ce soit** (constaté sur jsonschema 4.26).
  Le format `email` est vérifié nativement. Le test
  `test_format_violation_is_invalid` échoue si l'extra est absent : il
  tient lieu de check.
- **`resolve_path` descend dans les listes** (`people.0.email`) : les
  chemins d'erreur jsonschema s'y rapportent. Les chemins
  `x-required`/`x-recommended`, eux, restent limités aux mappings.
- **`agent/settings/project-settings.yaml` est une copie, pas la source.**
  La source de vérité vit dans le HOME d'instance
  (`opencode-home/<instance>/.config/opencode/project-settings.yaml`) ;
  `sync_agent_context` la **duplique** vers `agent/context/` à chaque
  synchro (l'agent n'a pas accès au HOME d'instance). Éditer le miroir
  fonctionne… jusqu'à la prochaine synchro, qui le régénère et efface
  la modification (constaté le 2026-11-20 : une déclaration
  `repository.github` posée dans le miroir a disparu au `restart`
  suivant). Voir INSTALL.md § 3.2 pour l'emplacement à éditer.
- **Import tardif de `jsonschema`** : l'import est local à
  `check_schema`, pour que le parseur YAML et les contrôles de présence
  restent sans dépendance. Bibliothèque absente → `YamlError` explicite
  (code 3) portant la commande d'installation.

### Faire évoluer le contexte

Ajouter une catégorie (services, documentation, domains, …) = déclarer
un **fragment de schéma** dans `settings/<nom>/` (contribution
`schema.json`, métadonnées `fragment.yaml`, dépendances et exigences),
sans modification de code. `context check` contrôle la cohérence ;
`asset enable|disable` pilote son activation (manifeste
`settings.yaml`) ; la synchronisation régénère le schéma assemblé de
chaque instance (l'ancien `project-settings.schema.yaml` a été retiré en
2026-11, la copie du schéma remplacée par sa génération en 2026-11-17).
