"""Project-authored board-wide copper-clearance minimum requirement."""

from __future__ import annotations

from typing import Literal

from .model_primitives import NonEmptyText, PositiveCount, StrictModel


class PcbClearanceMinimumMap(StrictModel):
    """Board-wide copper-clearance floor that KiCad DRC should enforce."""

    schema_version: Literal["1"] = "1"
    basis: NonEmptyText
    minimum_clearance_nm: PositiveCount
