# Dépannage : les cas courants

> Public : **utilisateurs** d'opencode-boilersuit — ceux qui pilotent des
> projets et des sessions de travail. Première rédaction : 2026-12-03.
> Adaptée au socle : 2026-12-18.

## En bref

Deux réflexes. **D'abord `boilersuit diagnose <projet>`** : la
vérification détaillée, qui ne modifie rien — recommandée en premier en
cas de problème. Ensuite, **isoler avant de modifier** : la chaîne se
vérifie couche par couche (Docker → conteneur → serveur → MCP → session),
et un test simple qui isole le problème vaut mieux qu'une
reconstruction. L'installation relève d'[INSTALL.md](../../INSTALL.md) §
Dépannages : ici, les cas du quotidien.

## En détail

### La méthode

1. **`diagnose`** puis, pour la vue courte, `status`
   ([projets.md](projets.md)).
2. **Isoler** : vérifier la chaîne du plus bas vers le plus haut, un
   composant à la fois ; ne jamais modifier plusieurs composants pendant
   un diagnostic.
3. **Ne jamais masquer** un problème : pas de contournement silencieux.

### Cas courants

| Symptôme | Cause probable | Remède |
|---|---|---|
| Un module reste « en attente » | dépendance non satisfaite | `boilersuit module check <projet>` détaille les causes ; `enable --cascade` les tire |
| Un module activé n'apparaît pas dans la session | config non régénérée ou instance non redémarrée | `boilersuit module generate <projet>` puis `restart` ; `build` si le module installe dans l'image |
| « docker est introuvable » ou « image d'outillage absente » | Docker absent de l'hôte, ou image d'outillage non construite | installer Docker ; `./boilersuit outillage build` ([README](../../README.md) § Mode d'exécution) — pas de repli hors conteneur |
| MCP `project-runner` ou `host-runner` absent de la configuration | `opencode.jsonc` de l'instance incomplet ou périmé | vérifier le fichier cité par le diagnostic ; à défaut, `forget` puis `start` recréent l'instance |
| Les deux MCP runner échouent en `connect EACCES /tmp/opencode-*-runner.sock` | socket absent à la création du conteneur : Docker a monté un répertoire à sa place (piège du bind-mount) | `boilersuit stop <projet>` puis `boilersuit start <projet>` ; `start`/`restart` refusent désormais un socket invalide (détail : `agent/knowledge/project/sockets-runners.md`) |
| La config est résolue mais les MCP ne bougent pas | le serveur lit sa config **au démarrage** | `boilersuit restart <projet>` — toute résolution de config s'applique au redémarrage |
| MCP affiché `connected` mais outil absent dans la session | connexion ≠ visibilité : les outils se chargent à l'ouverture de session | reprendre la session ; si persistant, tester le MCP directement |
| Le serveur ne répond pas à l'URL | ce n'est pas forcément le port `4096` | `status` donne le port réel ; OpenCode Desktop doit pointer dessus |
| `start` avertit que le conteneur applicatif (`app`) est absent | projet sans sa stack lancée | **mode dégradé** (git, fichiers OK) : lancer la stack du projet, ou continuer ainsi |
| Commandes qui échouent dans le conteneur applicatif | service ou utilisateur nommé autrement que `app` | surcharger `APP_SERVICE` / `APP_USER` dans `.env.d/<instance>.env` ([projets.md](projets.md)) |
| « le conteneur en marche ne correspond pas à l'instance courante » | le projet est géré par un **autre checkout** de l'outil | reprendre le bon checkout — un seul à la fois par projet |
| `permission denied` sur le socket Docker | utilisateur hors du groupe `docker` | ajouter au groupe, re-login ([INSTALL](../../INSTALL.md) § Dépannages) |
| Un alias `host_run` est refusé | valeur hors du format déclaré, ou alias inconnu | `host_list` donne les alias et leurs paramètres ; `boilersuit hostcheck` valide le catalogue |
| Alias de projet inconnu | faute de frappe ou registre vidé | l'erreur liste les alias ; `alias list` ([projets.md](projets.md)) |

### Ce qui relève d'ailleurs

- **Installation et socle** (fichiers de jetons, permissions, modes
  d'exécution) : [INSTALL.md](../../INSTALL.md) § Dépannages ;
  développement de l'outil : [INSTALL-dev.md](../../INSTALL-dev.md).
- **Le détail des commandes** : [README.md](../../README.md).

## Pour aller plus loin

- Piloter ses instances : [projets.md](projets.md).
- Conduire une session : [session-de-travail.md](session-de-travail.md).
