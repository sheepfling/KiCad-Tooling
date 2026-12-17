"""Digest-pinned native controls for fabrication drill review."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from kicad_tooling.ci_hosted import HostedLog
from kicad_tooling.ci_hosted_fabrication_drill_review import (
    fabrication_drill_review_fixture_lane,
)
from kicad_tooling.ci_hosted_fabrication_receipt_models import (
    NativeFabricationDrillReceipt,
)
from kicad_tooling.ci_hosted_kicad10_images import KICAD_10_NATIVE_TOOLCHAINS

pytestmark = [
    pytest.mark.release_lint,
    pytest.mark.evidence_lint,
    pytest.mark.pcb_lint,
    pytest.mark.native_kicad,
    pytest.mark.slow,
    pytest.mark.skipif(
        os.environ.get("KICAD_RUN_NATIVE_FABRICATION_DRILL_REVIEW") != "1",
        reason="native fabrication review runs in the digest-pinned package acceptance lane",
    ),
]


@pytest.mark.parametrize(
    "version,image",
    KICAD_10_NATIVE_TOOLCHAINS,
    ids=tuple(version for version, _image in KICAD_10_NATIVE_TOOLCHAINS),
)
def test_native_fabrication_drill_review_fault_control_and_repeatability(
    version: str, image: str
) -> None:
    root = Path(__file__).parents[1]
    log = HostedLog(root, f"native-fabrication-drill-review-{version}")

    receipt_path = fabrication_drill_review_fixture_lane(
        root, kicad_version=version, image=image, log=log
    )
    receipt = NativeFabricationDrillReceipt.model_validate_json(receipt_path.read_bytes())
    result = receipt.model_dump(mode="json")

    assert result["schema_version"] == "4"
    assert result["status"] == "PASS"
    assert result["fixture"] == "fabrication-drill-review-board-with-npth"
    assert result["kicad_version"] == version
    assert result["repeatable"] is True
    assert result["control"]["status"] == "MATCHED"
    assert result["control"]["netlist_plated_location_count"] == 1
    assert result["control"]["netlist_unplated_location_count"] == 1
    assert result["plated_fault"]["status"] == "REVIEW"
    assert [finding["code"] for finding in result["plated_fault"]["findings"]] == [
        "MISSING_PLATED_DRILL"
    ]
    assert result["unplated_fault"]["status"] == "REVIEW"
    assert [finding["code"] for finding in result["unplated_fault"]["findings"]] == [
        "MISSING_UNPLATED_DRILL"
    ]
    assert result["unexpected_plated_fault"]["status"] == "REVIEW"
    assert [finding["code"] for finding in result["unexpected_plated_fault"]["findings"]] == [
        "UNEXPECTED_PLATED_DRILL"
    ]
    assert result["unexpected_unplated_fault"]["status"] == "REVIEW"
    assert [finding["code"] for finding in result["unexpected_unplated_fault"]["findings"]] == [
        "UNEXPECTED_UNPLATED_DRILL"
    ]
    assert result["plated_size_fault"]["status"] == "REVIEW"
    assert [finding["code"] for finding in result["plated_size_fault"]["findings"]] == [
        "DRILL_SIZE_MISMATCH"
    ]
    assert result["plated_size_fault"]["findings"][0]["d356_drill_diameter_nm"] == 299720
    assert result["plated_size_fault"]["findings"][0]["excellon_tool_diameter_nm"] == 600000
    assert result["plated_size_fault"]["findings"][0]["diameter_tolerance_nm"] == 1770
    assert result["unplated_size_fault"]["status"] == "REVIEW"
    assert [finding["code"] for finding in result["unplated_size_fault"]["findings"]] == [
        "DRILL_SIZE_MISMATCH"
    ]
    assert result["unplated_size_fault"]["findings"][0]["d356_drill_diameter_nm"] == 1000760
    assert result["unplated_size_fault"]["findings"][0]["excellon_tool_diameter_nm"] == 800000
    assert result["unplated_size_fault"]["findings"][0]["diameter_tolerance_nm"] == 1770
    assert result["mirrored_fault"]["status"] == "REVIEW"
    assert [finding["code"] for finding in result["mirrored_fault"]["findings"]] == [
        "MISSING_PLATED_DRILL",
        "UNEXPECTED_PLATED_DRILL",
        "MISSING_UNPLATED_DRILL",
        "UNEXPECTED_UNPLATED_DRILL",
    ]
