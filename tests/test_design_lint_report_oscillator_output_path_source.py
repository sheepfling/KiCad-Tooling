"""Saved reports retain the source projection for mapped oscillator paths."""

from __future__ import annotations

import pytest

from kicad_tooling.hwrepo.design_lint_report_models import DesignLintReport
from kicad_tooling.hwrepo.oscillator_output_path_report_source_models import (
    OscillatorOutputPathCandidateReportSourceScan,
    OscillatorOutputPathMismatchReportSource,
)
from tests.test_oscillator_output_paths import (
    RULE_ID,
    lint_report,
    oscillator_output_netlist,
    oscillator_output_path_map,
)

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.evidence_lint]


def test_report_retains_and_replays_oscillator_path_mismatch_source() -> None:
    path_map = oscillator_output_path_map()
    report = lint_report(oscillator_output_netlist(resistor_value="1k"), path_map)

    source_scan = report.oscillator_output_path_candidate_source_scan
    assert isinstance(source_scan, OscillatorOutputPathCandidateReportSourceScan)
    assert source_scan.path_map == path_map
    finding = next(item for item in report.findings if item.rule_id == RULE_ID)
    assert source_scan.map_sha256 == finding.evidence["map_sha256"][0]
    assert source_scan.netlist_sha256 == report.netlist_sha256
    assert source_scan.requirement_count == len(path_map.paths)
    assert len(source_scan.candidates) == 1
    assert isinstance(source_scan.candidates[0], OscillatorOutputPathMismatchReportSource)

    restored = DesignLintReport.model_validate_json(report.model_dump_json())

    assert restored == report
    assert restored.schema_version == "60"


def test_configured_empty_scan_retains_map_and_unconfigured_scan_has_no_source() -> None:
    configured = lint_report(oscillator_output_netlist(), oscillator_output_path_map())
    source_scan = configured.oscillator_output_path_candidate_source_scan
    assert isinstance(source_scan, OscillatorOutputPathCandidateReportSourceScan)
    assert source_scan.candidates == ()

    unconfigured = lint_report(oscillator_output_netlist())
    assert unconfigured.oscillator_output_path_candidate_source_scan is None


@pytest.mark.parametrize("field", ("subject", "message", "evidence", "fingerprint"))
def test_current_report_rejects_tampered_oscillator_finding_projection(field: str) -> None:
    report = lint_report(
        oscillator_output_netlist(resistor_value="1k"), oscillator_output_path_map()
    )
    payload = report.model_dump(mode="python")
    finding = next(item for item in payload["findings"] if item["rule_id"] == RULE_ID)
    if field == "evidence":
        finding[field]["issues"] = ("changed mismatch",)
        finding["fingerprint"] = "0" * 64
    elif field == "fingerprint":
        finding[field] = "0" * 64
    else:
        finding[field] = f"{finding[field]} (tampered)"

    with pytest.raises(ValueError, match="Oscillator findings must match retained source rows"):
        DesignLintReport.model_validate(payload)


def test_schema_52_requires_source_and_schema_51_keeps_legacy_readback() -> None:
    report = lint_report(
        oscillator_output_netlist(resistor_value="1k"), oscillator_output_path_map()
    )
    payload = report.model_dump(mode="python")
    payload["oscillator_output_path_candidate_source_scan"] = None
    with pytest.raises(ValueError, match="schema v52 requires oscillator source rows"):
        DesignLintReport.model_validate(payload)

    payload["schema_version"] = "51"
    payload.pop("protocol_candidate_source_scan", None)
    del payload["oscillator_output_path_candidate_source_scan"]
    finding = next(item for item in payload["findings"] if item["rule_id"] == RULE_ID)
    finding["message"] = f"{finding['message']} (legacy edit)"
    restored = DesignLintReport.model_validate(payload)
    assert restored.schema_version == "51"


def test_missing_netlist_digest_retains_blocked_oscillator_observations() -> None:
    from kicad_tooling.hwrepo.design_lint import evaluate
    from kicad_tooling.hwrepo.models import ContractCoachReport, DesignLintPolicy

    observed = oscillator_output_netlist(resistor_value="1k")
    path_map = oscillator_output_path_map()
    coach = ContractCoachReport(
        status="READY_FOR_REVIEW",
        project_id="synthetic-oscillator-output-path",
        observed=observed,
        netlist_sha256=None,
    )
    report = evaluate(
        coach.project_id,
        coach,
        DesignLintPolicy(oscillator_output_path_map=path_map),
    )

    source_scan = report.oscillator_output_path_candidate_source_scan
    assert isinstance(source_scan, OscillatorOutputPathCandidateReportSourceScan)
    assert source_scan.netlist_sha256 is None
    assert len(source_scan.candidates) == 1
    assert report.status == "BLOCKED"
