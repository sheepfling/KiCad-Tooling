"""Project-authored solder-mask web requirements for PCB lint."""

from __future__ import annotations

from typing import Literal

from .model_primitives import NonEmptyText, NonNegativeCount, StrictModel


class PcbSolderMaskWebMap(StrictModel):
    """Minimum solder-mask web width from a project decision; zero means none specified."""

    schema_version: Literal["1"] = "1"
    basis: NonEmptyText
    minimum_web_um: NonNegativeCount
