# Module `gortex` — graphe de connaissance du code

Élément **optionnel** — activé/désactivé à la demande. MCP `zzet/gortex` :
projet open source [`zzet/gortex`](https://github.com/zzet/gortex), le
graphe de connaissance du code du dépôt : il indexe le dépôt en graphe —
exploration, relations entre symboles, blast radius (« si je change ça,
qu'est-ce qui casse ? ») — et remplace plusieurs lectures de fichiers.

```text
OpenCode ──stdio──▶ gortex (MCP) ──▶ graphe indexé du dépôt
```

## Prérequis

Aucun secret, aucun montage Compose.

## Activation

```bash
./boilersuit asset enable <projet> gortex --type module
./boilersuit build <projet> && ./boilersuit restart <projet>
```

## Vérification

Pas de `check.sh` dédié : vérifier la connexion du serveur avec
`./boilersuit status <projet>`.

## Désactivation

```bash
./boilersuit asset disable <projet> gortex --type module
./boilersuit restart <projet>
```

## Binaire et version épinglée

Installé **automatiquement** dans l'image au build
(`image/install.sh`, `GORTEX_VERSION` épinglée + SHA256 vérifiée) —
aucune action requise. Mise à jour de la version épinglée :
[INSTALL-dev.md](../../INSTALL-dev.md).

## Défaut connu

Crash d'indexation sur dépôts volumineux (masses de fichiers moyens) :
exclusions projet `gortex config exclude add`, seuils
`GORTEX_MAX_FILE_SIZE` / `GORTEX_MEMLIMIT` — voir `errata.md` dans la
knowledge du projet.

## Règles de session

`rules/usage.md` : méthode d'impact (hybride), résolution d'IDs de
symboles, complétude du graphe.
