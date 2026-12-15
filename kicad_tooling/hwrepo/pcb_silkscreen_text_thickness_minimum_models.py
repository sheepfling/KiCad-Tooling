"""Project-authored minimum silkscreen text-thickness requirement."""

from __future__ import annotations

from typing import Literal

from .model_primitives import NonEmptyText, PositiveCount, StrictModel


class PcbSilkscreenTextThicknessMinimumMap(StrictModel):
    """Minimum silkscreen text thickness that KiCad DRC should enforce."""

    schema_version: Literal["1"] = "1"
    basis: NonEmptyText
    minimum_silkscreen_text_thickness_nm: PositiveCount
