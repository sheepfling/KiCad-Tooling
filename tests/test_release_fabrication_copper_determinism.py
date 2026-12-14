"""Cross-process hash-seed checks for source-bound copper review reports."""

from __future__ import annotations

from pathlib import Path

import pytest

from tests.hashseed_process import run_hashseed_probe

pytestmark = [
    pytest.mark.release_lint,
    pytest.mark.evidence_lint,
    pytest.mark.pcb_lint,
    pytest.mark.slow,
]

_PROBE = Path(__file__).with_name("fabrication_copper_hashseed_probe.py")


def test_zone_hole_reviews_are_stable_across_hash_seeds() -> None:
    payloads = run_hashseed_probe(
        probe_file=_PROBE,
        output_prefix="FABRICATION_COPPER_HASHSEED_REPORTS=",
    )
    report = payloads[0]["reports"]
    assert isinstance(report, dict)
    assert report["single_control"]["status"] == "MATCHED"
    assert report["multiple_control"]["status"] == "MATCHED"
    assert report["roundrect_control"]["status"] == "MATCHED"
    assert report["roundrect_control"]["scope"] == (
        "positive_x2_circular_primitives_and_roundrect_pad_flashes"
    )
    assert report["roundrect_control"]["terminal_count"] == 6
    assert report["rotated_rect_control"]["status"] == "MATCHED"
    assert report["rotated_rect_control"]["scope"] == (
        "positive_x2_circular_primitives_and_rectangular_pad_flashes"
    )
    assert report["rotated_rect_control"]["terminal_count"] == 6
    assert report["single_filled"]["status"] == "REVIEW"
    assert report["multiple_filled"]["status"] == "REVIEW"

    signal_faults = report["signal_cutout_removed"]["findings"]
    assert signal_faults == [
        {
            "code": "CROSS_NET_COPPER_CONTACT",
            "location": "F.Cu copper",
            "message": "Exported copper geometry for RETURN contacts geometry for SIGNAL.",
            "nets": ["RETURN", "SIGNAL"],
            "layers": ["F.Cu"],
        }
    ]
    signal_b_faults = report["signal_b_cutout_removed"]["findings"]
    assert signal_b_faults == [
        {
            "code": "CROSS_NET_COPPER_CONTACT",
            "location": "F.Cu copper",
            "message": "Exported copper geometry for RETURN contacts geometry for SIGNAL_B.",
            "nets": ["RETURN", "SIGNAL_B"],
            "layers": ["F.Cu"],
        }
    ]
    multiple_contacts = {
        tuple(finding["nets"])
        for finding in report["multiple_filled"]["findings"]
        if finding["code"] == "CROSS_NET_COPPER_CONTACT"
    }
    assert multiple_contacts == {("RETURN", "SIGNAL"), ("RETURN", "SIGNAL_B")}
    assert payloads[0]["single_artifact_hashes"] == payloads[1]["single_artifact_hashes"]
    assert payloads[0]["multiple_artifact_hashes"] == payloads[1]["multiple_artifact_hashes"]
    assert payloads[0]["roundrect_artifact_hashes"] == payloads[1]["roundrect_artifact_hashes"]
    assert (
        payloads[0]["rotated_rect_artifact_hashes"] == payloads[1]["rotated_rect_artifact_hashes"]
    )
