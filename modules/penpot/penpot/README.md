# Module `penpot` — maquettes Penpot (lecture et écriture)

Élément **optionnel** — activé/désactivé à la demande. MCP `penpot/penpot` :
accès aux **maquettes Penpot** en lecture et en écriture, via le MCP
distant officiel de l'instance Penpot (`design.penpot.app`) — rien n'est
installé dans l'image.

## Clé MCP personnelle

Activer le MCP dans Penpot (votre compte → Intégrations → MCP Server),
puis copier la clé dans le fichier de credentials :

```bash
printf 'PENPOT_MCP_KEY=%s\n' 'votre-cle' \
  > ~/.config/opencode/penpot.penpot-mcp.env
chmod 600 ~/.config/opencode/penpot.penpot-mcp.env
```

> **Migration (2026-12-18)** : ce fichier s'appelait auparavant
> `penpot-mcp.env` ; un fichier existant se **renomme** plutôt que de se
> recréer.

⚠️ `~/.config/opencode/penpot.penpot-mcp.env` est un secret : ne jamais le
versionner ni en afficher le contenu (`cat` interdit).

## Activation

```bash
./boilersuit asset enable <projet> penpot --type module
./boilersuit restart <projet>
```

## Vérification

```bash
./boilersuit diagnose <projet>
```

Le diagnostic vérifie la présence de `PENPOT_MCP_KEY` dans le conteneur
et teste la clé contre le serveur MCP Penpot (`check.sh`).

## Désactivation

```bash
./boilersuit asset disable <projet> penpot --type module
./boilersuit restart <projet>
```

Le fichier `penpot.penpot-mcp.env` peut alors être supprimé.

## Règles de session

`rules/usage.md` (choix de l'outil) et `rules/session-penpot.md`.
