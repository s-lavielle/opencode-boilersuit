# Module `thunderbird` — contacts et calendriers via Thunderbird

Élément **optionnel** — activé/désactivé à la demande. Les emails sont
accessibles sans Thunderbird via les modules mail (`mail-mini`,
`mail-imap`) ; ce module couvre en plus les **contacts et calendriers**
*via* Thunderbird.

MCP Thunderbird : projet open source (licence MIT)
[`mareurs/thunderbird-mcp`](https://github.com/mareurs/thunderbird-mcp) :
une extension Thunderbird (serveur HTTP local) et un binaire Rust qui la
relaie en stdio aux clients MCP.

```text
OpenCode ──stdio──▶ thunderbird-mcp-linux-x86_64 ──HTTP :45678──▶ extension ──▶ Thunderbird
```

## Prérequis (installés sur l'hôte)

C'est le **seul module posé sur l'hôte** — son binaire y est monté en
lecture seule dans le conteneur :

* Thunderbird 115 ou ultérieur (vérifié avec 140 ESR) ;
* l'extension **« MCP Server »** (v0.1.1), qui écoute sur
  `127.0.0.1:45678` ;
* le binaire `thunderbird-mcp-linux-x86_64` (v0.1.1) dans
  `~/thunderbird-mcp/`.

### Extension

Deux options :

* depuis la galerie officielle : Thunderbird → **Add-ons and Themes** →
  rechercher « MCP Server » → Installer
  ([addons.thunderbird.net](https://addons.thunderbird.net/en-US/thunderbird/addon/mcp-server/)) ;
* ou depuis le fichier `mcp-server.xpi` de la release (Add-ons and
  Themes → roue crantée → Install Add-on From File), puis redémarrer
  Thunderbird.

Au premier démarrage, l'extension crée **elle-même** le fichier
`~/.thunderbird-mcp-auth` (secret partagé avec le binaire). Pas de
configuration manuelle de ce fichier.

### Binaire

Télécharger l'asset `thunderbird-mcp-linux-x86_64` de la
[release v0.1.1](https://github.com/mareurs/thunderbird-mcp/releases/tag/v0.1.1) :

```bash
mkdir -p ~/thunderbird-mcp
curl -fsSL -o ~/thunderbird-mcp/thunderbird-mcp-linux-x86_64 \
  https://github.com/mareurs/thunderbird-mcp/releases/download/v0.1.1/thunderbird-mcp-linux-x86_64
chmod +x ~/thunderbird-mcp/thunderbird-mcp-linux-x86_64
```

Vérification d'intégrité (asset v0.1.1) :

```bash
sha256sum ~/thunderbird-mcp/thunderbird-mcp-linux-x86_64
# attendu : d86e8275937583de6adfc457c92431c953712863f11eeffc94f1db44aa795d3c
```

Alternative : compiler depuis les sources (Rust stable) —
`git clone https://github.com/mareurs/thunderbird-mcp && cargo build
--release`, le binaire est alors `target/release/thunderbird-mcp` (le
renommer ou adapter le chemin dans `config/opencode.jsonc`).

⚠️ `~/.thunderbird-mcp-auth` est un secret : ne jamais le versionner ni
l'afficher (`cat` interdit).

## Activation

```bash
./boilersuit asset enable <projet> thunderbird --type module
./boilersuit restart <projet>
```

Aucun script d'image : les montages (`~/thunderbird-mcp`,
`~/.thunderbird-mcp-auth`) vivent dans le fragment Compose du module et
ne sont fusionnés que s'il est actif.

## Vérification

```bash
ls -l ~/.thunderbird-mcp-auth
curl -s -o /dev/null -w '%{http_code}\n' http://127.0.0.1:45678/
```

Un code quelconque (y compris `4xx`) prouve que le serveur de
l'extension répond ; `000` ou timeout = extension inactive ou non
installée.

## Dépannage

Thunderbird MCP `disconnected` : extension inactive, binaire ou fichier
d'authentification absents — vérifier les deux, puis `restart`.

## Désactivation

```bash
./boilersuit asset disable <projet> thunderbird --type module
./boilersuit restart <projet>
```

Facultatif : `rm -rf ~/thunderbird-mcp ~/.thunderbird-mcp-auth`.

## Limites connues

Staléité IMAP, dossier spam, `create_event` dialogué… : voir le README
du projet amont.

## Règles de session

`rules/usage.md` et `rules/session-mail.md`.
