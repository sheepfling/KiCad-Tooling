"""Project-authored options for short PCB track-width island review."""

from __future__ import annotations

from typing import Literal

from .model_primitives import NonEmptyText, PositiveCount, StrictModel


class PcbTrackWidthConsistencyMap(StrictModel):
    """Project-selected maximum length for a short, narrow track-width island."""

    schema_version: Literal["1"] = "1"
    basis: NonEmptyText
    max_island_length_um: PositiveCount
