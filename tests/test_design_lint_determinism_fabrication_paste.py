"""Cross-process determinism for source-bound paste-aperture reports."""

from __future__ import annotations

import pytest

from tests.design_lint_fixtures.hashseed_reports import hashseed_probe_reports

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.evidence_lint,
    pytest.mark.pcb_lint,
    pytest.mark.slow,
]


def test_missing_paste_opening_and_control_reports_are_deterministic() -> None:
    reports = hashseed_probe_reports(families=("fabrication_paste_coverage",))
    fault = reports["fabrication_paste_coverage_fault"]
    control = reports["fabrication_paste_coverage_control"]

    assert fault["board_sha256"] == control["board_sha256"]
    assert fault["artifact_sha256"].keys() == control["artifact_sha256"].keys()
    for artifact in fault["artifact_sha256"]:
        if artifact == "fabrication/board-F_Paste.gbr":
            assert fault["artifact_sha256"][artifact] != control["artifact_sha256"][artifact]
        else:
            assert fault["artifact_sha256"][artifact] == control["artifact_sha256"][artifact]

    assert fault["status"] == "REVIEW"
    assert fault["solder_paste_aperture_coverage"] == "complete"
    assert fault["solder_paste_apertures_checked"] == 2
    assert [finding["code"] for finding in fault["findings"]] == ["SOURCE_PASTE_APERTURE_MISSING"]
    assert fault["findings"][0]["contacts"] == ["J1-2"]
    assert fault["findings"][0]["missing_layers"] == ["F.Paste"]

    assert control["status"] == "PASS"
    assert control["findings"] == []

    area_fault = reports["fabrication_paste_area_minimum_fault"]
    area_control = reports["fabrication_paste_area_minimum_control"]
    assert area_fault["board_sha256"] == area_control["board_sha256"]
    assert area_fault["artifact_sha256"].keys() == area_control["artifact_sha256"].keys()
    for artifact in area_fault["artifact_sha256"]:
        if artifact == "fabrication/board-F_Paste.gbr":
            assert (
                area_fault["artifact_sha256"][artifact] != area_control["artifact_sha256"][artifact]
            )
        else:
            assert (
                area_fault["artifact_sha256"][artifact] == area_control["artifact_sha256"][artifact]
            )
    assert area_fault["status"] == "REVIEW"
    assert area_fault["solder_paste_aperture_coverage"] == "complete"
    assert area_fault["paste_aperture_minimum_coverage"] == "complete"
    assert area_fault["paste_aperture_minimums_checked"] == 1
    assert [finding["code"] for finding in area_fault["findings"]] == [
        "SOURCE_PASTE_APERTURE_BELOW_MINIMUM_AREA"
    ]
    assert area_fault["findings"][0]["contacts"] == ["J1-1"]
    assert area_fault["findings"][0]["paste_area_evidence"]["observed_area_ratio"] == 0.0625
    assert area_control["status"] == "PASS"
    assert area_control["findings"] == []
