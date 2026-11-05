#!/usr/bin/env python3
"""shim de compatibilité pour ./opencode-project (bash) ; le code vit dans tools/project_context/"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from project_context import main  # noqa: E402

sys.exit(main())
