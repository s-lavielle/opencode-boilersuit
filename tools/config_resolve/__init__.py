"""Résolution de la configuration d'instance : base ⊕ modules ⊕ surcharge.

La configuration d'instance (`opencode.jsonc` du config-dir) est un
**artefact dérivé**, plus une copie du gabarit. Trois couches sont
fusionnées à chaque résolution, la dernière ayant le dernier mot :

1. **base** — `config/opencode.jsonc` du dépôt (gabarit du socle) : lue
   à chaque résolution, jamais copiée — elle évolue sans dérive ;
2. **modules actifs** — calculés en mémoire depuis le manifeste de
   l'instance (`modules.yaml`) et le catalogue de modules ;
3. **surcharge** — `opencode.surcharge.jsonc` du config-dir : écrit à
   la main, jamais touché par l'outil.

La résolution est **discrète** : elle se produit à chaque amorçage de
l'instance (`start`/`restart`) et à chaque changement d'état (`module
enable|disable`, `provider add|remove`). Aucune commande n'est à
lancer ; `config resolve|explain` ne servent qu'au diagnostic.

Sémantique de fusion et opérateurs (`$append`, grammaire `$…` réservée) :
voir `merge.py`. Repli des familles : `resolve.py`.
"""

from .merge import APPEND, RESERVED, MergeError, merge
from .resolve import (
    ARTIFACT,
    SURCHARGE,
    explain_lines,
    load_base,
    load_surcharge,
    render,
    resolve,
    resolve_and_write,
)

__all__ = [
    "APPEND",
    "ARTIFACT",
    "RESERVED",
    "SURCHARGE",
    "MergeError",
    "explain_lines",
    "load_base",
    "load_surcharge",
    "merge",
    "render",
    "resolve",
    "resolve_and_write",
]
