"""Project-authored board-wide copper-to-hole clearance requirement."""

from __future__ import annotations

from typing import Literal

from .model_primitives import NonEmptyText, PositiveCount, StrictModel


class PcbCopperHoleClearanceMinimumMap(StrictModel):
    """Copper-to-hole clearance floor that KiCad DRC should enforce."""

    schema_version: Literal["1"] = "1"
    basis: NonEmptyText
    minimum_copper_hole_clearance_nm: PositiveCount
