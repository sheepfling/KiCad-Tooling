"""Project-authored minimum silkscreen text-height requirement."""

from __future__ import annotations

from typing import Literal

from .model_primitives import NonEmptyText, PositiveCount, StrictModel


class PcbSilkscreenTextHeightMinimumMap(StrictModel):
    """Minimum silkscreen text height that KiCad DRC should enforce."""

    schema_version: Literal["1"] = "1"
    basis: NonEmptyText
    minimum_silkscreen_text_height_nm: PositiveCount
