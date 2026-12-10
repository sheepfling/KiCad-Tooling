"""Saved RF antenna reports replay exact candidates from their retained rows."""

from __future__ import annotations

from collections.abc import Callable

import pytest

from kicad_tooling.hwrepo.design_lint_finding_models import DesignLintFinding
from kicad_tooling.hwrepo.design_lint_report_models import DesignLintReport
from kicad_tooling.hwrepo.design_lint_report_pcb_rf_antenna_validation import (
    PcbRfAntennaReportValidationInput,
    validate_pcb_rf_antenna_findings,
)
from kicad_tooling.hwrepo.design_lint_report_status_validation import ReportSchemaVersion
from kicad_tooling.hwrepo.models import DesignLintPolicy
from kicad_tooling.hwrepo.pcb_rf_antenna_models import (
    PcbRfModuleAntennaCoverageReport,
    PcbRfModuleAntennaMap,
)
from tests.pcb_rf_antenna_support import lint_report, netlist, requirement, snapshot

pytestmark = [pytest.mark.design_lint, pytest.mark.pcb_lint, pytest.mark.evidence_lint]

_RULE_ID = "pcb.rf_module_antenna_keepout_coverage"


def _report(*, pad_net: str | None = "RF_IN") -> DesignLintReport:
    policy = DesignLintPolicy(
        pcb_rf_module_antenna_map=PcbRfModuleAntennaMap(
            basis="Synthetic reviewed antenna requirement",
            requirements=(requirement(),),
        )
    )
    return lint_report(
        policy=policy,
        source_netlist=netlist(),
        observed_board=snapshot(pad_net=pad_net),
    )


def _validate(
    report,
    *,
    schema_version: ReportSchemaVersion = "45",
    complete: bool = True,
    findings: tuple[DesignLintFinding, ...] | None = None,
) -> None:
    validate_pcb_rf_antenna_findings(
        PcbRfAntennaReportValidationInput(
            coverage=report.pcb_rf_module_antenna_coverage,
            findings=report.findings if findings is None else findings,
            complete=complete,
            schema_version=schema_version,
        )
    )


def _change(
    finding: DesignLintFinding,
    change: Callable[[dict[str, object]], None],
) -> DesignLintFinding:
    fields = finding.model_dump()
    change(fields)
    return DesignLintFinding.model_validate(fields)


def test_schema_45_replays_complete_and_incomplete_antenna_coverage() -> None:
    complete_report = _report()
    incomplete_report = _report(pad_net="RF_OUT")

    assert complete_report.pcb_rf_module_antenna_coverage.status == "COMPLETE"
    assert not any(item.rule_id == _RULE_ID for item in complete_report.findings)
    assert incomplete_report.pcb_rf_module_antenna_coverage.status == "INCOMPLETE"
    assert sum(item.rule_id == _RULE_ID for item in incomplete_report.findings) == 1

    _validate(complete_report)
    _validate(incomplete_report)


@pytest.mark.parametrize("field", ["subject", "message", "evidence", "fingerprint"])
def test_schema_45_rejects_changed_candidate_projection(field: str) -> None:
    report = _report(pad_net="RF_OUT")
    finding = next(item for item in report.findings if item.rule_id == _RULE_ID)

    def alter(fields: dict[str, object]) -> None:
        if field in {"subject", "message"}:
            fields[field] = "altered report field"
        elif field == "fingerprint":
            fields[field] = "f" * 64
        else:
            evidence = dict(fields["evidence"])
            key = next(iter(evidence))
            evidence[key] = ("altered evidence",)
            fields["evidence"] = evidence

    findings = tuple(_change(item, alter) if item is finding else item for item in report.findings)
    with pytest.raises(ValueError, match="RF module antenna findings"):
        _validate(report, findings=findings)


def test_schema_45_rejects_findings_without_matching_coverage_rows() -> None:
    incomplete_report = _report(pad_net="RF_OUT")
    complete_report = _report()
    antenna_finding = next(item for item in incomplete_report.findings if item.rule_id == _RULE_ID)

    with pytest.raises(ValueError, match="RF module antenna findings"):
        _validate(complete_report, findings=(antenna_finding,))


def test_schema_44_compatibility_and_incomplete_collections_keep_prior_behavior() -> None:
    report = _report(pad_net="RF_OUT")
    finding = next(item for item in report.findings if item.rule_id == _RULE_ID)
    altered = _change(finding, lambda fields: fields.update(subject="legacy subject"))

    _validate(report, schema_version="44", findings=(altered,))
    _validate(report, complete=False, findings=(altered,))


@pytest.mark.parametrize("status", ["BLOCKED", "DISABLED", "NOT_REQUESTED"])
def test_schema_45_unavailable_coverage_has_no_projected_candidate(status: str) -> None:
    report = _report(pad_net="RF_OUT")
    unavailable = PcbRfModuleAntennaCoverageReport(
        status=status,
        issue="native geometry was not supplied" if status == "BLOCKED" else None,
    )
    unavailable_report = report.model_copy(update={"pcb_rf_module_antenna_coverage": unavailable})

    _validate(unavailable_report, findings=())
    antenna_finding = next(item for item in report.findings if item.rule_id == _RULE_ID)
    with pytest.raises(ValueError, match="RF module antenna findings"):
        _validate(unavailable_report, findings=(antenna_finding,))
