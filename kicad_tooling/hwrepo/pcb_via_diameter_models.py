"""Project-authored minimum via-diameter requirements."""

from __future__ import annotations

from typing import Literal

from .model_primitives import NonEmptyText, PositiveCount, StrictModel


class PcbViaDiameterMinimumMap(StrictModel):
    """Fabrication minimum that the KiCad via-diameter DRC setting must enforce."""

    schema_version: Literal["1"] = "1"
    basis: NonEmptyText
    minimum_via_diameter_nm: PositiveCount
