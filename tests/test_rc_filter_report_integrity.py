"""RC finding evidence must match its retained coverage after report reload."""

import pytest

from kicad_tooling.hwrepo.design_lint_finding_models import DesignLintFinding
from kicad_tooling.hwrepo.design_lint_rc_filter_candidate_evidence import (
    RcFilterFindingEvidence,
    project_rc_filter_evidence,
)
from kicad_tooling.hwrepo.design_lint_report_models import DesignLintReport
from tests.design_lint_evidence_fixtures import rc_filter_coverage
from tests.design_lint_finding_support import canonical_finding

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.evidence_lint,
    pytest.mark.design_lint_rule(rule_id="filter.rc_corner_mismatch"),
]


def test_rc_filter_finding_evidence_must_match_coverage() -> None:
    digest = "a" * 64
    coverage = rc_filter_coverage(digest)
    projection = project_rc_filter_evidence(RcFilterFindingEvidence(coverage, coverage.entries[0]))
    finding = canonical_finding(
        DesignLintFinding(
            rule_id="filter.rc_corner_mismatch",
            fingerprint="e" * 64,
            subject="Synthetic RC mismatch",
            message="Review the mapped filter.",
            evidence=projection.evidence,
            mode="review",
            disposition="OPEN",
        )
    )
    report = DesignLintReport(
        status="REVIEW",
        project_id="synthetic",
        netlist_sha256=digest,
        rc_filter_coverage=coverage,
        findings=(finding,),
    )
    assert DesignLintReport.model_validate_json(report.model_dump_json()) == report
    altered = finding.model_copy(update={"evidence": {**finding.evidence, "profile": ("other",)}})
    with pytest.raises(ValueError, match="findings must match source-bound coverage rows"):
        DesignLintReport.model_validate({**report.model_dump(), "findings": (altered,)})
    with pytest.raises(ValueError, match="findings must match source-bound coverage rows"):
        DesignLintReport.model_validate({**report.model_dump(), "findings": ()})
