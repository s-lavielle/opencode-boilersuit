#!/usr/bin/env python3
"""shim de compatibilité pour ./opencode-project (bash) ; le moteur vit
dans tools/assets/ (commande `asset`, famille via --type)."""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from assets.cli import main  # noqa: E402

sys.exit(main())
