"""Project-authored silkscreen-to-soldermask clearance requirements."""

from __future__ import annotations

from typing import Literal

from .model_primitives import NonEmptyText, PositiveCount, StrictModel


class PcbSilkscreenClearanceMinimumMap(StrictModel):
    """Board-wide silk-to-other-object minimum that native DRC must enforce."""

    schema_version: Literal["1"] = "1"
    basis: NonEmptyText
    rule_name: NonEmptyText
    minimum_silkscreen_clearance_nm: PositiveCount
