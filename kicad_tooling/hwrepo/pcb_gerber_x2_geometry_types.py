"""Shared geometry protocol for Gerber X2 geometry services."""

from __future__ import annotations

from typing import Protocol


class GerberX2Geometry(Protocol):
    """Small Shapely-compatible surface shared by bounded geometry readers."""

    area: float
    is_empty: bool
    is_valid: bool
    wkb: bytes

    def intersection(self, other: GerberX2Geometry) -> GerberX2Geometry: ...

    def buffer(self, distance: float, **kwargs: object) -> GerberX2Geometry: ...

    def difference(self, other: GerberX2Geometry) -> GerberX2Geometry: ...
