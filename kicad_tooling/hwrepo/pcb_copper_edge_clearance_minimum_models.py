"""Project-authored board-wide copper-to-edge clearance requirement."""

from __future__ import annotations

from typing import Literal

from .model_primitives import NonEmptyText, PositiveCount, StrictModel


class PcbCopperEdgeClearanceMinimumMap(StrictModel):
    """Board-edge copper-clearance floor that KiCad DRC should enforce."""

    schema_version: Literal["1"] = "1"
    basis: NonEmptyText
    minimum_copper_edge_clearance_nm: PositiveCount
