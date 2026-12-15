"""Project-authored minimum annular-width requirements for vias."""

from __future__ import annotations

from typing import Literal

from .model_primitives import NonEmptyText, PositiveCount, StrictModel


class PcbViaAnnularWidthMap(StrictModel):
    """Fabrication minimum that the KiCad via-annular DRC setting must enforce."""

    schema_version: Literal["1"] = "1"
    basis: NonEmptyText
    minimum_via_annular_width_nm: PositiveCount
