# Ouverture d'URL dans le navigateur de l'hôte

> Première rédaction : 2026-11-24. Concerne `tools/urlrelay.py`,
> `tools/urlrelayd.sh`, le canal de relais `url`
> (`host-runner/relays/url.py`), la commande relais `boilersuit.web.open`
> (`host-runner/commands/open-url.yaml`) et le flux `boilersuit pair`.

## En bref

Ouvrir une page dans le navigateur de l'utilisateur ne peut se faire que
**depuis l'hôte** — et les commandes tournent parfois dans un conteneur
(mode container, image d'outillage sans `xdg-open` ni navigateur). La
réponse : un **démon côté hôte** qui lit une file d'ouverture et appelle
`xdg-open`. La chaîne est la même partout : `xdg-open` local, puis le
démon, puis message avec les causes.

## En détail

### Pièces

| Pièce | Rôle |
|---|---|
| `tools/urlrelayd.sh` | démon hôte : lit la file, appelle `xdg-open`, répond, journalise |
| `tools/urlrelay.py` | client : chaîne d'ouverture et protocole de file |
| `host-runner/relays/url.py` | canal de relais `url` : forme de argv (une URL venue d'un paramètre validé), appel de `urlrelay.open_url` |
| `host-runner/commands/open-url.yaml` | commande relais `boilersuit.web.open` (déclarative, retirable) |
| `boilersuit` (lanceur) | démarre/arrête le démon avec la stack (`start`/`stop`) ; `pair` appelle `urlrelay.open_url` directement |
| commande relais `boilersuit.web.open` | accès des sessions (`host_run`), via le canal `url` |

### Protocole de file (pas de FIFO)

`opencode-home/url-relay/` (dans le checkout, monté au même chemin absolu
partout) :

- demande `<id>.url` — écrite en atomique (`.tmp` puis rename) : le démon
  ne lit jamais une demande à moitié écrite ;
- réponse `<id>.done` — « ok » ou « ko <motif> » ;
- le client retire sa demande dans tous les cas : une réponse tardive
  n'ouvre pas une page oubliée.

Fichiers plutôt que FIFO bloquante : concurrence, crash et reprise
deviennent triviaux.

### Pourquoi ces choix (validés le 2026-11-24)

- **Démon plutôt que relais `host_run`** : en mode container, les alias
  du host-runner s'exécutent dans l'image d'outillage — « l'hôte » glisse
  dans l'image, où `xdg-open` n'existe pas (voir `host-runner.md`). Un
  alias ne peut donc pas ouvrir le navigateur ; le démon, lui, tourne
  réellement sur l'hôte (démarré par le lanceur bash, qui y démarre
  toujours).
- **Bash pour le démon** : c'est la seule pièce vraiment côté hôte, et
  bash y est toujours présent (le lanceur en est) — pas de dépendance
  Python hôte, que le mode container cherche à éviter.
- **Builtin `web.open` (tier « effet visible borné »)** : disponible
  dans tout projet sans configuration (ratifié le 2026-11-24), avec URL
  http(s) seule, validée avant exécution et journalisée (audit du
  host-runner). L'alternative — alias de projet dans
  `host-commands.yaml` — demandait une configuration par projet.
- **Démarrage avec la stack** : `start`/`restart` lancent le démon,
  `stop`/`forget` l'arrêtent, `pair` le relance aussi (il en a besoin
  même sans redémarrage). Jamais depuis l'image d'outillage
  (`OPENCODE_OUTILLAGE=1`) : le démon est une pièce de l'hôte.

### Points à connaître

- Un `xdg-open` toujours vivant après le délai est supposé avoir lancé
  le navigateur (certains restent bloqués dessus) : démon et client
  traitent l'expiration comme un succès.
- Le démon est **par checkout** (file commune) : `stop` l'arrête pour
  tous les projets de ce checkout.
- En session SSH ou sans affichage, aucune voie ne peut ouvrir un
  navigateur : le message de repli donne les causes et le lien à ouvrir
  manuellement.
