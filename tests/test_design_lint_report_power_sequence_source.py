"""Synthetic report replay for mapped power-sequence candidates."""

from __future__ import annotations

import pytest

from kicad_tooling.hwrepo.design_lint import fingerprint
from kicad_tooling.hwrepo.design_lint_report_models import DesignLintReport
from kicad_tooling.hwrepo.design_lint_report_power_sequence_validation import (
    PowerSequenceReportValidationInput,
    validate_power_sequence_report_sources,
)
from kicad_tooling.hwrepo.power_sequence_report_source_models import (
    PowerSequenceCandidateReportSourceScan,
    PowerSequenceCycleReportSource,
    PowerSequenceMismatchReportSource,
)
from tests.power_sequence_support import (
    RULE_ID,
    lint_report,
    power_sequence_map,
    power_sequence_netlist,
    power_sequence_output_cycle_map,
    power_sequence_output_cycle_netlist,
)

pytestmark = [pytest.mark.design_lint, pytest.mark.power_lint, pytest.mark.evidence_lint]


def test_current_report_retains_and_replays_mismatch_source() -> None:
    sequence_map = power_sequence_map()
    report = lint_report(power_sequence_netlist(fault="open-enable"), sequence_map)
    source_scan = report.power_sequence_candidate_source_scan
    assert isinstance(source_scan, PowerSequenceCandidateReportSourceScan)
    assert source_scan.sequence_map == sequence_map
    assert source_scan.netlist_sha256 == report.netlist_sha256
    assert source_scan.requirement_count == len(sequence_map.stages) + len(
        sequence_map.dependencies
    )
    assert len(source_scan.candidates) == 1
    assert isinstance(source_scan.candidates[0], PowerSequenceMismatchReportSource)

    restored = DesignLintReport.model_validate_json(report.model_dump_json())

    assert restored == report
    assert restored.schema_version == "60"
    assert next(item for item in restored.findings if item.rule_id == RULE_ID) == next(
        item for item in report.findings if item.rule_id == RULE_ID
    )


@pytest.mark.parametrize(
    ("sequence_map", "observed"),
    (
        pytest.param(
            power_sequence_map(cycle=True),
            power_sequence_netlist(cycle=True),
            id="declared-cycle",
        ),
        pytest.param(
            power_sequence_output_cycle_map(cycle=True),
            power_sequence_output_cycle_netlist(cycle=True),
            id="observed-cycle",
        ),
    ),
)
def test_cycle_report_source_replays_full_finding_projection(sequence_map, observed) -> None:
    report = lint_report(observed, sequence_map)
    source_scan = report.power_sequence_candidate_source_scan
    assert isinstance(source_scan, PowerSequenceCandidateReportSourceScan)
    assert len(source_scan.candidates) == 1
    assert isinstance(source_scan.candidates[0], PowerSequenceCycleReportSource)

    restored = DesignLintReport.model_validate(report.model_dump(mode="python"))

    assert restored == report
    assert fingerprint(next(item for item in restored.findings if item.rule_id == RULE_ID)) == next(
        item.fingerprint for item in report.findings if item.rule_id == RULE_ID
    )


def test_configured_empty_scan_retains_map_and_unconfigured_scan_has_no_source() -> None:
    configured = lint_report(power_sequence_netlist(), power_sequence_map())
    source_scan = configured.power_sequence_candidate_source_scan
    assert isinstance(source_scan, PowerSequenceCandidateReportSourceScan)
    assert source_scan.candidates == ()

    unconfigured = lint_report(power_sequence_netlist())
    assert unconfigured.power_sequence_candidate_source_scan is None


def test_schema_40_blocked_partial_report_may_omit_unrun_sequence_route() -> None:
    validate_power_sequence_report_sources(
        PowerSequenceReportValidationInput(
            findings=(),
            source_scan=None,
            mapped_check_runs=(),
            report_netlist_sha256=None,
            schema_version="40",
            findings_complete=False,
        )
    )


@pytest.mark.parametrize("field", ("subject", "message", "evidence", "fingerprint"))
def test_schema_40_rejects_tampered_finding_projection(field: str) -> None:
    report = lint_report(power_sequence_netlist(fault="open-enable"), power_sequence_map())
    payload = report.model_dump(mode="python")
    findings = payload["findings"]
    assert isinstance(findings, tuple)
    finding = next(item for item in findings if item["rule_id"] == RULE_ID)
    if field == "evidence":
        finding[field]["issues"] = ("changed observed issue",)
        finding["fingerprint"] = "0" * 64
    elif field == "fingerprint":
        finding[field] = "0" * 64
    else:
        finding[field] = f"{finding[field]} (tampered)"

    with pytest.raises(ValueError, match="Power-sequence findings must match retained source rows"):
        DesignLintReport.model_validate(payload)


def test_schema_40_rejects_missing_source_and_inconsistent_source_rows() -> None:
    report = lint_report(power_sequence_netlist(fault="open-enable"), power_sequence_map())
    payload = report.model_dump(mode="python")
    del payload["power_sequence_candidate_source_scan"]
    with pytest.raises(ValueError, match="schema v40 requires power-sequence source rows"):
        DesignLintReport.model_validate(payload)

    payload = report.model_dump(mode="python")
    source_scan = payload["power_sequence_candidate_source_scan"]
    assert isinstance(source_scan, dict)
    source_scan["netlist_sha256"] = "f" * 64
    with pytest.raises(ValueError, match="source rows must match the run netlist digest"):
        DesignLintReport.model_validate(payload)


def test_schema_39_keeps_legacy_count_only_readback() -> None:
    report = lint_report(power_sequence_netlist(fault="open-enable"), power_sequence_map())
    payload = report.model_dump(mode="python")
    payload["schema_version"] = "39"
    payload.pop("protocol_candidate_source_scan", None)
    del payload["power_sequence_candidate_source_scan"]
    findings = payload["findings"]
    assert isinstance(findings, tuple)
    finding = next(item for item in findings if item["rule_id"] == RULE_ID)
    finding["message"] = f"{finding['message']} (legacy edit)"

    restored = DesignLintReport.model_validate(payload)

    assert restored.schema_version == "39"
