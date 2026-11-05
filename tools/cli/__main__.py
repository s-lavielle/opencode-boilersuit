#!/usr/bin/env python3
"""Point d'entrée de la commande Python `opencode-project`.

Équivalent modulaire du script bash `./opencode-project` : mêmes
commandes, mêmes arguments, mêmes codes de sortie. Pendant la
transition, les deux commandes coexistent et partagent les mêmes
fichiers d'état (`.env.d/`, `opencode-home/`, …).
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
