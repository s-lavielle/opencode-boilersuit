# Dépannage : les cas courants

> Public : **utilisateurs** d'opencode-boilersuit — ceux qui pilotent des
> projets et des sessions de travail. Première rédaction : 2026-12-03.

## En bref

Deux réflexes. **D'abord `boilersuit diagnose <projet>`** : la
vérification détaillée, qui ne modifie rien — recommandée en premier en
cas de problème. Ensuite, **isoler avant de modifier** : la chaîne se
vérifie couche par couche (Docker → conteneur → serveur → MCP → agent),
et un test simple qui isole le problème vaut mieux qu'une reconstruction.
L'installation relève d'[INSTALL.md](../../INSTALL.md) § Dépannages, les
modules de leur `README.md` : ici, les cas du quotidien.

## En détail

### La méthode

1. **`diagnose`** puis, pour la vue courte, `status`
   ([projets.md](projets.md)).
2. **Isoler** : vérifier la chaîne du plus bas vers le plus haut, un
   composant à la fois ; ne jamais modifier plusieurs composants pendant
   un diagnostic.
3. **2 à 3 tentatives** de correction autonome, puis s'arrêter et
   exposer les options avec une recommandation
   ([session-de-travail.md](session-de-travail.md), §4).
4. **Ne jamais masquer** un problème : pas de contournement silencieux,
   pas de test désactivé sans le dire.

### Cas courants

| Symptôme | Cause probable | Remède |
|---|---|---|
| « docker est introuvable » ou « image d'outillage absente » | mode container sans Docker ou sans image | `runtime status` ; construire l'image ou repasser sur le mode hôte ([README](../../README.md) § Image d'outillage) |
| MCP `gitlab disconnected` au démarrage | jeton d'accès absent ou périmé | [module-gitlab.md](module-gitlab.md) — le démarrage n'est pas bloqué pour autant |
| MCP affiché `connected` mais outil absent dans la session | connexion ≠ visibilité : les outils se chargent à l'ouverture de session | reprendre la session ; si persistant, tester le MCP directement |
| Le serveur ne répond pas à l'URL | ce n'est pas forcément le port `4096` | `status` donne le port réel ; OpenCode Desktop doit pointer dessus ([README](../../README.md) § OpenCode Desktop) |
| `start` avertit que le conteneur applicatif (`app`) est absent | projet sans sa stack lancée | **mode dégradé** (git, fichiers, verrou OK) : lancer la stack du projet, ou continuer ainsi |
| « le conteneur en marche ne correspond pas à l'instance courante » | le projet est géré par un **autre checkout** de l'outil | reprendre le bon checkout — un seul à la fois par projet |
| Commandes qui échouent dans le projet | service ou utilisateur `app` nommé autrement | déclarer `app_container` dans les settings ([settings-projet.md](settings-projet.md)) |
| `permission denied` sur le socket Docker | utilisateur hors du groupe `docker` | ajouter au groupe, re-login ([INSTALL](../../INSTALL.md) § Dépannages) |
| Verrou d'essai `OCCUPÉ` | une autre session teste | attendre — **jamais voler un verrou actif** ([lots-et-fenetres.md](lots-et-fenetres.md)) |
| Verrou périmé (jeton refusé après 30 min) | fenêtre trop longue | `worktree force` — toléré **uniquement** sur verrou périmé |
| `restore` répond « rien à faire » | aucun `activate` avant : rien à restaurer | normal, aucun effet de bord |
| `worktree close` refuse (« branche sans amont ») | dépôt sans remote, lot livré en local | nettoyage manuel `worktree remove` (avec confirmation) |
| Settings invalides ou incomplets | valeurs manquantes ou hors schéma | `validate-settings` lit l'état : [settings-projet.md](settings-projet.md) |
| Alias inconnu | faute de frappe ou registre vidé | l'erreur liste les alias ; `alias list` ([projets.md](projets.md)) |

### Ce qui relève d'ailleurs

- **Installation et socle** (fichiers de jetons, permissions, modes
  d'exécution) : [INSTALL.md](../../INSTALL.md) § Dépannages ;
  développement de l'outil : [INSTALL-dev.md](../../INSTALL-dev.md).
- **Un module précis** (MCP, identifiants, prérequis) :
  `modules/<auteur>/<bibliotheque>/README.md`.
- **Les leçons d'incidents passés** : `agent/knowledge/project/errata.md`
  du projet concerné — et le diagnostic détaillé,
  `agent/knowledge/project/diagnostic.md`.

## Pour aller plus loin

- Piloter ses instances : [projets.md](projets.md).
- Worktrees et verrous : [lots-et-fenetres.md](lots-et-fenetres.md).
- Référence technique : [README.md](../../README.md) § Diagnostic,
  § Vérifications, § Commandes Docker utiles.
