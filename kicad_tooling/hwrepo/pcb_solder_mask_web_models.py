"""Project-authored solder-mask web requirements for PCB lint."""

from __future__ import annotations

from typing import Literal

from .model_primitives import NonEmptyText, PositiveCount, StrictModel


class PcbSolderMaskWebMap(StrictModel):
    """Minimum solder-mask web width selected from project/fabricator requirements."""

    schema_version: Literal["1"] = "1"
    basis: NonEmptyText
    minimum_web_um: PositiveCount
