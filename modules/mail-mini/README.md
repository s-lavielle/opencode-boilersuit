# Module `mail-mini` — emails (lecture, recherche, brouillons)

Élément **optionnel** — activé/désactivé à la demande. MCP `mailmini` :
projet open source (licence MIT)
[`florianbuetow/imap-mini-mcp`](https://github.com/florianbuetow/imap-mini-mcp),
un serveur Node qui parle directement au serveur IMAP du fournisseur.
Recherche, lecture (pièces jointes téléchargeables), organisation
(dossiers, labels, étoiles) et brouillons — il ne sait **ni envoyer ni
supprimer** : ces outils n'existent pas, l'envoi reste humain.

```text
OpenCode ──stdio──▶ node /opt/mailmini/dist/index.js ──IMAP :993──▶ serveur IMAP du fournisseur
```

## Prérequis

* une boîte mail IMAP avec mot de passe (ou **mot de passe
  d'application**, de préférence) ;
* Node.js — déjà présent dans l'image.

## Activation

```bash
./boilersuit asset enable <projet> mail-mini --type module
./boilersuit build <projet> && ./boilersuit restart <projet>
```

## Identifiants IMAP

Créer le fichier de credentials :

```bash
printf 'IMAP_HOST=%s\nIMAP_USER=%s\nIMAP_PASS=%s\n' \
  'mail.exemple.fr' 'adresse@exemple.fr' 'mot-de-passe' \
  > ~/.config/opencode/mailmini-mcp.env
chmod 600 ~/.config/opencode/mailmini-mcp.env
```

⚠️ `~/.config/opencode/mailmini-mcp.env` est un secret : ne jamais le
versionner ni en afficher le contenu (`cat` interdit).

## Vérification

```bash
./boilersuit diagnose <projet>
```

Le diagnostic vérifie la présence des variables IMAP dans le conteneur et
celle du binaire dans l'image (`check.sh`).

## Dépannage

`mailmini` `disconnected` : `IMAP_HOST`/`IMAP_USER`/`IMAP_PASS` absents
du conteneur, ou binaire absent de l'image — `diagnose`, puis `build` +
`restart`.

## Désactivation

```bash
./boilersuit asset disable <projet> mail-mini --type module
./boilersuit restart <projet>
```

Le fichier `mailmini-mcp.env` peut alors être supprimé.

## Binaire et version épinglée

Installé **automatiquement** dans l'image au build
(`image/install.sh`, commit épinglé) — aucune action requise. Mise à
jour de la version épinglée : [INSTALL-dev.md](../../INSTALL-dev.md).

## Règles de session

`rules/usage.md` (choix de l'outil) et `rules/session-mail.md`
(ouverture de session).
