"""Typed matrix selected for project-scoped CI jobs."""

from __future__ import annotations

from .model_primitives import Identifier, NonEmptyText, StrictModel


class MatrixEntry(StrictModel):
    project: Identifier
    image: NonEmptyText
    kicad_version: NonEmptyText
    fault_probes: bool = False
    electrical: bool = False


class CiMatrix(StrictModel):
    include: tuple[MatrixEntry, ...]
