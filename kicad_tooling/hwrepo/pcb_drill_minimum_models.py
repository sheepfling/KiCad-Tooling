"""Project-authored plated-hole drill minimum requirements."""

from __future__ import annotations

from typing import Literal

from .model_primitives import NonEmptyText, PositiveCount, StrictModel


class PcbDrillMinimumMap(StrictModel):
    """Fabrication minimum that the KiCad plated-hole DRC setting must enforce."""

    schema_version: Literal["1"] = "1"
    basis: NonEmptyText
    minimum_plated_hole_drill_nm: PositiveCount
