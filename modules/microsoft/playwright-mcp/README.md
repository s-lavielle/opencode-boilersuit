# Module `playwright` — navigation web et tests d'interface

Élément **optionnel** — activé/désactivé à la demande. Navigateurs
Playwright installés dans l'image au build (`image/install.sh`) ; MCP
`playwright` pour l'exploration interactive, tests Playwright rejouables
pour la vérification (skill `e2e-playwright`).

## Prérequis : session graphique (X11)

Chromium (Playwright) tourne dans le conteneur et affiche ses fenêtres
sur le bureau de l'hôte. Le montage suivant en dépend — il vit dans le
fragment Compose du module (`compose.yaml`, avec les variables
`DISPLAY`/`XAUTHORITY` et le profil seccomp), fusionné à l'exécution :

```yaml
- ${XAUTHORITY}:/tmp/.Xauthority:ro
- /tmp/.X11-unix:/tmp/.X11-unix:rw
```

Avant le premier démarrage, vérifier :

```bash
echo "$DISPLAY"        # ex. :0 — doit être non vide
echo "$XAUTHORITY"     # chemin d'un fichier .Xauthority existant
ls /tmp/.X11-unix      # socket du serveur X
```

Sous Wayland, XWayland fournit ce socle X11. Si `XAUTHORITY` est vide,
exporter celui de la session, par exemple :

```bash
export XAUTHORITY=/run/user/$(id -u)/gdm/Xauthority
```

⚠️ Sans `DISPLAY` et `XAUTHORITY` définis, le démarrage du conteneur
échoue (spécification de montage invalide dans Compose) tant que le
module est actif.

## Activation

```bash
./boilersuit asset enable <projet> playwright --type module
./boilersuit build <projet> && ./boilersuit restart <projet>
```

## Vérification

Chromium s'affiche sur le bureau de l'hôte.

## Dépannage

* erreur de montage `:/tmp/.Xauthority` au démarrage : `XAUTHORITY` non
  défini (voir « Prérequis » ci-dessus) ;
* Chromium ne s'affiche pas : pas de session X11 / droits X — vérifier
  `DISPLAY`/`XAUTHORITY`, `xhost` et `/tmp/.X11-unix`.

## Désactivation

```bash
./boilersuit asset disable <projet> playwright --type module
./boilersuit restart <projet>
```

Sans le module, plus aucun montage X11 n'est demandé au démarrage.

## Règles de session

`rules/usage.md` : choix de l'outil (MCP vs tests rejouables), feedback
visuel (preuves textuelles d'abord).
