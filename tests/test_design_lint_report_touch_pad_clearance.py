"""Reconcile touch-pad report findings with exact retained source rows."""

from __future__ import annotations

import pytest

from kicad_tooling.hwrepo.design_lint_finding_identity import candidate_fingerprint
from kicad_tooling.hwrepo.design_lint_finding_models import DesignLintFinding
from kicad_tooling.hwrepo.design_lint_pcb_touch_pad_clearance_candidate_evidence import (
    touch_pad_clearance_violations,
)
from kicad_tooling.hwrepo.design_lint_report_touch_pad_clearance_validation import (
    TouchPadClearanceReportValidationInput,
    validate_touch_pad_clearance_findings,
)
from kicad_tooling.hwrepo.design_lint_types import Candidate
from kicad_tooling.hwrepo.pcb_touch_pad_clearance import touch_pad_clearance_entries
from kicad_tooling.hwrepo.pcb_touch_pad_clearance_models import (
    PcbTouchPadClearanceCoverageReport,
)
from tests.pcb_touch_pad_clearance_support import (
    clearance_map,
    coverage_report,
    netlist,
    snapshot,
)

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.pcb_lint,
    pytest.mark.evidence_lint,
]


def _findings(coverage: PcbTouchPadClearanceCoverageReport) -> tuple[DesignLintFinding, ...]:
    return tuple(_finding(candidate) for candidate in touch_pad_clearance_violations(coverage))


def _finding(candidate: Candidate) -> DesignLintFinding:
    """Adapt one canonical candidate into the report's visible finding shape."""
    return DesignLintFinding(
        rule_id=candidate.rule_id,
        fingerprint=candidate_fingerprint(candidate),
        subject=candidate.subject,
        message=candidate.message,
        evidence=candidate.evidence,
        mode="review",
        disposition="OPEN",
    )


def _validate(
    coverage: PcbTouchPadClearanceCoverageReport,
    findings: tuple[DesignLintFinding, ...] | None = None,
    *,
    complete: bool = True,
) -> None:
    validate_touch_pad_clearance_findings(
        TouchPadClearanceReportValidationInput(
            coverage=coverage,
            findings=_findings(coverage) if findings is None else findings,
            complete=complete,
        )
    )


def _measured_coverage(*, distance_nm: int) -> PcbTouchPadClearanceCoverageReport:
    authored = clearance_map()
    (entry,) = touch_pad_clearance_entries(authored, snapshot(distance_nm=distance_nm), netlist())
    return coverage_report(authored=authored, entry=entry)


def test_complete_violation_rebuilds_exact_finding_projection() -> None:
    coverage = _measured_coverage(distance_nm=450_000)

    _validate(coverage)


@pytest.mark.parametrize("field", ("fingerprint", "subject", "message", "evidence"))
def test_same_count_with_altered_finding_is_rejected(field: str) -> None:
    coverage = _measured_coverage(distance_nm=450_000)
    (finding,) = _findings(coverage)
    changes = {
        "fingerprint": "0" * 64,
        "subject": "unrelated pad and net",
        "message": "This finding no longer describes the source row.",
        "evidence": {"pad": ("J9.9",)},
    }
    altered = finding.model_copy(update={field: changes[field]})

    with pytest.raises(ValueError, match="Touch-pad clearance findings must match"):
        _validate(coverage, (altered,))


def test_incomplete_entry_rebuilds_its_evidence_gap_finding() -> None:
    authored = clearance_map()
    (entry,) = touch_pad_clearance_entries(
        authored,
        snapshot(status="PAD_MISSING", board_pad_net=None),
        netlist(),
    )
    coverage = coverage_report(authored=authored, entry=entry)

    _validate(coverage)


def test_blocked_report_rebuilds_its_blocked_finding() -> None:
    complete = _measured_coverage(distance_nm=500_000)
    payload = complete.model_dump(mode="python")
    payload.update(status="BLOCKED", issue="Synthetic map identity is unavailable")
    coverage = PcbTouchPadClearanceCoverageReport.model_validate(payload)

    _validate(coverage)


def test_at_minimum_clearance_has_no_candidate_finding() -> None:
    coverage = _measured_coverage(distance_nm=500_000)

    assert touch_pad_clearance_violations(coverage) == ()
    _validate(coverage)


def test_incomplete_finding_collection_remains_unreconciled() -> None:
    coverage = _measured_coverage(distance_nm=450_000)

    _validate(coverage, (), complete=False)
