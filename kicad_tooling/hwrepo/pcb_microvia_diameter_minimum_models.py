"""Project-authored microvia diameter minimum requirements."""

from __future__ import annotations

from typing import Literal

from .model_primitives import NonEmptyText, PositiveCount, StrictModel


class PcbMicroviaDiameterMinimumMap(StrictModel):
    """Fabrication minimum that the KiCad microvia DRC setting must enforce."""

    schema_version: Literal["1"] = "1"
    basis: NonEmptyText
    minimum_microvia_diameter_nm: PositiveCount
