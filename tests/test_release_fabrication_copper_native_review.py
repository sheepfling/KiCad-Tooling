"""Digest-pinned native controls for Gerber copper-to-netlist review."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from kicad_tooling.ci_hosted import HostedLog
from kicad_tooling.ci_hosted_fabrication_copper_multi_contour import (
    fabrication_copper_multi_contour_fixture_lane,
)
from kicad_tooling.ci_hosted_fabrication_copper_review import (
    fabrication_copper_review_fixture_lane,
)
from kicad_tooling.ci_hosted_fabrication_receipt_models import (
    NativeFabricationCopperReceipt,
)
from kicad_tooling.ci_hosted_kicad10_images import KICAD_10_NATIVE_TOOLCHAINS

pytestmark = [
    pytest.mark.release_lint,
    pytest.mark.evidence_lint,
    pytest.mark.pcb_lint,
    pytest.mark.native_kicad,
    pytest.mark.slow,
    pytest.mark.skipif(
        os.environ.get("KICAD_RUN_NATIVE_FABRICATION_COPPER_REVIEW") != "1",
        reason="native fabrication copper review runs in the digest-pinned package lane",
    ),
]


@pytest.mark.parametrize(
    "version,image",
    KICAD_10_NATIVE_TOOLCHAINS,
    ids=tuple(version for version, _image in KICAD_10_NATIVE_TOOLCHAINS),
)
def test_native_fabrication_copper_review_fault_control_and_repeatability(
    version: str, image: str
) -> None:
    root = Path(__file__).parents[1]
    log = HostedLog(root, f"native-fabrication-copper-review-{version}")

    receipt_path = fabrication_copper_review_fixture_lane(
        root, kicad_version=version, image=image, log=log
    )
    receipt = NativeFabricationCopperReceipt.model_validate_json(receipt_path.read_bytes())
    result = receipt.model_dump(mode="json")

    assert result["schema_version"] == "7"
    assert result["status"] == "PASS"
    assert result["fixture"] == "pcb-return-isolation-bridged.kicad_pcb"
    assert result["via_fixture"] == "pcb-return-alternate-layer-via.kicad_pcb"
    assert result["zone_fixture"] == "pcb-return-copper-zone-solid.kicad_pcb"
    assert result["thermal_zone_fixture"] == "pcb-return-zone-connected.kicad_pcb"
    assert result["zone_hole_fixture"] == "zone-hole.kicad_pcb"
    assert result["multiple_zone_holes_fixture"] == "zone-multiple-holes.kicad_pcb"
    assert result["kicad_version"] == version
    assert result["repeatable"] is True
    assert result["source_unchanged"] is True
    assert result["faults_keep_reference_unchanged"] is True
    assert len(result["reference_d356_sha256"]) == 64
    assert set(result["mutated_gerber_sha256"]) == {
        "missing_pad",
        "open",
        "bridge",
        "partial_via_span",
        "zone_open",
        "zone_short",
        "curved_zone_contour",
        "curved_zone_hole_contour",
        "thermal_zone_region_removed",
        "zone_hole_filled",
        "multiple_zone_holes_filled",
        "multiple_signal_cutout_removed",
        "multiple_signal_b_cutout_removed",
    }
    assert result["control"]["status"] == "MATCHED"
    assert result["control"]["terminal_count"] == 6
    assert result["control"]["primitive_count"] == 10
    assert result["via_control"]["status"] == "MATCHED"
    assert result["via_control"]["terminal_count"] == 3
    assert result["via_control"]["primitive_count"] == 6
    assert result["zone_control"]["status"] == "MATCHED"
    assert result["zone_control"]["terminal_count"] == 2
    assert result["zone_control"]["primitive_count"] == 2
    assert result["zone_control"]["region_count"] == 1
    assert result["curved_zone_control"]["status"] == "MATCHED"
    assert result["curved_zone_control"]["scope"] == (
        "positive_x2_circular_primitives_and_bounded_arc_regions"
    )
    assert result["curved_zone_control"]["region_count"] == 1
    assert result["zone_hole_control"]["status"] == "MATCHED"
    assert result["zone_hole_control"]["terminal_count"] == 3
    assert result["zone_hole_control"]["primitive_count"] == 3
    assert result["zone_hole_control"]["region_count"] == 1
    assert result["curved_zone_hole_control"]["status"] == "MATCHED"
    assert result["curved_zone_hole_control"]["terminal_count"] == 3
    assert result["curved_zone_hole_control"]["region_count"] == 1
    assert result["multiple_zone_holes_control"]["status"] == "MATCHED"
    assert result["multiple_zone_holes_control"]["terminal_count"] == 4
    assert result["multiple_zone_holes_control"]["primitive_count"] == 4
    assert result["multiple_zone_holes_control"]["region_count"] == 1
    assert result["thermal_zone_control"]["status"] == "MATCHED"
    assert result["thermal_zone_control"]["terminal_count"] == 2
    assert result["thermal_zone_control"]["primitive_count"] == 2
    assert result["thermal_zone_control"]["region_count"] == 1
    assert result["thermal_zone_region_removed_fault"]["status"] == "REVIEW"
    assert "OPEN_NET_COMPONENTS" in {
        finding["code"] for finding in result["thermal_zone_region_removed_fault"]["findings"]
    }
    assert result["missing_pad_fault"]["status"] == "REVIEW"
    assert "MISSING_TERMINAL_COPPER" in {
        finding["code"] for finding in result["missing_pad_fault"]["findings"]
    }
    assert result["open_fault"]["status"] == "REVIEW"
    assert "OPEN_NET_COMPONENTS" in {
        finding["code"] for finding in result["open_fault"]["findings"]
    }
    assert result["bridge_fault"]["status"] == "REVIEW"
    assert "CROSS_NET_COPPER_CONTACT" in {
        finding["code"] for finding in result["bridge_fault"]["findings"]
    }
    assert result["partial_via_fault"]["status"] == "REVIEW"
    assert [finding["code"] for finding in result["partial_via_fault"]["findings"]] == [
        "UNSUPPORTED_EVIDENCE"
    ]
    assert result["zone_open_fault"]["status"] == "REVIEW"
    assert "OPEN_NET_COMPONENTS" in {
        finding["code"] for finding in result["zone_open_fault"]["findings"]
    }
    assert result["zone_short_fault"]["status"] == "REVIEW"
    assert "CROSS_NET_COPPER_CONTACT" in {
        finding["code"] for finding in result["zone_short_fault"]["findings"]
    }
    assert result["zone_hole_filled_fault"]["status"] == "REVIEW"
    assert "CROSS_NET_COPPER_CONTACT" in {
        finding["code"] for finding in result["zone_hole_filled_fault"]["findings"]
    }
    assert result["multiple_zone_holes_filled_fault"]["status"] == "REVIEW"
    multiple_hole_cross_nets = {
        tuple(finding["nets"])
        for finding in result["multiple_zone_holes_filled_fault"]["findings"]
        if finding["code"] == "CROSS_NET_COPPER_CONTACT"
    }
    assert {("RETURN", "SIGNAL"), ("RETURN", "SIGNAL_B")} <= multiple_hole_cross_nets
    assert result["multiple_signal_cutout_removed_fault"]["status"] == "REVIEW"
    assert result["multiple_signal_cutout_removed_fault"]["findings"] == [
        {
            "code": "CROSS_NET_COPPER_CONTACT",
            "location": "F.Cu copper",
            "message": "Exported copper geometry for RETURN contacts geometry for SIGNAL.",
            "nets": ["RETURN", "SIGNAL"],
            "layers": ["F.Cu"],
        }
    ]
    assert result["multiple_signal_b_cutout_removed_fault"]["status"] == "REVIEW"
    assert result["multiple_signal_b_cutout_removed_fault"]["findings"] == [
        {
            "code": "CROSS_NET_COPPER_CONTACT",
            "location": "F.Cu copper",
            "message": "Exported copper geometry for RETURN contacts geometry for SIGNAL_B.",
            "nets": ["RETURN", "SIGNAL_B"],
            "layers": ["F.Cu"],
        }
    ]
    assert "OPEN_NET_COMPONENTS" not in {
        finding["code"] for finding in result["partial_via_fault"]["findings"]
    }


@pytest.mark.parametrize(
    "version,image",
    KICAD_10_NATIVE_TOOLCHAINS,
    ids=tuple(version for version, _image in KICAD_10_NATIVE_TOOLCHAINS),
)
def test_native_fabrication_copper_multiple_contours_control_and_missing_contour(
    version: str, image: str
) -> None:
    root = Path(__file__).parents[1]
    log = HostedLog(root, f"native-fabrication-copper-multiple-contours-{version}")

    control, fault = fabrication_copper_multi_contour_fixture_lane(
        root,
        kicad_version=version,
        image=image,
        log=log,
    )

    assert control.status == "MATCHED"
    assert control.region_count == 2
    assert fault.status == "REVIEW"
    assert [finding.code for finding in fault.findings] == ["OPEN_NET_COMPONENTS"]
