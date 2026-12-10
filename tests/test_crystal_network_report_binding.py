"""Bind crystal report findings to the live source candidate projection."""

from __future__ import annotations

import pytest

from kicad_tooling.hwrepo.crystal_network_models import CrystalNetworkCoverageReport
from kicad_tooling.hwrepo.design_lint_crystal_candidates import crystal_network_candidates
from kicad_tooling.hwrepo.design_lint_finding_identity import candidate_fingerprint
from kicad_tooling.hwrepo.design_lint_finding_models import DesignLintFinding
from kicad_tooling.hwrepo.design_lint_report_crystal_validation import (
    validate_crystal_network_findings,
)
from tests.design_lint_evidence_fixtures import crystal_coverage

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.evidence_lint]

_NETLIST_HASH = "a" * 64
_MISMATCH = "Crystal network findings must match source-bound coverage entries"


def _coverage() -> CrystalNetworkCoverageReport:
    return crystal_coverage(_NETLIST_HASH)


def _finding(coverage: CrystalNetworkCoverageReport) -> DesignLintFinding:
    candidate = crystal_network_candidates(coverage)[0]
    return DesignLintFinding(
        rule_id=candidate.rule_id,
        fingerprint=candidate_fingerprint(candidate),
        subject=candidate.subject,
        message=candidate.message,
        evidence=candidate.evidence,
        mode="review",
        disposition="OPEN",
    )


def test_schema_43_replays_the_complete_crystal_candidate() -> None:
    coverage = _coverage()
    finding = _finding(coverage)

    validate_crystal_network_findings(coverage, (finding,), complete=True, schema_version="43")

    changed_findings = (
        finding.model_copy(update={"subject": "changed oscillator"}),
        finding.model_copy(update={"message": "Changed crystal review message."}),
        finding.model_copy(update={"fingerprint": "c" * 64}),
        finding.model_copy(update={"evidence": {"oscillator": ("U9",)}}),
    )
    for changed in changed_findings:
        with pytest.raises(ValueError, match=_MISMATCH):
            validate_crystal_network_findings(
                coverage, (changed,), complete=True, schema_version="43"
            )
    with pytest.raises(ValueError, match=_MISMATCH):
        validate_crystal_network_findings(coverage, (), complete=True, schema_version="43")


def test_schema_42_keeps_crystal_evidence_only_compatibility() -> None:
    coverage = _coverage()
    candidate = crystal_network_candidates(coverage)[0]
    legacy_finding = DesignLintFinding(
        rule_id=candidate.rule_id,
        fingerprint="d" * 64,
        subject="legacy subject",
        message="Legacy report message.",
        evidence=candidate.evidence,
        mode="review",
        disposition="OPEN",
    )

    validate_crystal_network_findings(
        coverage, (legacy_finding,), complete=True, schema_version="42"
    )


def test_schema_43_rejects_duplicate_crystal_source_rows() -> None:
    coverage = _coverage()
    duplicate = coverage.entries[0].model_copy(update={"basis": "Another source basis"})
    duplicated = coverage.model_copy(update={"entries": (coverage.entries[0], duplicate)})

    with pytest.raises(ValueError, match=_MISMATCH):
        validate_crystal_network_findings(duplicated, (), complete=True, schema_version="43")
