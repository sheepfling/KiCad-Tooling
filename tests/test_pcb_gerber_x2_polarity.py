"""Synthetic tests for ordered Gerber object-polarity composition."""

from __future__ import annotations

from typing import cast

import pytest
from shapely.geometry import box

from kicad_tooling.hwrepo import pcb_gerber_x2_polarity as polarity
from kicad_tooling.hwrepo.pcb_gerber_x2_errors import IncompleteGerberEvidence
from kicad_tooling.hwrepo.pcb_gerber_x2_geometry_types import GerberX2Geometry
from kicad_tooling.hwrepo.pcb_gerber_x2_polarity import (
    GerberX2PolarityObject,
    compose_object_polarity,
)

pytestmark = [pytest.mark.design_lint, pytest.mark.pcb_lint, pytest.mark.evidence_lint]


def _object(
    object_index: int,
    *,
    dark: bool,
    geometry: object,
    net: str | None,
    definite: object | None = None,
    approximate: bool = False,
) -> GerberX2PolarityObject:
    return GerberX2PolarityObject(
        object_index=object_index,
        polarity_dark=dark,
        net=net,
        pad=None,
        aperture_function=None,
        geometry=cast(GerberX2Geometry, geometry),
        definite_geometry=cast(GerberX2Geometry, definite if definite is not None else geometry),
        approximate=approximate,
    )


def test_clear_removes_all_earlier_nets_and_later_dark_objects_refill() -> None:
    objects = (
        _object(1, dark=True, geometry=box(0, 0, 10, 10), net="RETURN_A"),
        _object(2, dark=True, geometry=box(4, 4, 8, 8), net="RETURN_B"),
        _object(3, dark=False, geometry=box(3, 3, 6, 6), net=None),
        _object(4, dark=True, geometry=box(4, 4, 5, 5), net="RETURN_C"),
    )

    result = {item.net: item for item in compose_object_polarity(objects)}

    assert set(result) == {"RETURN_A", "RETURN_B", "RETURN_C"}
    assert result["RETURN_A"].geometry.area == 91
    assert result["RETURN_B"].geometry.area == 12
    assert result["RETURN_C"].geometry.area == 1
    assert result["RETURN_A"].geometry.intersection(result["RETURN_B"].geometry).area == 12
    assert not result["RETURN_A"].geometry.covers(box(4, 4, 5, 5))
    assert result["RETURN_C"].geometry.covers(box(4, 4, 5, 5))


def test_dark_object_created_after_a_clear_is_not_erased_by_that_clear() -> None:
    clear = _object(1, dark=False, geometry=box(3, 3, 7, 7), net=None)
    dark = _object(2, dark=True, geometry=box(0, 0, 10, 10), net="RETURN_A")

    result = compose_object_polarity((clear, dark))

    assert len(result) == 1
    assert result[0].geometry.area == 100


def test_approximate_clear_uses_conservative_inner_and_outer_bounds() -> None:
    dark = _object(
        1,
        dark=True,
        geometry=box(0, 0, 10, 10),
        definite=box(0.1, 0.1, 9.9, 9.9),
        net="RETURN_A",
        approximate=True,
    )
    clear = _object(
        2,
        dark=False,
        geometry=box(4, 4, 6, 6),
        definite=box(4.25, 4.25, 5.75, 5.75),
        net=None,
        approximate=True,
    )

    result = compose_object_polarity((dark, clear))[0]

    assert result.approximate
    assert result.definite_geometry.area < result.geometry.area
    assert result.geometry.covers(box(4.05, 4.5, 4.15, 5.5))
    assert not result.definite_geometry.covers(box(4.05, 4.5, 4.15, 5.5))


def test_clear_composition_operation_budget_fails_closed(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(polarity, "MAX_POLARITY_COMPOSITION_PAIRS", 1)
    objects = (
        _object(1, dark=True, geometry=box(0, 0, 1, 1), net="RETURN_A"),
        _object(2, dark=True, geometry=box(2, 2, 3, 3), net="RETURN_B"),
        _object(3, dark=False, geometry=box(4, 4, 5, 5), net=None),
    )

    with pytest.raises(IncompleteGerberEvidence, match="operation budget"):
        compose_object_polarity(objects)
