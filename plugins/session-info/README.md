# opencode-session-info

Le volet **« Informations de session »** : un tableau de bord latéral que
l'agent remplit pendant la session — l'**état actuel** (valeurs suivies,
mises à jour en place) et l'**histoire** (journal daté), pour savoir où
en est une session sans l'ouvrir.

Quand une session travaille longtemps, ce qu'il faut savoir — le lot en
cours, la décision prise, le blocage, le lien utile — se dilue dans le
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
| Pour | les événements : jalon franchi, décision prise, blocage survenu | les informations qui changent : statut d'un lot, branche, étape |
| Comportement | append-only, horodaté | même clé = même emplacement : **la valeur remplace** |
| Correction | `panel_unpublish(id)` | `panel_unset(section, key)` |

Les clés à points portent les **sous-niveaux** : `panel_set(key="lot2.statut")`
et `panel_set(key="lot2.branche")` groupent sous « lot2 » dans le volet,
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

> « mets à jour le statut du lot 2 : en cours »
> → `panel_set(section="avancement", key="lot2.statut", value="en cours")`

Une règle de discipline (« quand tu franchis un jalon, publie-le ») rend
les prompts optionnels : le volet se remplit tout seul.

## Sections

Le vocabulaire est **fermé** (une section inconnue est refusée) : le volet
range et rend par section. Sections par défaut :

`session`, `avancement`, `decision`, `blocage`, `worktree`, `ticket`,
`friction`, `lien`

La section `session` porte la métainformation (profil, mode, ticket…) :
c'est la section où d'autres plugins publient leur contexte.

Personnalisation par les options du plugin :

```jsonc
{
  "plugins": [
    ["opencode-session-info", { "sections": ["etat", "decisions", "risques"] }]
  ]
}
```

Les sections hors défaut s'affichent avec leur clé pour libellé.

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
