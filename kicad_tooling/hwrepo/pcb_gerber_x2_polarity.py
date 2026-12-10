"""Ordered object-polarity composition for positive Gerber copper layers."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, replace

from .pcb_gerber_x2_errors import IncompleteGerberEvidence
from .pcb_gerber_x2_geometry_types import GerberX2Geometry

MAX_POLARITY_COMPOSITION_PAIRS = 100_000


@dataclass(frozen=True, slots=True)
class GerberX2PolarityObject:
    """Source object identity plus bounded outer and definite copper shapes."""

    object_index: int
    polarity_dark: bool
    net: str | None
    pad: str | None
    aperture_function: str | None
    geometry: GerberX2Geometry
    definite_geometry: GerberX2Geometry
    approximate: bool


def compose_object_polarity(
    objects: Sequence[GerberX2PolarityObject],
) -> tuple[GerberX2PolarityObject, ...]:
    """Apply clear objects to earlier copper and preserve later dark additions.

    ``geometry`` is an outer bound and ``definite_geometry`` is an inner bound.
    A clear object subtracts its definite shape from candidate copper and its
    outer shape from confirmed copper, preserving conservative bounds.
    """
    active: list[GerberX2PolarityObject] = []
    composition_pairs = 0
    for item in objects:
        if item.polarity_dark:
            active.append(item)
            continue

        composition_pairs += len(active)
        if composition_pairs > MAX_POLARITY_COMPOSITION_PAIRS:
            raise IncompleteGerberEvidence(
                "Gerber object-polarity composition exceeds its operation budget"
            )
        updated: list[GerberX2PolarityObject] = []
        try:
            for previous in active:
                outer = previous.geometry.difference(item.definite_geometry)
                definite = previous.definite_geometry.difference(item.geometry)
                if outer.is_empty:
                    continue
                if not outer.is_valid or (not definite.is_empty and not definite.is_valid):
                    raise IncompleteGerberEvidence(
                        "Gerber object-polarity composition produced invalid geometry"
                    )
                updated.append(
                    replace(
                        previous,
                        geometry=outer,
                        definite_geometry=definite,
                        approximate=previous.approximate or item.approximate,
                    )
                )
        except IncompleteGerberEvidence:
            raise
        except Exception as exc:
            raise IncompleteGerberEvidence(
                "Gerber object-polarity composition is indeterminate"
            ) from exc
        active = updated
    return tuple(active)
