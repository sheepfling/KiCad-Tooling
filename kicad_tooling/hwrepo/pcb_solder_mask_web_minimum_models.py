"""Project-authored minimum solder-mask web-width requirement."""

from __future__ import annotations

from typing import Literal

from .model_primitives import NonEmptyText, PositiveCount, StrictModel


class PcbSolderMaskWebMinimumMap(StrictModel):
    """Minimum solder-mask web width that KiCad DRC should enforce."""

    schema_version: Literal["1"] = "1"
    basis: NonEmptyText
    minimum_solder_mask_web_width_nm: PositiveCount
