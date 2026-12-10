"""Exact integer-geometry cases for thermal-via pad-copper evidence."""

from __future__ import annotations

from collections.abc import Callable
from types import ModuleType
from typing import Protocol, cast

import pytest

from tests.native_pcb_probe_support import native_probe_helpers

pytestmark = [pytest.mark.design_lint, pytest.mark.pcb_lint]


class _Point:
    def __init__(self, x: int, y: int) -> None:
        self.x = x
        self.y = y


class _Ring:
    def __init__(self, points: tuple[tuple[int, int], ...]) -> None:
        self.points = tuple(_Point(*point) for point in points)

    def IsClosed(self) -> bool:
        return len(self.points) >= 3

    def PointCount(self) -> int:
        return len(self.points)

    def SegmentCount(self) -> int:
        return len(self.points)

    def CPoint(self, index: int) -> _Point:
        return self.points[index]


class _PolygonSet:
    def __init__(
        self,
        outlines: tuple[_Ring, ...],
        holes: tuple[tuple[_Ring, ...], ...] | None = None,
    ) -> None:
        self._outlines = outlines
        self._holes = holes or tuple(() for _ in outlines)

    def OutlineCount(self) -> int:
        return len(self._outlines)

    def COutline(self, index: int) -> _Ring:
        return self._outlines[index]

    def HoleCount(self, index: int) -> int:
        return len(self._holes[index])

    def CHole(self, outline_index: int, hole_index: int) -> _Ring:
        return self._holes[outline_index][hole_index]

    def PointInside(self, point: _Point, accuracy: int, use_bbox_cache: bool) -> bool:
        del accuracy, use_bbox_cache
        return any(
            _point_inside_ring(point, outline)
            and not any(_point_inside_ring(point, hole) for hole in self._holes[index])
            for index, outline in enumerate(self._outlines)
        )


def _point_inside_ring(point: _Point, ring: _Ring) -> bool:
    inside = False
    previous = ring.points[-1]
    for current in ring.points:
        cross = (current.x - previous.x) * (point.y - previous.y) - (current.y - previous.y) * (
            point.x - previous.x
        )
        if (
            cross == 0
            and min(previous.x, current.x) <= point.x <= max(previous.x, current.x)
            and min(previous.y, current.y) <= point.y <= max(previous.y, current.y)
        ):
            return True
        if (current.y > point.y) != (previous.y > point.y):
            crossing_x = (previous.x - current.x) * (point.y - current.y) / (
                previous.y - current.y
            ) + current.x
            if point.x < crossing_x:
                inside = not inside
        previous = current
    return inside


class _NativeProbeHelpers(Protocol):
    via_copper_edge_clearance_nm: Callable[[_PolygonSet, _Point, int], int | None]


def _edge_clearance_function() -> Callable[[_PolygonSet, _Point, int], int | None]:
    fake_pcbnew = ModuleType("pcbnew")
    helpers = cast(_NativeProbeHelpers, native_probe_helpers(fake_pcbnew))
    return helpers.via_copper_edge_clearance_nm


def _ring(*points: tuple[int, int]) -> _Ring:
    return _Ring(points)


@pytest.mark.design_lint_rule(rule_id="pcb.thermal_via_coverage")
def test_diagonal_pad_boundary_uses_interior_segment_projection() -> None:
    clearance = _edge_clearance_function()
    pad = _PolygonSet(
        (
            _ring(
                (0, 0),
                (4_000, 0),
                (4_000, 1_000),
                (3_000, 2_000),
                (4_000, 3_000),
                (4_000, 4_000),
                (0, 4_000),
            ),
        )
    )

    assert clearance(pad, _Point(3_300, 1_200), 600) == 53
    assert clearance(pad, _Point(3_500, 2_000), 600) is None


@pytest.mark.design_lint_rule(rule_id="pcb.thermal_via_coverage")
def test_pad_hole_boundary_limits_margin_and_hole_center_is_not_contained() -> None:
    clearance = _edge_clearance_function()
    pad = _PolygonSet(
        (_ring((0, 0), (4_000, 0), (4_000, 4_000), (0, 4_000)),),
        ((_ring((1_500, 1_500), (2_000, 1_500), (2_000, 2_000), (1_500, 2_000)),),),
    )

    assert clearance(pad, _Point(1_000, 1_000), 600) == 407
    assert clearance(pad, _Point(1_750, 1_750), 600) is None
