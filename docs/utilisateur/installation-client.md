# Installer le client graphique

OpenCode Desktop est l'interface utilisée pour discuter avec les
instances ; il s'installe **sur l'hôte**, une fois, et se connecte à
chaque instance ([INSTALL.md](../../INSTALL.md) § 3.2). Cette page
donne la procédure normalisée pour l'installer ou le mettre à jour —
`boilersuit client` en sert chaque étape.

```bash
./boilersuit client status [<projet>]    # où en est-on
./boilersuit client install              # télécharge et installe
```

## Ce qui doit correspondre

- **Le serveur** est épinglé par le dépôt : `OPENCODE_VERSION` dans le
  `Dockerfile` (ex. `2.6.7`). C'est la **version de référence**.
- **Le client Desktop** se distribue en « latest » seulement — aucun
  build épinglé : il n'a pas de version à faire correspondre. Un
  Desktop récent parle à tous les serveurs de la série.
- `client status` affiche les deux ; avec un projet, il dit si le
  serveur de l'instance est en phase avec la référence.

## La procédure

### 1. Voir où en est-on

```bash
./boilersuit client status
```

La commande affiche la plateforme, la version de référence et le build
attendu. Pour le client lui-même, le contrôle se fait sur l'hôte :

```bash
dpkg -l | grep -i opencode     # un client installé par paquet ?
ls /opt/OpenCode               # l'application elle-même
```

La commande vit dans l'image d'outillage : elle ne voit pas les paquets
de l'hôte — ces contrôles s'y lancent, pas ailleurs.

### 2. Installer (ou mettre à jour)

```bash
./boilersuit client install
```

La commande fait tout :

1. elle détecte la plateforme (`uname -m` → variante `amd64` ou
   `arm64`) et télécharge le build adapté dans `tmp/` ;
2. elle exécute la chaîne d'installation **sur l'hôte**, via le relais
   de commandes (`boilersuit.client.install`) : détection et retrait de
   l'ancien client (paquets `opencode*`, quel que soit son nom de
   paquet), puis installation du `.deb` ;
3. l'étape système ouvre une **fenêtre de mot de passe** (pkexec) :
   l'installation reste une action consentie par l'humain, et rien ne
   s'exécute sans elle.

Pour macOS, Windows ou une AppImage, les liens de téléchargement :
[opencode.ai/docs](https://opencode.ai/docs/).

### 3. Connecter l'instance et vérifier

```bash
./boilersuit pair <projet>             # lien d'appairage (INSTALL.md § 3.2)
./boilersuit client status <projet>    # le serveur annonce la référence
```

Le port est propre à chaque instance : jamais supposé à `4096`
([projets.md](projets.md)).

## Repli manuel

Si le relais hôte n'est pas disponible (démon non démarré —
`boilersuit start` le relance) ou si la fenêtre pkexec est annulée, la
commande l'affiche et s'arrête là. La même procédure, à la main :

```bash
curl -fL -o tmp/opencode-desktop-linux-amd64.deb \
  https://opencode.ai/update/api/latest/desktop/opencode/opencode-desktop-linux-amd64.deb
dpkg -l | grep -i opencode                    # un ancien client ?
sudo apt remove --purge <ancien-paquet>       # si oui
sudo apt install ./tmp/opencode-desktop-linux-amd64.deb
```

Les données du client (`~/.config/ai.opencode.desktop/` : connexions,
workspaces) sont **conservées** d'une installation à l'autre ;
supprimez-les seulement pour repartir d'un client vierge. Une AppImage
se supprime par son fichier.

## Mise à jour

Reprendre à l'étape 2 : un seul passage suffit — l'ancien client est
retiré dans la même foulée que l'installation du nouveau.

## Pour aller plus loin

| Besoin | Référence |
|---|---|
| Les commandes en détail | [commandes.md](../commandes.md) |
| Connecter le client à une instance | [INSTALL.md](../../INSTALL.md) § 3.2 |
| OpenCode Desktop lui-même | [opencode.ai/docs](https://opencode.ai/docs/) |
