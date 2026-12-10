"""Bind each external-protection finding to its exact coverage projection."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Literal

import pytest

from kicad_tooling.hwrepo.design_lint_finding_identity import candidate_fingerprint
from kicad_tooling.hwrepo.design_lint_finding_models import DesignLintFinding
from kicad_tooling.hwrepo.design_lint_protection_candidate_evidence import (
    ProtectionMismatchEvidenceFields,
    ProtectionMismatchFindingEvidence,
    UnreviewedProtectionEvidenceFields,
    UnreviewedProtectionFindingEvidence,
)
from kicad_tooling.hwrepo.design_lint_protection_candidates import protection_candidates
from kicad_tooling.hwrepo.design_lint_report_models import DesignLintReport
from kicad_tooling.hwrepo.design_lint_types import Candidate
from kicad_tooling.hwrepo.external_protection_models import ExternalProtectionCoverageReport
from tests.design_lint_evidence_fixtures import external_protection_coverage

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.interface_lint,
    pytest.mark.evidence_lint,
]

_REPORT_NETLIST_HASH = "a" * 64


def _finding(
    candidate: Candidate,
    *,
    evidence: Mapping[str, tuple[str, ...]] | None = None,
    subject: str | None = None,
    message: str | None = None,
) -> DesignLintFinding:
    return DesignLintFinding(
        rule_id=candidate.rule_id,
        fingerprint=candidate_fingerprint(candidate),
        subject=candidate.subject if subject is None else subject,
        message=candidate.message if message is None else message,
        evidence=candidate.evidence if evidence is None else evidence,
        mode="review",
        disposition="OPEN",
    )


def _report(
    coverage: ExternalProtectionCoverageReport,
    findings: tuple[DesignLintFinding, ...],
) -> DesignLintReport:
    return DesignLintReport.model_validate(
        {
            "status": "REVIEW",
            "project_id": "synthetic-source-evidence",
            "netlist_sha256": _REPORT_NETLIST_HASH,
            "external_protection_coverage": coverage,
            "findings": findings,
        }
    )


def test_protection_finding_fields_have_named_typed_contracts() -> None:
    assert UnreviewedProtectionEvidenceFields.__required_keys__ == {
        "connector",
        "signal",
        "net",
    }
    assert ProtectionMismatchEvidenceFields.__required_keys__ == {
        "connector",
        "signal",
        "expected_net",
        "observed_nets",
        "protection_devices",
        "issues",
    }


@pytest.mark.parametrize("status", ("COMPLETE", "UNDECLARED", "INCOMPLETE"))
def test_complete_report_accepts_only_the_source_derived_protection_projection(
    status: Literal["COMPLETE", "UNDECLARED", "INCOMPLETE"],
) -> None:
    coverage = external_protection_coverage(status, _REPORT_NETLIST_HASH)
    candidates = protection_candidates(coverage)
    findings = tuple(_finding(candidate) for candidate in candidates)

    report = _report(coverage, findings)

    assert report.findings == findings


@pytest.mark.parametrize(
    ("subject", "message", "evidence"),
    (
        ("J1.9: unrelated pin", None, None),
        (None, "The source-derived prompt was altered.", None),
        (None, None, {"connector": ("J9",), "signal": ("unknown",), "net": ()}),
    ),
)
def test_same_count_with_altered_protection_projection_is_rejected(
    subject: str | None,
    message: str | None,
    evidence: Mapping[str, tuple[str, ...]] | None,
) -> None:
    coverage = external_protection_coverage("UNDECLARED", _REPORT_NETLIST_HASH)
    candidate = protection_candidates(coverage)[0]
    altered = _finding(candidate, subject=subject, message=message, evidence=evidence)

    with pytest.raises(ValueError, match="External-protection findings must match"):
        _report(coverage, (altered,))


@pytest.mark.parametrize("kind", ("missing", "duplicate"))
def test_missing_or_duplicate_protection_findings_are_rejected(kind: str) -> None:
    coverage = external_protection_coverage("UNDECLARED", _REPORT_NETLIST_HASH)
    candidate = protection_candidates(coverage)[0]
    finding = _finding(candidate)
    findings = () if kind == "missing" else (finding, finding)

    with pytest.raises(ValueError, match="External-protection findings must match"):
        _report(coverage, findings)


@pytest.mark.parametrize("status", ("UNDECLARED", "INCOMPLETE"))
def test_protection_source_evidence_rejects_an_equal_but_distinct_coverage_entry(
    status: Literal["UNDECLARED", "INCOMPLETE"],
) -> None:
    coverage = external_protection_coverage(status, _REPORT_NETLIST_HASH)
    original = coverage.entries[0]
    equal_copy = original.model_copy()
    assert equal_copy == original
    assert equal_copy is not original

    with pytest.raises(ValueError, match="exact source entry"):
        if status == "UNDECLARED":
            UnreviewedProtectionFindingEvidence(report=coverage, entry=equal_copy)
        else:
            ProtectionMismatchFindingEvidence(report=coverage, entry=equal_copy)


def test_duplicate_protection_source_rows_cannot_collapse_into_one_finding_identity() -> None:
    coverage = external_protection_coverage("UNDECLARED", _REPORT_NETLIST_HASH)
    duplicate = coverage.entries[0].model_copy()
    duplicated_coverage = coverage.model_copy(update={"entries": (coverage.entries[0], duplicate)})
    candidates = protection_candidates(duplicated_coverage)
    assert len(candidates) == 2

    with pytest.raises(ValueError, match="External-protection findings must match"):
        _report(duplicated_coverage, tuple(_finding(candidate) for candidate in candidates))
