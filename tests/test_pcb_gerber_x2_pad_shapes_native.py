"""Pinned-native checks for oval and rounded-rectangle Gerber pad geometry."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Protocol, cast

import pytest

from kicad_tooling.hwrepo.evidence import digest
from kicad_tooling.hwrepo.pcb_gerber_x2_feature_geometry import (
    GerberX2CopperFeature,
    read_x2_copper_layer,
)
from kicad_tooling.hwrepo.pcb_gerber_x2_release_inputs import (
    PcbGerberX2ReleaseArtifact,
    PcbGerberX2ReleaseCopperLayer,
)
from kicad_tooling.hwrepo.pcb_gerber_x2_topology_graph import (
    CopperConnectivityGraph,
    build_copper_connectivity_graph,
)
from tests.pcb_export_lint_native_support import (
    PINNED_NATIVE_IMAGE_CASES,
    capture_native_release_export,
    direct_return_domain,
    prepare_native_project,
)

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.pcb_lint,
    pytest.mark.evidence_lint,
    pytest.mark.native_kicad,
    pytest.mark.slow,
    pytest.mark.skipif(
        os.environ.get("KICAD_RUN_NATIVE_PCB_FIXTURES") != "1",
        reason="native PCB fixtures run in the digest-pinned package acceptance lane",
    ),
]

SOURCE_BOARD = (
    Path(__file__).parent / "fixtures" / "pcb-export-connectivity" / "nettie-synthetic.kicad_pcb"
)
FILE_FUNCTION = ("Copper", "L1", "Top")


class _GeometryWithBounds(Protocol):
    bounds: tuple[float, float, float, float]


def _bounds(feature: GerberX2CopperFeature) -> tuple[float, float, float, float]:
    return cast(_GeometryWithBounds, feature.geometry).bounds


def _board_with_curved_pad_shapes() -> bytes:
    board = SOURCE_BOARD.read_text(encoding="utf-8")
    additions = (
        '  (footprint "Synthetic:ShapeProbe" (layer "F.Cu") (at 25 10)\n'
        '    (property "Reference" "JPO")\n'
        '    (property "Value" "Oval")\n'
        '    (pad "1" smd oval (at 0 0) (size 2.0 1.0) '
        '(layers "F.Cu" "F.Mask") (net 1 "RETURN_A")))\n'
        '  (footprint "Synthetic:ShapeProbe" (layer "F.Cu") (at 35 10)\n'
        '    (property "Reference" "JPR")\n'
        '    (property "Value" "RoundRect")\n'
        '    (pad "1" smd roundrect (at 0 0) (size 2.0 1.0) '
        '(roundrect_rratio 0.25) (layers "F.Cu" "F.Mask") (net 2 "RETURN_B")))\n'
        '  (segment (start 26 10) (end 27 10) (width 0.2) (layer "F.Cu") (net 1))\n'
        "  (segment (start 27.200001 10) (end 28 10) (width 0.2) "
        '(layer "F.Cu") (net 1))\n'
        '  (segment (start 36 10) (end 37 10) (width 0.2) (layer "F.Cu") (net 2))\n'
        "  (segment (start 37.200001 10) (end 38 10) (width 0.2) "
        '(layer "F.Cu") (net 2))\n'
    )
    if not board.endswith(")\n"):
        raise AssertionError("Synthetic source board does not end at the expected boundary")
    return (board[:-2] + additions + ")\n").encode("utf-8")


def _component_root(graph: CopperConnectivityGraph, feature_id: str) -> int:
    parts = graph.parts_for_feature(feature_id)
    assert parts
    return graph.root(parts[0])


@pytest.mark.parametrize(
    ("version", "image"),
    PINNED_NATIVE_IMAGE_CASES,
    ids=tuple(version for version, _ in PINNED_NATIVE_IMAGE_CASES),
)
@pytest.mark.design_lint_rule(rule_id="pcb.export_copper_open")
@pytest.mark.design_lint_rule(rule_id="pcb.export_copper_short")
def test_pinned_native_pad_shapes_join_routes_without_bridging_tiny_gaps(
    tmp_path: Path,
    version: str,
    image: str,
) -> None:
    root, _, _ = prepare_native_project(
        tmp_path,
        (
            direct_return_domain(
                "shape-control-return",
                ("J1.1", "NT1.1"),
                basis="Synthetic return control for native pad-shape export",
            ),
        ),
        pcb_source=_board_with_curved_pad_shapes(),
        kicad_version=version,
        image=image,
    )
    export_receipt, report = capture_native_release_export(root, image=image)
    assert report.status == "PASS", report.issues
    assert report.commands["version"].stdout.strip() == version
    assert report.commands["gerbers"].returncode == 0

    artifact_path = "fabrication/controller-F_Cu.gbr"
    gerber_path = export_receipt.parent / artifact_path
    assert report.artifacts_sha256[artifact_path] == digest(gerber_path)
    geometry = read_x2_copper_layer(gerber_path, FILE_FUNCTION)
    assert geometry.source_sha256 == digest(gerber_path)

    oval = next(feature for feature in geometry.features if feature.pad == "JPO.1")
    roundrect = next(feature for feature in geometry.features if feature.pad == "JPR.1")
    assert oval.net == "RETURN_A"
    assert roundrect.net == "RETURN_B"
    assert oval.definite_geometry is not None
    assert roundrect.definite_geometry is not None

    expected_oval_area = 1.0 + 0.25 * 3.141592653589793
    expected_roundrect_area = 2.0 - 0.25 + 0.0625 * 3.141592653589793
    assert oval.definite_geometry.area <= expected_oval_area <= oval.geometry.area
    assert roundrect.definite_geometry.area <= expected_roundrect_area <= roundrect.geometry.area
    assert _bounds(oval) == pytest.approx((24.0, -10.5, 26.0, -9.5), abs=0.00002)
    assert _bounds(roundrect) == pytest.approx((34.0, -10.5, 36.0, -9.5), abs=0.00002)

    tracks = [feature for feature in geometry.features if feature.pad is None]
    oval_touch = next(
        feature
        for feature in tracks
        if feature.net == "RETURN_A" and 25.0 < _bounds(feature)[0] < 27.0
    )
    oval_gap = next(
        feature for feature in tracks if feature.net == "RETURN_A" and _bounds(feature)[0] > 27.0
    )
    roundrect_touch = next(
        feature
        for feature in tracks
        if feature.net == "RETURN_B" and 35.0 < _bounds(feature)[0] < 37.0
    )
    roundrect_gap = next(
        feature for feature in tracks if feature.net == "RETURN_B" and _bounds(feature)[0] > 37.0
    )

    release_layer = PcbGerberX2ReleaseCopperLayer(
        layer="F.Cu",
        artifact=PcbGerberX2ReleaseArtifact(path=gerber_path, sha256=geometry.source_sha256),
        geometry=geometry,
    )
    graph = build_copper_connectivity_graph((release_layer,))
    assert _component_root(graph, oval.feature_id) == _component_root(graph, oval_touch.feature_id)
    assert _component_root(graph, oval.feature_id) != _component_root(graph, oval_gap.feature_id)
    assert _component_root(graph, roundrect.feature_id) == _component_root(
        graph, roundrect_touch.feature_id
    )
    assert _component_root(graph, roundrect.feature_id) != _component_root(
        graph, roundrect_gap.feature_id
    )
