# opencode-session-info

Le volet **« Informations de session »** : un tableau de bord latéral que
l'agent remplit pendant la session — l'**état actuel** (valeurs suivies,
mises à jour en place) et l'**histoire** (journal daté), pour savoir où
en est une session sans l'ouvrir.

Quand une session travaille longtemps, ce qu'il faut savoir — l'étape en
cours, la décision prise, ce qui bloque, le lien utile — se dilue dans le
fil de conversation. Ce plugin donne à l'agent un endroit où le poser,
et à l'utilisateur un endroit où le lire.

## Principe

```
agent ──panel_publish / panel_set──▶ plugin serveur (storage par session)
                                          │
        volet latéral (GUI, poll 10 s) ◀──┴── /api/rpc/session-info/info
             │
             ├── valeurs suivies : arbre par section (remplacées à l'identique)
             └── journal        : entrées datées (append-only)
```

Deux mécanismes, deux usages :

| | **Journal** — `panel_publish` | **Valeurs suivies** — `panel_set` |
|---|---|---|
| Pour | les événements datés : jalon franchi, décision prise, alerte survenue | les informations qui changent : état, étape, valeur courante |
| Comportement | append-only, horodaté | même clé = même emplacement : **la valeur remplace** |
| Correction | `panel_unpublish(id)` | `panel_unset(section, key)` |

Les clés à points portent les **sous-niveaux** : `panel_set(key="groupe.cle_a")`
et `panel_set(key="groupe.cle_b")` groupent sous « groupe » dans le volet,
indentés.

## Ce qu'il n'est pas

- **ni un gestionnaire de tâches** (`todowrite`/`todoread`) : pas de statut
  de tâche, pas de relance — une todo-liste a sa place ailleurs ;
- **ni un moteur d'objectifs** (`/goal`) : il ne décide de rien, ne
  relance rien, ne prouve rien — il *montre* ;
- **ni un moniteur de métriques** : les données viennent de l'agent, pas
  de l'observation automatique.

Il se pose en **tableau de bord ouvert** : le contenu est ce que l'agent
y met, dans des sections que vous choisissez.

## Installation

1. copier ce répertoire dans `<config-dir>/plugins/session-info/` — ou
   référencer le paquet dans `opencode.json(c)` :

   ```jsonc
   {
     "plugins": ["opencode-session-info"]
   }
   ```

2. redémarrer (ou laisser le rechargement à chaud faire).

La partie GUI (`gui-experimental.cjs`, pré-construit et commité) s'affiche
dans les clients qui chargent les plugins GUI (OpenCode Desktop, UI web).

## Usage

Cinq outils, une invocation par information :

| Outil | Fait |
|---|---|
| `panel_publish(section, content)` | journalise un événement daté |
| `panel_set(section, key, value)` | pose / **met à jour** une valeur suivie |
| `panel_unset(section, key)` | retire une valeur suivie |
| `panel_unpublish(id)` | retire une entrée du journal (correction) |
| `panel_info()` | lit le modèle complet (valeurs + journal avec identifiants) |

À la prompt, l'agent traduit l'intention :

> « mets à jour l'étape courante : revue des retours »
> → `panel_set(section="etat", key="etape.courante", value="revue des retours")`

Une règle de discipline (« quand tu franchis un jalon, publie-le ») rend
les prompts optionnels : le volet se remplit tout seul.

## Sections

Le vocabulaire est **celui de votre déploiement** : le plugin n'impose
ni section ni libellé, ni la nature des données qui s'y posent. Il se
déclare par les options du plugin — `sections` (identifiants ordonnés,
qui ferment le vocabulaire : une section inconnue est refusée) et
`labels` (libellés affichés) :

```jsonc
{
  "plugins": [
    ["opencode-session-info", {
      "sections": ["session", "etat", "decisions"],
      "labels": { "etat": "État", "decisions": "Décisions" }
    }]
  ]
}
```

Sans `sections`, le vocabulaire est **ouvert** : toute section est
acceptée et affichée par sa clé (`labels` s'applique quand même). Dans
les deux cas, le volet reçoit le vocabulaire avec le modèle — une section
portée par les données mais absente du vocabulaire s'affiche après, avec
sa clé pour libellé.

## Exemple complet

Une session qui prépare une **livraison**. Le vocabulaire est le nôtre —
`etat` (ce qui est vrai maintenant), `decisions` (ce qui a été tranché),
`liens` (références utiles) ; `session` reste aux plugins qui publient
leur contexte.

Configuration du déploiement :

```jsonc
{
  "plugins": [
    ["opencode-session-info", {
      "sections": ["session", "etat", "decisions", "liens"],
      "labels": { "etat": "État", "decisions": "Décisions", "liens": "Liens" }
    }]
  ]
}
```

Au fil de la session, l'agent publie — une invocation par information :

```text
panel_set(section="etat", key="livraison", value="2.1 — en préparation")
panel_publish(section="decisions", content="Gel des fonctionnalités vendredi ; ensuite, correctifs seuls.")
panel_set(section="etat", key="verification.tests", value="12/12 verts")
panel_set(section="etat", key="verification.revue", value="en attente de Marie")
panel_set(section="liens", key="recette", value="https://recette.exemple.net")
```

La livraison avance : **même clé, la valeur remplace** — pas de doublon :

```text
panel_set(section="etat", key="livraison", value="2.1 — en recette")
```

La revue est faite : cette ligne n'a plus lieu d'être, elle se retire.
Une entrée de journal erronée se corrige — `panel_info` donne son
identifiant :

```text
panel_unset(section="etat", key="verification.revue")
panel_info()          → retrouver l'id de l'entrée fausse
panel_unpublish(id="1797284164380-k3f9x2")
```

Le volet latéral « Informations de session » affiche alors, par section
(dans l'ordre de la config), les valeurs suivies en arbre — les clés à
points deviennent des sous-niveaux — au-dessus du journal :

```text
État
  livraison          2.1 — en recette            14:32
  verification
    tests            12/12 verts                 14:28
Décisions
  Gel des fonctionnalités vendredi ; ensuite,
  correctifs seuls.                             14:12
Liens
  recette            https://recette.exemple.net  14:35
```

Les sections sans données ne s'affichent pas (ici `session`), et chaque
ligne porte l'heure de sa dernière mise à jour.

## Architecture

- `index.ts` — partie serveur : modèle (journal + valeurs suivies),
  outils agent, contrat RPC ;
- `rpc.ts` — contrat typé, exporté (`opencode-session-info/rpc`) pour que
  d'autres plugins l'importent sans charger l'implémentation ;
- `gui-src/` → `gui-experimental.cjs` — partie GUI (volet latéral), bundle
  CommonJS unique pré-construit (`npm run build` dans `gui-src/`).

Le stockage est par session (`storage` du plugin) : insensible à la
troncature d'historique de la conversation, plafonné (200 entrées, 200
valeurs — les plus anciennes tombent).

## Licence

MIT — voir [LICENSE](LICENSE).
