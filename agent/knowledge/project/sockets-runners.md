# Sockets des runners MCP : le piège du bind-mount

> Première rédaction : 2026-12-26, après l'incident de l'instance
> `test-c6bdf2` (`connect EACCES` sur les deux sockets). Complète
> `docs/utilisateur/depannage.md` (cas courant) par le comment technique.

## Le symptôme

Les MCP `boilersuit/host-runner` et `boilersuit/project-runner`
échouent au démarrage du serveur OpenCode avec :

```
Erreur socket : connect EACCES /tmp/opencode-host-runner.sock
Erreur socket : connect EACCES /tmp/opencode-project-runner.sock
```

alors que les conteneurs de relais tournent et que les identifiants
(`--user uid:gid` des relais, `user:` du service OpenCode) concordent.
Les deux MCP tombent **ensemble** : c'est une cause commune, pas un
problème du conteneur applicatif `app` (qui n'est requis que pour
exécuter une commande `run`).

## La cause

Le socket du runner est bind-monté dans le conteneur OpenCode
(`/tmp/opencode-*-runner.sock`). Si le fichier socket **n'existe pas au
moment où Docker crée le conteneur**, Docker fabrique un **répertoire
root-owned** à sa place et le monte. Le proxy Node du conteneur tente
`connect()` sur ce répertoire : le noyau teste le **droit d'écriture de
l'inode avant** de constater que ce n'est pas un socket → `EACCES`.

Le conteneur OpenCode réutilisé (« image à jour ») garde ses bind mounts
figés de sa création, même après que les relais ont recréé de vrais
sockets sur le disque : l'échec persiste jusqu'à un arrêt/démarrage.

Diagnostic sur l'hôte : `ls -l opencode-home/<id>/*.sock` — un socket
valide s'affiche `srwxr-xr-x`, le piège affiche un répertoire
(`total 0`).

## Le garde-fou (2026-12-26)

- `tools/runner/lifecycle.py` : `socket_mount_problem(path)` classe le
  chemin (absent, répertoire = piège du bind-mount, fichier ordinaire,
  ou vrai socket `S_ISSOCK` → `None`).
- `tools/cli/commands/lifecycle.py` : `_check_runner_sockets(inst)`
  contrôle les sockets des seuls modules runner actifs ; `cmd_start`
  (avant build et `compose.up()`) et `cmd_restart` (avant
  `compose.up()`) refusent le montage et affichent la réparation.
- Réparation : `boilersuit stop <projet>` puis `boilersuit start
  <projet>` — le stop supprime les sockets (répertoires compris), le
  start les recrée avant le montage.
- Non-régression : `SocketMountProblemTest`
  (`tools/tests/test_runner_lifecycle.py`) et `CheckRunnerSocketsTest`
  (`tools/tests/test_cli_lifecycle.py`).

## Auto-réparation (2026-12-26, seconde passe)

Le « reste connu » de la première passe est levé : un relais « déjà
démarré » au socket disparu est désormais **relancé automatiquement**,
sans plus imposer un stop/start manuel.

- `_start_relay` revalide le socket du relais avant de le déclarer « déjà
  démarré » ; un chemin absent, un répertoire (piège du bind-mount) ou un
  fichier ordinaire le fait traiter comme périmé : `docker rm -f`,
  nettoyage du chemin, relance — et le socket renaît au bind. Attendre
  n'aurait rien changé : `socket_server.py` binde **une fois** au
  démarrage et ne recrée jamais son socket ensuite.
- `_wait_socket` attend un vrai socket (`S_ISSOCK`), plus seulement
  l'existence du fichier — un répertoire passait pour « disponible ».
- Un relais relancé crée un socket **neuf**, donc un inode neuf : le
  conteneur OpenCode déjà en marche garde ses bind mounts d'origine et
  ses proxys MCP resteraient cassés. `cmd_start` l'arrête donc avant le
  `up` quand un relais a été (re)démarré (`RelayStart.started`) — même
  angle mort que `restart` (2026-11-26).
- Le garde-fou `_check_runner_sockets` reste en dernier ressort, avec la
  réparation manuelle (`stop` puis `start`) si l'auto-réparation échoue.
- Non-régression : `WaitSocketTest` et `StartRelayHealTest`
  (`tools/tests/test_runner_lifecycle.py`), `StartSocketsRemontesTest`
  (`tools/tests/test_cli_lifecycle.py`).
