#!/usr/bin/env python3
"""Point d'entrée de la commande `boilersuit`.

C'est la commande de référence (ex-`opencode-project-py`) : l'ancien
script bash `./opencode-project`, déprécié, a été supprimé — il
partageait les mêmes fichiers d'état (`.env.d/`, `opencode-home/`, …).
Les commandes d'assets (règles, skills, modules, fragments) vivent ici,
famille `asset`.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # tools/

# Tamponnage par ligne : les print() doivent être flushés avant chaque
# sous-processus, sinon la sortie se mélange quand stdout n'est pas un TTY.
sys.stdout.reconfigure(line_buffering=True)

from cli.parser import main  # noqa: E402

if __name__ == "__main__":
    sys.exit(main())
