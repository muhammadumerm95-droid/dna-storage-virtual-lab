"""Shared helpers for the DNA Storage Virtual Lab experiment scripts."""

from __future__ import annotations

import os
import platform
import sys
import time
from dataclasses import asdict, is_dataclass
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
DEPS = ROOT / ".pydeps"
RESULTS = ROOT / "results"
FIGURES = ROOT / "figures"
DOCS = ROOT / "docs"
DATA = ROOT / "data"

for _p in (str(DEPS), str(SRC)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from dnalab.metrics import write_csv, write_json  # noqa: E402


def ensure_dirs() -> None:
    for folder in (RESULTS, FIGURES, DOCS, DATA):
        folder.mkdir(parents=True, exist_ok=True)


def now_iso() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%S%z")


def environment_info() -> dict[str, Any]:
    import oligoark

    info: dict[str, Any] = {
        "measured_at": now_iso(),
        "python": sys.version.split()[0],
        "python_executable": sys.executable,
        "platform": platform.platform(),
        "processor": platform.processor() or os.environ.get("PROCESSOR_IDENTIFIER", ""),
        "cpu_count": os.cpu_count(),
        "oligoark_version": getattr(oligoark, "__version__", "unknown"),
        "dnalab_note": "All timings are pure-Python wall-clock measurements (time.perf_counter) of this software process; no physical DNA synthesis or sequencing is involved.",
    }
    return info


def plain(value: Any) -> Any:
    """Convert dataclasses/tuples to plain JSON-serialisable values."""
    if is_dataclass(value):
        return plain(asdict(value))
    if isinstance(value, dict):
        return {str(k): plain(v) for k, v in value.items()}
    if isinstance(value, (list, tuple, set)):
        return [plain(v) for v in value]
    if isinstance(value, Path):
        return str(value)
    return value


def save_experiment(name: str, payload: dict[str, Any], rows: list[dict[str, Any]] | None = None, row_file: str | None = None) -> None:
    ensure_dirs()
    write_json(RESULTS / f"{name}.json", plain(payload))
    if rows is not None:
        write_csv(RESULTS / (row_file or f"{name}_rows.csv"), rows)
