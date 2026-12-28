from __future__ import annotations

import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    from chess.gui import run
else:
    from .gui import run


if __name__ == "__main__":
    run()
