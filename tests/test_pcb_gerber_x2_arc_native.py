"""Exact-image native export controls for Gerber circular-arc support."""

from __future__ import annotations

import os
from importlib import import_module
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.evidence import digest
from kicad_tooling.hwrepo.pcb_gerber_x2_feature_geometry import read_x2_copper_layer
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


def _board_with_arc() -> bytes:
    board = SOURCE_BOARD.read_text(encoding="utf-8")
    arc = (
        "  (arc (start 20 20) (mid 20.585786 21.414214) (end 22 22) "
        '(width 0.3) (layer "F.Cu") (net 1) '
        '(uuid "b6a37e55-772a-4c42-9f03-8c7f88335109"))\n'
    )
    if not board.endswith(")\n"):
        raise AssertionError("Synthetic source board does not end at the expected boundary")
    return (board[:-2] + arc + ")\n").encode("utf-8")


@pytest.mark.parametrize(
    ("version", "image"),
    PINNED_NATIVE_IMAGE_CASES,
    ids=tuple(version for version, _ in PINNED_NATIVE_IMAGE_CASES),
)
def test_pinned_native_export_emits_parseable_x2_arc(
    tmp_path: Path,
    version: str,
    image: str,
) -> None:
    root, _, _ = prepare_native_project(
        tmp_path,
        (
            direct_return_domain(
                "arc-control-return",
                ("J1.1", "NT1.1"),
                basis="Synthetic same-net return expectation for arc export control",
            ),
        ),
        pcb_source=_board_with_arc(),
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
    parser = import_module("gerbonara").GerberFile
    gerber = parser.from_string(gerber_path.read_text(encoding="utf-8"), filename=gerber_path)
    arc_primitives = [
        primitive
        for item in gerber.objects
        for primitive in item.to_primitives()
        if type(primitive).__name__ == "Arc"
    ]
    layer = read_x2_copper_layer(gerber_path, ("Copper", "L1", "Top"))
    arc_features = [
        feature
        for feature in layer.features
        if feature.net == "RETURN_A" and feature.geometry.bounds[0] > 15
    ]
    assert len(arc_primitives) == 1
    assert len(arc_features) == 1
    assert arc_features[0].definite_geometry is not None
    assert arc_features[0].geometry.bounds == pytest.approx(
        (19.85, -22.15, 22.15, -19.85), abs=0.00003
    )
    assert arc_features[0].geometry.area == pytest.approx(1.013322676, abs=0.00003)
    repeated = read_x2_copper_layer(gerber_path, ("Copper", "L1", "Top"))
    assert repeated.source_sha256 == layer.source_sha256
    repeated_arc = [
        feature
        for feature in repeated.features
        if feature.net == "RETURN_A" and feature.geometry.bounds[0] > 15
    ]
    assert len(repeated_arc) == 1
    assert repeated_arc[0].geometry.wkb == arc_features[0].geometry.wkb
