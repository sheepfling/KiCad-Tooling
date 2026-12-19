"""Crystal findings must retain the exact source-bound coverage evidence."""

import pytest

from kicad_tooling.hwrepo.design_lint_crystal_candidate_evidence import (
    CrystalNetworkFindingEvidence,
    project_crystal_network_evidence,
)
from kicad_tooling.hwrepo.design_lint_finding_models import DesignLintFinding
from kicad_tooling.hwrepo.design_lint_report_models import DesignLintReport
from tests.design_lint_evidence_fixtures import crystal_coverage
from tests.design_lint_finding_support import canonical_finding

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.evidence_lint,
    pytest.mark.design_lint_rule(rule_id="oscillator.crystal_load_network_mismatch"),
]


def test_crystal_finding_evidence_must_match_coverage() -> None:
    digest = "a" * 64
    coverage = crystal_coverage(digest)
    projection = project_crystal_network_evidence(
        CrystalNetworkFindingEvidence(coverage, coverage.entries[0])
    )
    finding = canonical_finding(
        DesignLintFinding(
            rule_id="oscillator.crystal_load_network_mismatch",
            fingerprint="e" * 64,
            subject="Synthetic crystal mismatch",
            message="Review the mapped crystal.",
            evidence=projection.evidence,
            mode="review",
            disposition="OPEN",
        )
    )
    report = DesignLintReport(
        status="REVIEW",
        project_id="synthetic",
        netlist_sha256=digest,
        crystal_network_coverage=coverage,
        findings=(finding,),
    )
    assert DesignLintReport.model_validate_json(report.model_dump_json()) == report
    altered = finding.model_copy(update={"evidence": {**finding.evidence, "profile": ("other",)}})
    with pytest.raises(ValueError, match="findings must match source-bound coverage rows"):
        DesignLintReport.model_validate({**report.model_dump(), "findings": (altered,)})
    with pytest.raises(ValueError, match="findings must match source-bound coverage rows"):
        DesignLintReport.model_validate({**report.model_dump(), "findings": ()})
