"""Project-authored minimum clearance between mechanically drilled holes."""

from __future__ import annotations

from typing import Literal

from .model_primitives import NonEmptyText, PositiveCount, StrictModel


class PcbHoleToHoleClearanceMinimumMap(StrictModel):
    """Hole-to-hole clearance floor that KiCad DRC should enforce."""

    schema_version: Literal["1"] = "1"
    basis: NonEmptyText
    minimum_hole_to_hole_clearance_nm: PositiveCount
