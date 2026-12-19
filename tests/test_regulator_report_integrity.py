"""Regulator findings must retain the exact source-bound coverage evidence."""

import pytest

from kicad_tooling.hwrepo.design_lint_finding_models import DesignLintFinding
from kicad_tooling.hwrepo.design_lint_regulator_candidate_evidence import (
    RegulatorFeedbackFindingEvidence,
    project_regulator_feedback_evidence,
)
from kicad_tooling.hwrepo.design_lint_report_models import DesignLintReport
from tests.design_lint_evidence_fixtures import regulator_coverage
from tests.design_lint_finding_support import canonical_finding

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.power_lint,
    pytest.mark.evidence_lint,
    pytest.mark.design_lint_rule(rule_id="power.regulator_feedback_mismatch"),
]


def test_regulator_finding_evidence_must_match_coverage() -> None:
    digest = "a" * 64
    coverage = regulator_coverage(digest)
    projection = project_regulator_feedback_evidence(
        RegulatorFeedbackFindingEvidence(coverage, coverage.entries[0])
    )
    finding = canonical_finding(
        DesignLintFinding(
            rule_id="power.regulator_feedback_mismatch",
            fingerprint="e" * 64,
            subject="Synthetic regulator mismatch",
            message="Review the mapped regulator.",
            evidence=projection.evidence,
            mode="review",
            disposition="OPEN",
        )
    )
    report = DesignLintReport(
        status="REVIEW",
        project_id="synthetic",
        netlist_sha256=digest,
        regulator_feedback_coverage=coverage,
        findings=(finding,),
    )
    assert DesignLintReport.model_validate_json(report.model_dump_json()) == report
    altered = finding.model_copy(update={"evidence": {**finding.evidence, "profile": ("other",)}})
    with pytest.raises(ValueError, match="findings must match source-bound coverage rows"):
        DesignLintReport.model_validate({**report.model_dump(), "findings": (altered,)})
    with pytest.raises(ValueError, match="findings must match source-bound coverage rows"):
        DesignLintReport.model_validate({**report.model_dump(), "findings": ()})
