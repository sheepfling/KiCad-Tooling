"""Keep complete design-lint findings consistent with mapped coverage rows."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Literal

import pytest

from kicad_tooling.hwrepo.connector_coverage_models import ConnectorCoverageReport
from kicad_tooling.hwrepo.connector_return_distribution_models import (
    ConnectorReturnDistributionCoverageReport,
    ConnectorReturnDistributionEntry,
)
from kicad_tooling.hwrepo.crystal_network_models import CrystalNetworkCoverageReport
from kicad_tooling.hwrepo.design_lint_crystal_candidate_evidence import (
    CrystalNetworkFindingEvidence,
    project_crystal_network_evidence,
)
from kicad_tooling.hwrepo.design_lint_finding_identity import finding_fingerprint
from kicad_tooling.hwrepo.design_lint_finding_models import DesignLintFinding
from kicad_tooling.hwrepo.design_lint_protection_candidates import protection_candidates
from kicad_tooling.hwrepo.design_lint_rc_filter_candidate_evidence import (
    RcFilterFindingEvidence,
    project_rc_filter_evidence,
)
from kicad_tooling.hwrepo.design_lint_regulator_candidates import regulator_feedback_candidates
from kicad_tooling.hwrepo.design_lint_report_models import DesignLintReport
from kicad_tooling.hwrepo.design_lint_report_regulator_validation import (
    validate_regulator_feedback_findings,
)
from kicad_tooling.hwrepo.design_lint_return_distribution_candidates import (
    return_distribution_candidates,
)
from kicad_tooling.hwrepo.design_lint_rule_types import DesignLintRuleId
from kicad_tooling.hwrepo.design_lint_types import Candidate
from kicad_tooling.hwrepo.rc_filter_models import RcFilterCoverageReport
from kicad_tooling.hwrepo.regulator_feedback_models import RegulatorFeedbackCoverageReport
from tests.design_lint_evidence_fixtures import (
    crystal_coverage,
    external_protection_coverage,
    rc_filter_coverage,
    regulator_coverage,
)

pytestmark = [pytest.mark.design_lint, pytest.mark.evidence_lint]

_REPORT_NETLIST_HASH = "a" * 64
_INTERFACE_CATALOG_HASH = "b" * 64


def _finding(
    rule_id: DesignLintRuleId,
    subject: str,
    message: str,
    evidence: Mapping[str, tuple[str, ...]],
) -> DesignLintFinding:
    return DesignLintFinding(
        rule_id=rule_id,
        fingerprint=finding_fingerprint(rule_id=rule_id, subject=subject, evidence=evidence),
        subject=subject,
        message=message,
        evidence=evidence,
        mode="review",
        disposition="OPEN",
    )


def _candidate_finding(candidate: Candidate) -> DesignLintFinding:
    return _finding(
        candidate.rule_id,
        candidate.subject,
        candidate.message,
        candidate.evidence,
    )


def _crystal_finding(coverage: CrystalNetworkCoverageReport) -> DesignLintFinding:
    projection = project_crystal_network_evidence(
        CrystalNetworkFindingEvidence(report=coverage, entry=coverage.entries[0])
    )
    return _finding(
        projection.rule_id,
        "U1: mapped crystal load network",
        "The source-bound crystal network needs review.",
        projection.evidence,
    )


def _regulator_finding(coverage: RegulatorFeedbackCoverageReport) -> DesignLintFinding:
    return _candidate_finding(regulator_feedback_candidates(coverage)[0])


def _return_distribution_entry() -> ConnectorReturnDistributionEntry:
    return ConnectorReturnDistributionEntry(
        id="external-link",
        connector_reference="J1",
        interface_id="usb-port",
        status="OUT_OF_RANGE",
        signal_pin_map={"1": "J1.1"},
        return_pin_map={"2": "J1.2"},
        signal_pin_count=1,
        return_pin_count=1,
        required_return_pin_count=2,
        signal_to_return_ratio=1.0,
        minimum_signal_pin_count=2,
        maximum_signal_to_return_ratio=1.0,
        basis="Synthetic mapped contact budget",
        issues=("one additional return contact is required",),
    )


def _return_distribution_coverage(
    *, status: Literal["COMPLETE", "BLOCKED"] = "COMPLETE"
) -> ConnectorReturnDistributionCoverageReport:
    if status == "BLOCKED":
        return ConnectorReturnDistributionCoverageReport(
            status="BLOCKED",
            map_sha256="c" * 64,
            issue="Synthetic authored source could not be read",
        )
    return ConnectorReturnDistributionCoverageReport(
        status="COMPLETE",
        map_sha256="c" * 64,
        netlist_sha256=_REPORT_NETLIST_HASH,
        interface_catalog_sha256=_INTERFACE_CATALOG_HASH,
        entries=(_return_distribution_entry(),),
    )


def _return_distribution_report_data(
    coverage: ConnectorReturnDistributionCoverageReport,
    *,
    findings: tuple[DesignLintFinding, ...] = (),
    status: Literal["REVIEW", "BLOCKED"] = "REVIEW",
) -> dict[str, object]:
    return {
        "status": status,
        "project_id": "synthetic-source-evidence",
        "netlist_sha256": _REPORT_NETLIST_HASH,
        "connector_coverage": ConnectorCoverageReport(
            status="INCOMPLETE",
            scope="Synthetic interface catalog identity",
            netlist_sha256=_REPORT_NETLIST_HASH,
            interface_catalog_path="project/connector-interfaces.yaml",
            interface_catalog_sha256=_INTERFACE_CATALOG_HASH,
        ),
        "connector_return_distribution": coverage,
        "findings": findings,
    }


def _return_distribution_finding(
    coverage: ConnectorReturnDistributionCoverageReport,
) -> DesignLintFinding:
    return _candidate_finding(return_distribution_candidates(coverage)[0])


def test_external_protection_rows_reconcile_with_a_complete_finding_list() -> None:
    coverage = external_protection_coverage("UNDECLARED", _REPORT_NETLIST_HASH)
    report_data = {
        "status": "REVIEW",
        "project_id": "synthetic-source-evidence",
        "netlist_sha256": _REPORT_NETLIST_HASH,
        "external_protection_coverage": coverage,
    }

    with pytest.raises(ValueError, match="findings must match source-bound coverage rows"):
        DesignLintReport.model_validate(report_data)

    finding = _candidate_finding(protection_candidates(coverage)[0])
    report = DesignLintReport.model_validate({**report_data, "findings": (finding,)})
    assert report.findings == (finding,)


def test_external_protection_mismatch_rows_reconcile_with_a_complete_finding_list() -> None:
    coverage = external_protection_coverage("INCOMPLETE", _REPORT_NETLIST_HASH)
    report_data = {
        "status": "REVIEW",
        "project_id": "synthetic-source-evidence",
        "netlist_sha256": _REPORT_NETLIST_HASH,
        "external_protection_coverage": coverage,
    }

    with pytest.raises(ValueError, match="findings must match source-bound coverage rows"):
        DesignLintReport.model_validate(report_data)

    finding = _candidate_finding(protection_candidates(coverage)[0])
    report = DesignLintReport.model_validate({**report_data, "findings": (finding,)})
    assert report.findings == (finding,)


@pytest.mark.parametrize(
    ("field_name", "coverage", "rule_id"),
    (
        (
            "crystal_network_coverage",
            crystal_coverage(_REPORT_NETLIST_HASH),
            "oscillator.crystal_load_network_mismatch",
        ),
        (
            "regulator_feedback_coverage",
            regulator_coverage(_REPORT_NETLIST_HASH),
            "power.regulator_feedback_mismatch",
        ),
        (
            "rc_filter_coverage",
            rc_filter_coverage(_REPORT_NETLIST_HASH),
            "filter.rc_corner_mismatch",
        ),
    ),
)
def test_component_analysis_rows_reconcile_with_complete_findings(
    field_name: str,
    coverage: object,
    rule_id: Literal[
        "oscillator.crystal_load_network_mismatch",
        "power.regulator_feedback_mismatch",
        "filter.rc_corner_mismatch",
    ],
) -> None:
    report_data = {
        "status": "REVIEW",
        "project_id": "synthetic-source-evidence",
        "netlist_sha256": _REPORT_NETLIST_HASH,
        field_name: coverage,
    }
    missing_finding_message = (
        "Crystal network findings must match source-bound coverage entries"
        if field_name == "crystal_network_coverage"
        else "Regulator feedback findings must match source-bound coverage entries"
        if field_name == "regulator_feedback_coverage"
        else "RC-filter findings must match source-bound coverage entries"
    )
    with pytest.raises(ValueError, match=missing_finding_message):
        DesignLintReport.model_validate(report_data)

    if field_name == "crystal_network_coverage":
        assert isinstance(coverage, CrystalNetworkCoverageReport)
        finding = _crystal_finding(coverage)
    elif field_name == "regulator_feedback_coverage":
        assert isinstance(coverage, RegulatorFeedbackCoverageReport)
        finding = _regulator_finding(coverage)
    else:
        assert isinstance(coverage, RcFilterCoverageReport)
        projection = project_rc_filter_evidence(
            RcFilterFindingEvidence(report=coverage, entry=coverage.entries[0])
        )
        finding = _finding(
            projection.rule_id,
            "Synthetic mapped component mismatch",
            "A mapped component comparison needs review.",
            projection.evidence,
        )
    report = DesignLintReport.model_validate({**report_data, "findings": (finding,)})
    assert report.findings == (finding,)

    blocked_report = DesignLintReport.model_validate(
        {
            **report_data,
            "status": "BLOCKED",
            "issues": ("Another evidence route is unavailable",),
        }
    )
    assert blocked_report.findings == ()


@pytest.mark.power_lint
@pytest.mark.parametrize("damage", ("missing", "altered", "unknown", "duplicate"))
def test_regulator_feedback_findings_reconcile_with_exact_coverage_rows(
    damage: Literal["missing", "altered", "unknown", "duplicate"],
) -> None:
    coverage = regulator_coverage(_REPORT_NETLIST_HASH)
    finding = _regulator_finding(coverage)
    if damage == "missing":
        findings: tuple[DesignLintFinding, ...] = ()
    elif damage in {"altered", "unknown"}:
        evidence = dict(finding.evidence)
        field = "basis" if damage == "altered" else "profile"
        evidence[field] = ("A changed source value",) if damage == "altered" else ("unknown",)
        findings = (_finding(finding.rule_id, finding.subject, finding.message, evidence),)
    else:
        findings = (finding, finding)

    with pytest.raises(
        ValueError,
        match="Regulator feedback findings must match source-bound coverage entries",
    ):
        DesignLintReport.model_validate(
            {
                "status": "REVIEW",
                "project_id": "synthetic-source-evidence",
                "netlist_sha256": _REPORT_NETLIST_HASH,
                "regulator_feedback_coverage": coverage,
                "findings": findings,
            }
        )


@pytest.mark.power_lint
@pytest.mark.parametrize("field_name", ("subject", "message", "fingerprint"))
def test_regulator_feedback_report_rejects_prompt_projection_tampering(
    field_name: Literal["subject", "message", "fingerprint"],
) -> None:
    coverage = regulator_coverage(_REPORT_NETLIST_HASH)
    finding = _regulator_finding(coverage)
    altered_value = "0" * 64 if field_name == "fingerprint" else "Changed reviewer-facing text"
    altered_finding = finding.model_copy(update={field_name: altered_value})

    with pytest.raises(
        ValueError,
        match="Regulator feedback findings must match source-bound coverage entries",
    ):
        validate_regulator_feedback_findings(
            coverage,
            (altered_finding,),
            complete=True,
            require_candidate_projection=True,
        )


@pytest.mark.power_lint
def test_schema_40_regulator_report_keeps_legacy_evidence_only_validation() -> None:
    coverage = regulator_coverage(_REPORT_NETLIST_HASH)
    candidate = regulator_feedback_candidates(coverage)[0]
    finding = _finding(
        candidate.rule_id,
        "Historical regulator prompt subject",
        "Historical regulator prompt message",
        candidate.evidence,
    )

    validate_regulator_feedback_findings(
        coverage,
        (finding,),
        complete=True,
        require_candidate_projection=False,
    )


@pytest.mark.power_lint
def test_regulator_feedback_report_rejects_duplicate_source_profiles() -> None:
    coverage = regulator_coverage(_REPORT_NETLIST_HASH)
    duplicate_entry = coverage.entries[0].model_copy()
    duplicated_coverage = coverage.model_copy(
        update={"entries": (*coverage.entries, duplicate_entry)}
    )

    with pytest.raises(
        ValueError,
        match="Regulator feedback findings must match source-bound coverage entries",
    ):
        DesignLintReport.model_validate(
            {
                "status": "REVIEW",
                "project_id": "synthetic-source-evidence",
                "netlist_sha256": _REPORT_NETLIST_HASH,
                "regulator_feedback_coverage": duplicated_coverage,
                "findings": (_regulator_finding(coverage),),
            }
        )


@pytest.mark.component_lint
def test_crystal_network_report_rejects_evidence_that_differs_from_its_source_row() -> None:
    coverage = crystal_coverage(_REPORT_NETLIST_HASH)
    finding = _crystal_finding(coverage)
    altered_evidence = dict(finding.evidence)
    altered_evidence["basis"] = ("A different authored basis",)
    altered_finding = _finding(
        finding.rule_id,
        finding.subject,
        finding.message,
        altered_evidence,
    )

    with pytest.raises(
        ValueError,
        match="Crystal network findings must match source-bound coverage entries",
    ):
        DesignLintReport.model_validate(
            {
                "status": "REVIEW",
                "project_id": "synthetic-source-evidence",
                "netlist_sha256": _REPORT_NETLIST_HASH,
                "crystal_network_coverage": coverage,
                "findings": (altered_finding,),
            }
        )


def test_blocked_report_can_retain_coverage_without_a_complete_finding_list() -> None:
    report = DesignLintReport.model_validate(
        {
            "status": "BLOCKED",
            "project_id": "synthetic-source-evidence",
            "netlist_sha256": _REPORT_NETLIST_HASH,
            "external_protection_coverage": external_protection_coverage(
                "UNDECLARED", _REPORT_NETLIST_HASH
            ),
        }
    )

    assert report.external_protection_coverage.entries[0].status == "UNDECLARED"


@pytest.mark.connector_lint
@pytest.mark.return_path_lint
def test_return_distribution_finding_matches_its_exact_coverage_entry() -> None:
    coverage = _return_distribution_coverage()
    finding = _return_distribution_finding(coverage)

    report = DesignLintReport.model_validate(
        _return_distribution_report_data(coverage, findings=(finding,))
    )

    assert report.findings == (finding,)
    assert report.connector_return_distribution.entries[0].id == finding.evidence["profile"][0]


@pytest.mark.connector_lint
@pytest.mark.return_path_lint
@pytest.mark.parametrize(
    "damage",
    ("missing", "altered", "subject", "message", "fingerprint"),
)
def test_return_distribution_findings_must_reconcile_with_coverage_rows(
    damage: Literal["missing", "altered", "subject", "message", "fingerprint"],
) -> None:
    coverage = _return_distribution_coverage()
    finding = _return_distribution_finding(coverage)
    if damage == "missing":
        findings: tuple[DesignLintFinding, ...] = ()
    else:
        if damage == "altered":
            evidence = dict(finding.evidence)
            evidence["basis"] = ("A different authored basis",)
            changed = _finding(finding.rule_id, finding.subject, finding.message, evidence)
        elif damage == "subject":
            changed = _finding(
                finding.rule_id,
                "J9: changed return allocation subject",
                finding.message,
                finding.evidence,
            )
        elif damage == "message":
            changed = _finding(
                finding.rule_id,
                finding.subject,
                "The authored ratio and source prompt were changed.",
                finding.evidence,
            )
        else:
            changed = finding.model_copy(update={"fingerprint": "f" * 64})
        findings = (changed,)

    with pytest.raises(ValueError, match="findings must match source-bound coverage entries"):
        DesignLintReport.model_validate(
            _return_distribution_report_data(coverage, findings=findings)
        )


@pytest.mark.connector_lint
@pytest.mark.return_path_lint
def test_blocked_return_distribution_coverage_can_be_retained_without_findings() -> None:
    coverage = _return_distribution_coverage(status="BLOCKED")

    report = DesignLintReport.model_validate(
        _return_distribution_report_data(coverage, status="BLOCKED")
    )

    assert report.status == "BLOCKED"
    assert report.connector_return_distribution.status == "BLOCKED"
