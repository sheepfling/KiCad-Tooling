"""Signal-divider findings must retain exact source-bound evidence."""

import pytest

from kicad_tooling.hwrepo.design_lint_finding_models import DesignLintFinding
from kicad_tooling.hwrepo.design_lint_report_models import DesignLintReport
from kicad_tooling.hwrepo.design_lint_signal_divider_evidence import (
    SignalDividerFindingEvidence,
    project_signal_divider_evidence,
)
from kicad_tooling.hwrepo.signal_divider_models import (
    SignalDividerCoverageEntry,
    SignalDividerCoverageReport,
)
from tests.design_lint_finding_support import canonical_finding

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.interface_lint,
    pytest.mark.evidence_lint,
    pytest.mark.design_lint_rule(rule_id="interface.signal_divider_input_range_mismatch"),
]


def test_signal_divider_finding_evidence_must_match_coverage() -> None:
    digest = "a" * 64
    coverage = SignalDividerCoverageReport(
        status="COMPLETE",
        netlist_sha256=digest,
        entries=(
            SignalDividerCoverageEntry(
                id="sensor",
                receiver_reference="U1",
                status="OUT_OF_RANGE",
                source_net="VIN",
                input_net="ADC",
                reference_net="GND",
                source_minimum_v=0,
                source_maximum_v=12,
                target_input_minimum_v=0,
                target_input_maximum_v=3,
                basis="Synthetic divider requirement",
            ),
        ),
    )
    projection = project_signal_divider_evidence(
        SignalDividerFindingEvidence(coverage, coverage.entries[0])
    )
    finding = canonical_finding(
        DesignLintFinding(
            rule_id="interface.signal_divider_input_range_mismatch",
            fingerprint="e" * 64,
            subject="Synthetic divider mismatch",
            message="Review the mapped divider.",
            evidence=projection.evidence,
            mode="review",
            disposition="OPEN",
        )
    )
    report = DesignLintReport(
        status="REVIEW",
        project_id="synthetic",
        netlist_sha256=digest,
        signal_divider_coverage=coverage,
        findings=(finding,),
    )
    assert DesignLintReport.model_validate_json(report.model_dump_json()) == report
    altered = finding.model_copy(update={"evidence": {**finding.evidence, "profile": ("other",)}})
    with pytest.raises(ValueError, match="findings must match source-bound coverage rows"):
        DesignLintReport.model_validate({**report.model_dump(), "findings": (altered,)})
    with pytest.raises(ValueError, match="findings must match source-bound coverage rows"):
        DesignLintReport.model_validate({**report.model_dump(), "findings": ()})
