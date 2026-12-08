"""Exact KiCad SVG checks for rotated free-text bounds."""

from __future__ import annotations

import xml.etree.ElementTree as ET

import pytest

from kicad_tooling.hwrepo.schematic_geometry_source import (
    schematic_at,
    schematic_nodes,
    schematic_root,
)
from kicad_tooling.hwrepo.schematic_text_geometry import (
    free_text_box_mm,
    schematic_text_metrics,
)
from tests.design_lint_fixtures.schematic_geometry_fixtures import (
    free_text_objects_fixture,
    free_text_symbol_body_fixture,
    free_text_wire_fixture,
    justify_first_free_text,
    rotate_first_free_text,
    set_first_free_text_font_size,
)
from tests.design_lint_fixtures.schematic_geometry_native_support import (
    _native_svg_text_strokes,
    _netlist_components_without_sheetfile,
)
from tests.design_lint_fixtures.schematic_geometry_test_cases import NativeSchematicGeometryHelpers
from tests.json_types import JsonObject

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.schematic_lint,
    pytest.mark.schematic_text_lint,
    pytest.mark.native_kicad,
    pytest.mark.slow,
    pytest.mark.usefixtures("native_schematic_geometry_lane_enabled"),
]


class NativeSchematicGeometryTextRotationTests(NativeSchematicGeometryHelpers):
    def test_cardinal_rotation_envelopes_contain_native_strokes_and_keep_controls_clear(
        self,
    ) -> None:
        for angle in (90, 180, 270):
            second_point = (52.0, 50.0) if angle == 180 else (50.0, 52.0)
            fault = rotate_first_free_text(
                free_text_objects_fixture("FIRST", (50.0, 50.0), "SECOND", second_point), angle
            )
            control = rotate_first_free_text(
                free_text_objects_fixture("FIRST", (50.0, 50.0), "SECOND", (80.0, 80.0)),
                angle,
            )
            fault_scan, fault_netlist, fault_erc = self.native_scan(
                fault, source_name="rotated-text-fault.kicad_sch", scan_hierarchy=False
            )
            control_scan, control_netlist, control_erc = self.native_scan(
                control, source_name="rotated-text-control.kicad_sch", scan_hierarchy=False
            )

            assert fault_scan.status == control_scan.status == "COMPLETE"
            assert fault_scan.unsupported_by_rule == control_scan.unsupported_by_rule == {}
            assert len(fault_scan.free_text_overlaps) == 1
            assert control_scan.free_text_overlaps == ()
            assert _netlist_components_without_sheetfile(fault_netlist) == (
                _netlist_components_without_sheetfile(control_netlist)
            )
            assert ET.tostring(fault_netlist.find("./nets")) == ET.tostring(
                control_netlist.find("./nets")
            )
            assert _erc_signatures(fault_erc) == _erc_signatures(control_erc)

            self._assert_native_strokes_within_envelope(fault, "FIRST")

        for height_mm, width_mm in ((2.54, 0.635), (1.27, 2.54)):
            asymmetric = set_first_free_text_font_size(
                rotate_first_free_text(
                    free_text_objects_fixture("FIRST", (50.0, 50.0), "SECOND", (80.0, 80.0)),
                    90,
                ),
                height_mm=height_mm,
                width_mm=width_mm,
            )
            asymmetric_scan, _netlist, _erc = self.native_scan(
                asymmetric,
                source_name="rotated-asymmetric-font.kicad_sch",
                scan_hierarchy=False,
            )
            assert asymmetric_scan.status == "COMPLETE"
            assert asymmetric_scan.unsupported_by_rule == {}
            self._assert_native_strokes_within_envelope(asymmetric, "FIRST")

        for justification in ("left top", "right bottom"):
            source = free_text_objects_fixture("FIRST", (50.0, 50.0), "SECOND", (80.0, 80.0))
            horizontal = justify_first_free_text(source, justification)
            rotated = rotate_first_free_text(horizontal, 90)
            base_scan, base_netlist, base_erc = self.native_scan(
                horizontal, source_name="justified-text-base.kicad_sch", scan_hierarchy=False
            )
            rotated_scan, rotated_netlist, rotated_erc = self.native_scan(
                rotated, source_name="justified-text-rotated.kicad_sch", scan_hierarchy=False
            )
            assert base_scan.status == rotated_scan.status == "COMPLETE"
            assert base_scan.unsupported_by_rule == rotated_scan.unsupported_by_rule == {}
            assert ET.tostring(base_netlist.find("./nets")) == ET.tostring(
                rotated_netlist.find("./nets")
            )
            assert _erc_signatures(base_erc) == _erc_signatures(rotated_erc)
            self._assert_native_strokes_within_envelope(rotated, "FIRST")

    def test_rotated_text_wire_and_symbol_body_faults_match_native_exports(self) -> None:
        cases = (
            (
                "ROTATED WIRE REVIEW",
                free_text_wire_fixture("ROTATED WIRE REVIEW", (88.9, 71.12), rotation_degrees=90),
                free_text_wire_fixture(
                    "ROTATED WIRE REVIEW",
                    (88.9, 100.0),
                    rotation_degrees=90,
                ),
                "wire",
            ),
            (
                "BODY NOTE",
                free_text_symbol_body_fixture(rotation_degrees=90),
                free_text_symbol_body_fixture(point=(90.0, 90.0), rotation_degrees=90),
                "body",
            ),
        )
        for text, fault, control, kind in cases:
            fault_scan, fault_netlist, fault_erc = self.native_scan(
                fault, source_name=f"rotated-{kind}-fault.kicad_sch", scan_hierarchy=False
            )
            control_scan, control_netlist, control_erc = self.native_scan(
                control, source_name=f"rotated-{kind}-control.kicad_sch", scan_hierarchy=False
            )
            assert fault_scan.status == control_scan.status == "COMPLETE"
            assert fault_scan.unsupported_by_rule == control_scan.unsupported_by_rule == {}
            if kind == "wire":
                assert len(fault_scan.free_text_wire_overlaps) == 1
                assert control_scan.free_text_wire_overlaps == ()
            else:
                assert len(fault_scan.free_text_symbol_body_overlaps) == 1
                assert control_scan.free_text_symbol_body_overlaps == ()
            assert _netlist_components_without_sheetfile(fault_netlist) == (
                _netlist_components_without_sheetfile(control_netlist)
            )
            assert ET.tostring(fault_netlist.find("./nets")) == ET.tostring(
                control_netlist.find("./nets")
            )
            assert _erc_signatures(fault_erc) == _erc_signatures(control_erc)
            self._assert_native_strokes_within_envelope(fault, text)

    def test_non_cardinal_native_svg_remains_horizontal_and_geometry_partial(self) -> None:
        source = free_text_objects_fixture("FIRST", (50.0, 50.0), "SECOND", (80.0, 80.0))
        baseline_scan, baseline_netlist, baseline_erc = self.native_scan(
            source, source_name="non-cardinal-baseline.kicad_sch", scan_hierarchy=False
        )
        baseline_svg = self.native_svg(source, source_name="non-cardinal-baseline.kicad_sch")
        baseline_strokes = _native_svg_text_strokes(baseline_svg, "FIRST")

        assert baseline_scan.status == "COMPLETE"
        for angle in (17.5, 45, 315):
            rotated = rotate_first_free_text(source, angle)
            document = schematic_root(rotated)
            text_node = schematic_nodes(document.text, document.root, "text")[0]
            assert schematic_at(document.text, text_node, angle_required=True)[2] == angle

            scan, netlist, erc = self.native_scan(
                rotated, source_name=f"non-cardinal-{angle}.kicad_sch", scan_hierarchy=False
            )
            svg = self.native_svg(rotated, source_name=f"non-cardinal-{angle}.kicad_sch")

            assert scan.status == "PARTIAL"
            assert "schematic.free_text_overlap" in scan.unsupported_by_rule
            assert scan.free_text_overlaps == ()
            assert _native_svg_text_strokes(svg, "FIRST") == baseline_strokes
            assert _netlist_components_without_sheetfile(netlist) == (
                _netlist_components_without_sheetfile(baseline_netlist)
            )
            assert ET.tostring(netlist.find("./nets")) == ET.tostring(
                baseline_netlist.find("./nets")
            )
            assert _erc_signatures(erc) == _erc_signatures(baseline_erc)

        cases = (
            (
                "ROTATED WIRE REVIEW",
                free_text_wire_fixture("ROTATED WIRE REVIEW", (88.9, 71.12), rotation_degrees=45),
                free_text_wire_fixture("ROTATED WIRE REVIEW", (88.9, 71.12)),
                "schematic.free_text_over_wire",
            ),
            (
                "BODY NOTE",
                free_text_symbol_body_fixture(rotation_degrees=45),
                free_text_symbol_body_fixture(),
                "schematic.free_text_over_symbol_body",
            ),
        )
        for text, rotated, horizontal, rule_id in cases:
            rotated_scan, rotated_netlist, rotated_erc = self.native_scan(
                rotated, source_name="non-cardinal-consumer.kicad_sch", scan_hierarchy=False
            )
            horizontal_scan, horizontal_netlist, horizontal_erc = self.native_scan(
                horizontal, source_name="horizontal-consumer.kicad_sch", scan_hierarchy=False
            )
            rotated_svg = self.native_svg(rotated, source_name="non-cardinal-consumer.kicad_sch")
            horizontal_svg = self.native_svg(
                horizontal, source_name="horizontal-consumer.kicad_sch"
            )

            assert rotated_scan.status == "PARTIAL"
            assert rule_id in rotated_scan.unsupported_by_rule
            assert horizontal_scan.status == "COMPLETE"
            assert _native_svg_text_strokes(rotated_svg, text) == _native_svg_text_strokes(
                horizontal_svg, text
            )
            assert _netlist_components_without_sheetfile(rotated_netlist) == (
                _netlist_components_without_sheetfile(horizontal_netlist)
            )
            assert ET.tostring(rotated_netlist.find("./nets")) == ET.tostring(
                horizontal_netlist.find("./nets")
            )
            assert _erc_signatures(rotated_erc) == _erc_signatures(horizontal_erc)

    def _assert_native_strokes_within_envelope(self, source: bytes, text: str) -> None:
        document = schematic_root(source)
        text_node = schematic_nodes(document.text, document.root, "text")[0]
        _anchor, box = free_text_box_mm(document.text, text_node, schematic_text_metrics())
        svg = self.native_svg(source, source_name="rotated-text-envelope.kicad_sch")
        stroke_segments = _native_svg_text_strokes(svg, text)
        coordinates = tuple(
            value for segment in stroke_segments for point in segment for value in point
        )
        assert coordinates
        assert min(coordinates[0::2]) >= box[0] - 0.01
        assert min(coordinates[1::2]) >= box[1] - 0.01
        assert max(coordinates[0::2]) <= box[2] + 0.01
        assert max(coordinates[1::2]) <= box[3] + 0.01


def _erc_signatures(report: JsonObject) -> tuple[tuple[object, ...], ...]:
    violations = [
        item for sheet in report.get("sheets", []) for item in sheet.get("violations", [])
    ]
    return tuple(
        sorted(
            (
                item["type"],
                item["severity"],
                tuple(entry.get("uuid") for entry in item["items"]),
            )
            for item in violations
        )
    )
