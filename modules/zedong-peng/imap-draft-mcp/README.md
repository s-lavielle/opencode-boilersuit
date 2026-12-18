# Module `mail-imap` — emails (search, read, draft) — en retest

Élément **optionnel** — activé/désactivé à la demande.

> Module conservé en l'état pour **retest après la montée de version
> d'OpenCode** : les appels d'outils échouaient après le premier appel
> (erreurs avalées — bugs amont opencode #60102 et #63555), corrigés en
> 2.3.2. La voie par défaut est le module `florianbuetow/imap-mini-mcp`.

MCP `zedong-peng/imap-draft-mcp` : projet open source (licence MIT)
[`zedong-peng/imap-draft-mcp`](https://github.com/zedong-peng/imap-draft-mcp),
un binaire statique qui parle directement au serveur IMAP du
fournisseur. Il expose trois outils (`search`, `read`, `draft`) et ne
sait **ni envoyer ni supprimer** : le binaire ne contient aucun code
SMTP, l'envoi reste humain. Les brouillons préparés par les agents sont
relus et envoyés depuis le client mail de l'utilisateur.

```text
OpenCode ──stdio──▶ imap-draft-mcp ──IMAP :993──▶ serveur IMAP du fournisseur
```

## Prérequis

* une boîte mail IMAP avec mot de passe (ou **mot de passe
  d'application**, de préférence).

## Activation

```bash
./boilersuit asset enable <projet> mail-imap --type module
./boilersuit build <projet> && ./boilersuit restart <projet>
```

## Identifiants IMAP

Créer le fichier de credentials :

```bash
printf 'EMAIL_CREDENTIALS=%s\n' 'adresse@exemple.fr:mot-de-passe:imap.fournisseur.fr' \
  > ~/.config/opencode/zedong-peng.imap-mcp.env
chmod 600 ~/.config/opencode/zedong-peng.imap-mcp.env
```

> **Migration (2026-12-18)** : ce fichier s'appelait auparavant
> `imap-mcp.env` ; un fichier existant se **renomme** plutôt que de se
> recréer.

Format : `adresse:mot-de-passe[:hôte-imap[:port]]` — sans hôte, il est
deviné depuis le domaine ; port 993 avec TLS par défaut.

⚠️ `~/.config/opencode/zedong-peng.imap-mcp.env` est un secret : ne jamais le
versionner ni en afficher le contenu (`cat` interdit).

## Vérification

```bash
./boilersuit diagnose <projet>
```

Le diagnostic vérifie la présence de `EMAIL_CREDENTIALS` dans le
conteneur et celle du binaire dans l'image (`check.sh`).

## Dépannage

`mail-imap` `disconnected` : `EMAIL_CREDENTIALS` absent du conteneur, ou
binaire absent de l'image (module non actif au build) — `diagnose`, puis
`build` + `restart`.

## Désactivation

```bash
./boilersuit asset disable <projet> mail-imap --type module
./boilersuit restart <projet>
```

Le fichier `zedong-peng.imap-mcp.env` peut alors être supprimé.

## Binaire et version épinglée

Installé **automatiquement** dans l'image au build
(`image/install.sh`, release + SHA256 épinglés) — aucune action
requise. Mise à jour de la version épinglée :
[INSTALL-dev.md](../../INSTALL-dev.md).

## Règles de session

`rules/usage.md` (choix de l'outil) et `rules/session-mail.md`
(ouverture de session).
