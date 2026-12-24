# Surcharges de configuration

> Public : utilisateurs d'opencode-boilersuit qui veulent adapter la
> configuration OpenCode **d'une instance** sans toucher au socle.

## En bref

L'`opencode.jsonc` d'une instance est un **artefact résolu**, pas un
fichier à éditer : à chaque amorçage, boilersuit y fusionne la **base**
du dépôt, les **modules actifs** et votre **surcharge**. Toute
personnalisation vit donc dans un petit fichier voisin — le seul que
vous écrivez :

```text
opencode-home/<instance>/.config/opencode/opencode.surcharge.jsonc
```

La surcharge sait **ajouter**, **surcharger** (y compris une seule
option d'un bloc) et **compléter une liste** (`$append`) ; la
**suppression** d'un réglage de base est prévue (`$remove`) mais pas
encore implémentée. Rien à lancer : la résolution est discrète — elle a
lieu à chaque `start`/`restart` et à chaque changement d'état
(`module enable|disable`, `provider add|remove`).

## En détail

### Les quatre pièces

| Pièce | Emplacement | Qui y touche |
|---|---|---|
| base | `config/opencode.jsonc` du dépôt boilersuit | le socle (versionné) |
| modules actifs | *calculés* (MCP, plugins, règles des modules actifs) | `boilersuit module enable\|disable` |
| **surcharge** | `opencode.surcharge.jsonc`, config-dir de l'instance | **vous**, à la main |
| artefact | `opencode.jsonc`, même répertoire | **personne** — en-tête « ne pas éditer » |

L'ordre de fusion est celui de la table : base, puis modules, puis
surcharge — **la dernière couche a le dernier mot**. Le config-dir d'une
instance est `opencode-home/<nom>-<hash>/.config/opencode/`.

### La règle de fusion

- **objet + objet** → fusion profonde, clé par clé : la surcharge gagne
  sur les clés qu'elle porte, **le reste du bloc est préservé** ;
- **scalaire** (chaîne, nombre, booléen) → remplacé ;
- **tableau** → **remplacé en entier** par défaut (comportement
  prévisible : la surcharge dit ce qu'il en est) ;
- **`{"$append": [...]}`** → complète le tableau de base au lieu de le
  remplacer (un item déjà présent n'est pas repris) ;
- **`$…`** : grammaire d'opérateurs **réservée**. `$remove` viendra ;
  tout opérateur inconnu ou pas encore implémenté **refuse la
  résolution**, avec un message qui le dit. Exception : `$schema` est
  une clé de config normale.

Le format est JSONC : commentaires `//` et virgules finales acceptés.

### Les cinq types de surcharge

Tous les exemples s'écrivent dans `opencode.surcharge.jsonc`.

**1. Ajouter un réglage absent de la base.** La clé est simplement posée :

```jsonc
{
  "model": "mimo/mimo-v2.6-pro",
  "username": "sylvain"
}
```

**2. Remplacer une valeur.** La valeur de la base est écrasée :

```jsonc
{
  "shell": "/bin/zsh"
}
```

**3. Surcharger une seule option d'un bloc** (fusion profonde) — le
reste du bloc, y compris ce que fournissent les modules, est préservé :

```jsonc
{
  "mcp": {
    "servers": {
      // le serveur vient des modules : seule sa temporisation change,
      // sa commande et son type restent ceux des modules
      "boilersuit/host-runner": { "timeout": 120000 }
    }
  }
}
```

**4. Remplacer un tableau entier** (comportement par défaut) :

```jsonc
{
  "permissions": [
    { "action": "shell", "resource": "git push *", "effect": "ask" }
  ]
}
```

**5. Compléter un tableau** avec `$append` — la liste de base (celle des
modules comprise) est gardée, la vôtre s'ajoute à la suite :

```jsonc
{
  "instructions": { "$append": ["./docs/CONVENTIONS.md"] },
  "plugins": { "$append": ["./plugins/mon-plugin-local"] }
}
```

**La suppression, plus tard.** Retirer un réglage que la base pose n'est
pas encore possible ; la grammaire est réservée pour ça :

```jsonc
{
  // refusé aujourd'hui, avec un message explicite :
  // « opérateur $remove prévu mais pas encore implémenté »
  "$remove": ["mcp.servers.boilersuit/host-runner"]
}
```

### Cas concrets par famille de réglage

| Vouloir | Écrire |
|---|---|
| un modèle par défaut | `"model": "fournisseur/modèle"` |
| un serveur MCP de plus | `"mcp": {"servers": {"nom": {…}}}` |
| une option d'un serveur des modules | `"mcp": {"servers": {"nom": {"option": …}}}` |
| une règle de plus à charger | `"instructions": {"$append": ["chemin.md"]}` |
| un plugin de plus | `"plugins": {"$append": ["./plugins/nom"]}` |
| une permission | `"permissions": [ {…} ]` (remplace la liste) |
| un provider pour **cette instance** | `"providers": {"id": {…}}` |
| un provider pour **toutes** les instances | plutôt `boilersuit provider add` (écrit la base) |

### Vérifier et diagnostiquer

```bash
./boilersuit config resolve <projet>    # force la résolution (diagnostic)
./boilersuit config explain <projet>    # provenance de chaque clé
```

`config explain` montre d'où vient chaque clé du fichier résolu —
quand une valeur vous étonne, c'est la première chose à regarder :

```text
model                "mimo/mimo-v2.6-pro"        [surcharge]
mcp.servers.boilersuit/host-runner.timeout  120000  [surcharge]
mcp.servers.boilersuit/host-runner.type     "local" [modules]
$schema              "https://opencode.ai/config.json"  [base]
```

### Depuis un ancien opencode.jsonc

Avant ce mécanisme, les réglages d'instance se posaient directement
dans le `opencode.jsonc` de l'instance. La résolution **remplace** ce
fichier : les réglages que vous y avez mis à la main sont à **reporter
dans `opencode.surcharge.jsonc`** (les recopier tels quels — les objets
fusionnent, les tableaux se remplacent).

### Erreurs courantes

| Message | Cause |
|---|---|
| `opérateur $remove prévu mais pas encore implémenté` | suppression pas encore supportée — retirer l'entrée |
| `objet opérateur mal formé` | `{"$append": […]}` accompagné d'autres clés |
| `$append complète une liste (valeur de base : …)` | `$append` visant autre chose qu'une liste |
| `Surcharge illisible : …` | JSONC invalide (virgule en trop mal placée, accolade non refermée…) |
