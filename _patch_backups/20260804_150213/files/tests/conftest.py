"""Pytest bootstrap for running tests from any working directory.

The project intentionally keeps ``integration`` and ``product_crawler`` as
root-level packages.  When pytest is launched from the parent directory (a
common case on Windows), that project root is not guaranteed to be present in
``sys.path``.  Add it explicitly before test modules are imported.
"""

from __future__ import annotations

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
root = str(PROJECT_ROOT)
if root not in sys.path:
    sys.path.insert(0, root)
