"""Exact-image native copper-zone region controls for X2 identity recovery."""

from __future__ import annotations

import os
from pathlib import Path

import pytest
from shapely.geometry import Point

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


def _board_with_copper_zone(*, keepout_hole: bool = False) -> bytes:
    board = SOURCE_BOARD.read_text(encoding="utf-8")
    zone = """  (zone
    (net 1)
    (net_name "RETURN_A")
    (layers "F.Cu")
    (uuid "00000000-0000-0000-0000-000000000054")
    (name "SYNTHETIC_COPPER_REGION")
    (hatch edge 0.5)
    (connect_pads (clearance 0.2))
    (min_thickness 0.25)
    (fill yes (thermal_gap 0.5) (thermal_bridge_width 0.5))
    (polygon
      (pts
        (xy 18 18)
        (xy 24 18)
        (xy 24 24)
        (xy 18 24)
      )
    )
  )
"""
    keepout = """  (zone
    (net 0)
    (net_name "")
    (layers "F.Cu")
    (uuid "00000000-0000-0000-0000-000000000055")
    (name "SYNTHETIC_COPPER_KEEPOUT")
    (keepout
      (tracks not_allowed)
      (vias not_allowed)
      (pads not_allowed)
      (copperpour not_allowed)
      (footprints not_allowed)
    )
    (polygon
      (pts
        (xy 20 20)
        (xy 22 20)
        (xy 22 22)
        (xy 20 22)
      )
    )
  )
"""
    if not board.endswith(")\n"):
        raise AssertionError("Synthetic source board does not end at the expected boundary")
    return (board[:-2] + zone + (keepout if keepout_hole else "") + ")\n").encode("utf-8")


@pytest.mark.parametrize(
    ("version", "image"),
    PINNED_NATIVE_IMAGE_CASES,
    ids=tuple(version for version, _ in PINNED_NATIVE_IMAGE_CASES),
)
def test_pinned_native_copper_zone_region_preserves_net_and_geometry(
    tmp_path: Path,
    version: str,
    image: str,
) -> None:
    root, _, _ = prepare_native_project(
        tmp_path,
        (
            direct_return_domain(
                "region-probe-return",
                ("J1.1", "NT1.1"),
                basis="Synthetic native copper-zone region export control",
            ),
        ),
        pcb_source=_board_with_copper_zone(),
        kicad_version=version,
        image=image,
    )
    export_receipt, report = capture_native_release_export(root, image=image)
    gerber_path = export_receipt.parent / "fabrication/controller-F_Cu.gbr"

    assert report.status == "PASS", report.issues
    assert report.commands["version"].stdout.strip() == version
    assert report.commands["gerbers"].returncode == 0
    assert report.artifacts_sha256["fabrication/controller-F_Cu.gbr"] == digest(gerber_path)
    source_text = gerber_path.read_text(encoding="utf-8")
    source_lines = source_text.splitlines()
    region_start = source_lines.index("G36*")
    assert "%TO.N,RETURN_A*%" in source_lines[region_start - 4 : region_start]

    layer = read_x2_copper_layer(gerber_path, ("Copper", "L1", "Top"))
    regions = tuple(feature for feature in layer.features if feature.aperture_function is None)
    assert len(regions) == 1
    assert regions[0].net == "RETURN_A"
    assert regions[0].definite_geometry is None
    assert regions[0].geometry.covers(Point(21, -21))
    repeated = read_x2_copper_layer(gerber_path, ("Copper", "L1", "Top"))
    repeated_region = next(
        feature for feature in repeated.features if feature.aperture_function is None
    )
    assert repeated.source_sha256 == layer.source_sha256
    assert repeated_region.geometry.wkb == regions[0].geometry.wkb


@pytest.mark.parametrize(
    ("version", "image"),
    PINNED_NATIVE_IMAGE_CASES,
    ids=tuple(version for version, _ in PINNED_NATIVE_IMAGE_CASES),
)
def test_pinned_native_zone_keepout_hole_preserves_cut_in_geometry(
    tmp_path: Path,
    version: str,
    image: str,
) -> None:
    root, _, _ = prepare_native_project(
        tmp_path,
        (
            direct_return_domain(
                "region-cut-in-probe-return",
                ("J1.1", "NT1.1"),
                basis="Synthetic native copper-zone keepout hole control",
            ),
        ),
        pcb_source=_board_with_copper_zone(keepout_hole=True),
        kicad_version=version,
        image=image,
    )
    export_receipt, report = capture_native_release_export(root, image=image)
    gerber_path = export_receipt.parent / "fabrication/controller-F_Cu.gbr"

    assert report.status == "PASS", report.issues
    assert report.commands["version"].stdout.strip() == version
    assert report.commands["gerbers"].returncode == 0
    assert report.artifacts_sha256["fabrication/controller-F_Cu.gbr"] == digest(gerber_path)
    layer = read_x2_copper_layer(gerber_path, ("Copper", "L1", "Top"))
    regions = tuple(feature for feature in layer.features if feature.aperture_function is None)

    assert len(regions) == 1
    assert regions[0].net == "RETURN_A"
    assert regions[0].geometry.covers(Point(19, -19))
    assert not regions[0].geometry.covers(Point(21, -21))
