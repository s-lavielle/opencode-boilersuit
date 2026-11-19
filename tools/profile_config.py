#!/usr/bin/env python3
"""shim de compatibilité (ancien script ./opencode-project, supprimé) ; le code vit dans tools/profile_config/"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from profile_config import main  # noqa: E402

sys.exit(main())
