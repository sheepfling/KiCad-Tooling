"""Keep complete design-lint findings consistent with mapped coverage rows."""

from __future__ import annotations

from typing import Literal

import pytest

from kicad_tooling.hwrepo.design_lint_finding_models import DesignLintFinding
from kicad_tooling.hwrepo.design_lint_protection_candidate_evidence import (
    ProtectionMismatchFindingEvidence,
    UnreviewedProtectionFindingEvidence,
    project_protection_mismatch_evidence,
    project_unreviewed_protection_evidence,
)
from kicad_tooling.hwrepo.design_lint_report_models import DesignLintReport
from tests.design_lint_evidence_fixtures import (
    external_protection_coverage,
)
from tests.design_lint_finding_support import canonical_finding

pytestmark = [pytest.mark.design_lint, pytest.mark.evidence_lint]

_REPORT_NETLIST_HASH = "a" * 64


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

    finding = canonical_finding(
        DesignLintFinding(
            rule_id="protection.unreviewed_interface_pin",
            fingerprint="d" * 64,
            subject="J1.1: synthetic interface",
            message="A protection applicability decision is needed.",
            evidence=project_unreviewed_protection_evidence(
                UnreviewedProtectionFindingEvidence(coverage, coverage.entries[0])
            ).evidence,
            mode="review",
            disposition="OPEN",
        )
    )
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

    finding = canonical_finding(
        DesignLintFinding(
            rule_id="protection.mapped_device_mismatch",
            fingerprint="f" * 64,
            subject="J1.1: mapped protection requirement",
            message="The synthetic mapped protection evidence differs from its expected pin map.",
            evidence=project_protection_mismatch_evidence(
                ProtectionMismatchFindingEvidence(coverage, coverage.entries[0])
            ).evidence,
            mode="review",
            disposition="OPEN",
        )
    )
    report = DesignLintReport.model_validate({**report_data, "findings": (finding,)})
    assert report.findings == (finding,)


@pytest.mark.parametrize(
    ("field_name", "coverage", "rule_id"),
    (),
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
    with pytest.raises(ValueError, match="findings must match source-bound coverage rows"):
        DesignLintReport.model_validate(report_data)

    finding = canonical_finding(
        DesignLintFinding(
            rule_id=rule_id,
            fingerprint="e" * 64,
            subject="Synthetic mapped component mismatch",
            message="A mapped component comparison needs review.",
            evidence={"component": ("U1",)},
            mode="review",
            disposition="OPEN",
        )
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


@pytest.mark.design_lint_rule(rule_id="protection.unreviewed_interface_pin")
@pytest.mark.design_lint_rule(rule_id="protection.mapped_device_mismatch")
def test_protection_finding_evidence_cannot_be_changed() -> None:
    cases: tuple[
        tuple[
            Literal["UNDECLARED", "INCOMPLETE"],
            Literal["protection.unreviewed_interface_pin", "protection.mapped_device_mismatch"],
        ],
        ...,
    ] = (
        ("UNDECLARED", "protection.unreviewed_interface_pin"),
        ("INCOMPLETE", "protection.mapped_device_mismatch"),
    )
    for status, rule in cases:
        coverage = external_protection_coverage(status, _REPORT_NETLIST_HASH)
        entry = coverage.entries[0]
        projection = (
            project_unreviewed_protection_evidence(
                UnreviewedProtectionFindingEvidence(coverage, entry)
            )
            if status == "UNDECLARED"
            else project_protection_mismatch_evidence(
                ProtectionMismatchFindingEvidence(coverage, entry)
            )
        )
        finding = canonical_finding(
            DesignLintFinding(
                rule_id=rule,
                fingerprint="e" * 64,
                subject="Synthetic protection",
                message="Review protection.",
                evidence=projection.evidence,
                mode="review",
                disposition="OPEN",
            )
        )
        report = DesignLintReport(
            status="REVIEW",
            project_id="synthetic",
            netlist_sha256=_REPORT_NETLIST_HASH,
            external_protection_coverage=coverage,
            findings=(finding,),
        )
        altered = finding.model_copy(
            update={"evidence": {**finding.evidence, "connector": ("J2",)}}
        )
        with pytest.raises(ValueError, match="findings must match source-bound coverage rows"):
            DesignLintReport.model_validate({**report.model_dump(), "findings": (altered,)})
