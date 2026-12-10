"""Closed freshness outcomes for admitted native PCB connectivity evidence.

``CURRENT`` means the snapshot matches the selected board, retained probe,
native command, toolchain, and refill state. ``STALE`` means a captured source
or identity no longer matches. ``UNKNOWN`` means the electrical receipt has
no source-hash baseline; ``UNAVAILABLE`` means current source inspection could
not be completed. ``UNREVIEWED`` means no retained PCB connectivity snapshot
was supplied.
"""

from __future__ import annotations

from typing import Literal, TypeAlias

PcbConnectivityEvidenceStatus: TypeAlias = Literal[
    "CURRENT", "STALE", "UNKNOWN", "UNAVAILABLE", "UNREVIEWED"
]
