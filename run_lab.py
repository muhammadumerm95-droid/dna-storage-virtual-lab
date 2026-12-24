"""Launcher for the DNA Storage Virtual Lab.

Works with any Python 3.10+ interpreter. If dependencies are not installed in the
active interpreter, it adds the project-local `.pydeps` directory (created with
`pip install --target .pydeps -r requirements.txt`) and `src/` to sys.path.

Examples:
    python run_lab.py demo
    python run_lab.py experiments --only exp4 exp5
    python run_lab.py report
    python run_lab.py all
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
for _p in (ROOT / ".pydeps", ROOT / "src", ROOT / "experiments"):
    if _p.is_dir() and str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from dnalab.cli import main  # noqa: E402

if __name__ == "__main__":
    raise SystemExit(main())
