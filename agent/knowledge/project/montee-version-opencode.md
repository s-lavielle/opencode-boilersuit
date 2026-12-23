# Montée de version d'OpenCode

> Première rédaction : 2026-12-22, lors de la montée 2.3.2 → 2.6.7
> (branche `feature/montee-opencode-2.6.7`, merge `6f68201` sur `main`).
> Complète la procédure d'INSTALL-dev « Version d'OpenCode Server » par la
> méthode de vérification et les points opérationnels des releases.

## Où la version est épinglée

Le binaire OpenCode du conteneur vient des **releases officielles** d'
`anomalyco/opencode` : archive glibc `opencode-linux-<arch>.tar.gz`,
extrait à la racine de l'archive (`opencode`), installée dans
`/usr/local/bin`.

Deux paires d'ARG dans le `Dockerfile` (avant **et** après le `FROM`),
toujours mises à jour **ensemble** :

- `ARG OPENCODE_VERSION` — tag de release, sans le `v` ;
- `ARG OPENCODE_SHA256` — empreinte de l'archive ;
- `ARG OPENCODE_ARCH` — `x64` par défaut (`arm64`, `x64-baseline`), son
  empreinte change avec.

L'empreinte est le **digest** de l'asset affiché dans la release GitHub
(`digest: sha256:…`), à recouper avec `sha256sum` de l'archive
téléchargée avant de l'épingler (identiques constaté en 2.6.7).

La version n'existe que dans l'image construite : `boilersuit start` et
`restart` vérifient et construisent l'image à chaque exécution (lot
`fix/start-version-epinglee`, 2026-12-23 — avant, `start` servait
l'image déjà en place : une réinstallation sur une machine déjà équipée
restait sur l'ancienne version). Changer les ARG puis `restart` suffit
pour que la montée prenne effet.

## Vérification avant montée (méthode, 2026-12-22)

Le socle consomme une surface étroite d'OpenCode ; la vérifier sur le
**binaire neuf** avant de changer l'épinglage :

1. télécharger l'asset de la release cible ; `sha256sum` ≠ digest
   officiel = archive douteuse ;
2. `tar -tzf` : le layout reste `opencode` à la racine ;
3. `opencode --version`, puis `serve --help` et `api --help` : les flags
   `serve --hostname / --port / --service` et la forme `api get <chemin>`
   sont présents ;
4. test de fumée : `OPENCODE_PASSWORD=… opencode serve --hostname
   127.0.0.1 --port <port libre>` puis `curl -u opencode:<password>` sur
   `/api/info` et `/api/plugin` — attendu **200 avec** l'auth Basic,
   **401 sans** ;
5. suite de tests du dépôt verte (`python3 -m unittest discover -s
   tools/tests -t tools`) avant livraison.

## Points opérationnels des releases 2.4.x → 2.6.x

À traiter au déploiement des instances, pas dans le code du socle :

- **`opencode.db` : migrations forward-only** (v2.6.0) — aucun retour
  arrière. Sauvegarder chaque base **par l'API SQLite `backup`** avant
  montée (une copie `cp` d'une base en mode WAL est incohérente).
- **Auth Basic** (v2.6.0) : le serveur applique `config.username` au
  couple envoyé (`opencode:<password>`) — vérifier l'accord username /
  config.
- **`opencode api` streamé** (v2.4.5) : la sortie arrive au fil de
  l'eau ; un script qui attend un buffer complet peut voir la forme
  changer.
- **Client Desktop** : un décalage de version affiche un avertissement à
  la connexion — monter les clients de concert.
- **Web UI / reverse proxy** (v2.6.0) : garder `Cache-Control: no-cache`
  et `ETag` sur `app.js` / `app_bg.wasm` ; WebAssembly JSPI requis côté
  navigateur.
- **Expériences supprimées** (v2.6.7) : `env_secrets` (les valeurs
  stockées sont purgées à la montée), `idle_compaction`, `wait` — retirer
  ces clés des configs d'instance si présentes.
- **SQLite système** (v2.4.1) : un opérateur JSON est requis (problème
  connu sur vieux SQLite, ex. macOS 12) ; Debian bookworm est suffisant.

## Piège de lecture du dépôt (constaté 2026-12-22)

Le checkout principal du poste peut être sur une **autre branche** que
`main` (ex. `wip/boilersuit-complet`, qui porte `agent/`, `plugins/`,
`patches/` — absents de `main`). Une analyse portant sur `main` doit lire
le contenu de `main` (worktree dédié, `git show main:<fichier>`), et non
le répertoire principal : vérifier `git branch --show-current` avant de
conclure sur le contenu du dépôt.

## État (2026-12-22)

- `main` épinglé en **2.6.7** (`528ca8f3…8ba87217`), suite de tests
  verte (353 tests, 1 ignoré).
- Sur les releases intermédiaires, seules les notes publiques ont été
  analysées (pas le code des PR).
