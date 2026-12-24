"""DNA Storage Virtual Lab - an in-silico research workbench built on OligoArk.

The lab stores bytes as DNA strands, simulates a sequencing channel, and
measures how quickly data can be stored, fetched and decoded under several
redundancy and reconstruction strategies.  All experiments are software
simulations; no physical DNA synthesis or sequencing is performed.
"""

__version__ = "0.1.0"

from .virtual_lab import (  # noqa: F401
    FetchResult,
    LabSettings,
    PoolRecord,
    StoreResult,
    VirtualLab,
    deterministic_payload,
    make_config,
)

__all__ = [
    "FetchResult",
    "LabSettings",
    "PoolRecord",
    "StoreResult",
    "VirtualLab",
    "deterministic_payload",
    "make_config",
    "__version__",
]
