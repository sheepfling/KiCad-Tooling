"""Rotated free-text envelope regressions."""

from __future__ import annotations

import pytest

from tests.design_lint_fixtures.schematic_geometry_fixtures import (
    free_text_objects_fixture,
    free_text_symbol_body_fixture,
    free_text_wire_fixture,
    rotate_first_free_text,
)
from tests.design_lint_fixtures.schematic_geometry_test_cases import SchematicGeometryHelpers

pytestmark = [pytest.mark.design_lint, pytest.mark.schematic_lint, pytest.mark.schematic_text_lint]


class SchematicGeometryTextRotationTests(SchematicGeometryHelpers):
    @pytest.mark.parametrize("angle", (90, 180, 270, -90, 360))
    def test_cardinal_rotation_preserves_overlap_fault_and_clear_control(self, angle: int) -> None:
        second_point = (52.0, 50.0) if angle % 180 == 0 else (50.0, 52.0)
        fault = rotate_first_free_text(
            free_text_objects_fixture("FIRST", (50.0, 50.0), "SECOND", second_point), angle
        )
        control = rotate_first_free_text(
            free_text_objects_fixture("FIRST", (50.0, 50.0), "SECOND", (80.0, 80.0)), angle
        )

        fault_scan = self.scan(fault, unconnected_pins=frozenset())
        control_scan = self.scan(control, unconnected_pins=frozenset())

        assert fault_scan.status == control_scan.status == "COMPLETE"
        assert fault_scan.unsupported_by_rule == control_scan.unsupported_by_rule == {}
        assert len(fault_scan.free_text_overlaps) == 1
        assert control_scan.free_text_overlaps == ()

    @pytest.mark.parametrize("angle", (17.5, 45, 135, -45, 315))
    def test_non_cardinal_rotation_keeps_overlap_geometry_partial(self, angle: float) -> None:
        source = rotate_first_free_text(
            free_text_objects_fixture("FIRST", (50.0, 50.0), "SECOND", (52.0, 50.0)), angle
        )

        result = self.scan(source, unconnected_pins=frozenset())

        assert result.status == "PARTIAL"
        assert "schematic.free_text_overlap" in result.unsupported_by_rule

    def test_rotated_envelope_drives_wire_and_symbol_body_reviews(self) -> None:
        wire_fault = self.scan(
            free_text_wire_fixture(
                "ROTATED WIRE REVIEW",
                (88.9, 71.12),
                rotation_degrees=90,
            ),
            unconnected_pins=frozenset(),
        )
        wire_control = self.scan(
            free_text_wire_fixture(
                "ROTATED WIRE REVIEW",
                (88.9, 100.0),
                rotation_degrees=90,
            ),
            unconnected_pins=frozenset(),
        )
        body_fault = self.scan(
            free_text_symbol_body_fixture(rotation_degrees=90),
            unconnected_pins=frozenset(),
        )
        body_control = self.scan(
            free_text_symbol_body_fixture(point=(90.0, 90.0), rotation_degrees=90),
            unconnected_pins=frozenset(),
        )

        assert wire_fault.status == wire_control.status == "COMPLETE"
        assert body_fault.status == body_control.status == "COMPLETE"
        assert wire_fault.unsupported_by_rule == wire_control.unsupported_by_rule == {}
        assert body_fault.unsupported_by_rule == body_control.unsupported_by_rule == {}
        assert len(wire_fault.free_text_wire_overlaps) == 1
        assert wire_control.free_text_wire_overlaps == ()
        assert len(body_fault.free_text_symbol_body_overlaps) == 1
        assert body_control.free_text_symbol_body_overlaps == ()
