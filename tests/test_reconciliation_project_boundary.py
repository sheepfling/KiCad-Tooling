"""Cross-project reports must never produce inferred pin changes."""

import pytest

from kicad_tooling.hwrepo.design_lint_reconciliation import reconcile_design_lint_reports
from tests.test_design_lint_connectivity_reconciliation import _netlist, _report, _snapshot

pytestmark = [pytest.mark.design_lint, pytest.mark.evidence_lint]


def test_cross_project_snapshots_do_not_compare_pin_assignments() -> None:
    baseline = _report(_snapshot(_netlist()))
    snapshot = _snapshot(_netlist(split_return=True))
    other = type(snapshot).model_validate(snapshot.model_dump() | {"project_id": "other-board"})
    current = type(baseline).model_validate(
        baseline.model_dump() | {"project_id": "other-board", "connectivity_snapshot": other}
    )

    report = reconcile_design_lint_reports(baseline, current)

    assert report.status == "BLOCKED"
    assert report.connectivity_comparison == "INCOMPATIBLE"
    assert report.pin_metadata_comparison == "INCOMPATIBLE"
    assert report.connectivity_changes == ()
    assert report.pin_metadata_changes == ()
    assert "different project IDs" in (report.issue or "")


@pytest.mark.parametrize("blocked_side", ["baseline", "current"])
def test_blocked_report_does_not_publish_pin_deltas(blocked_side: str) -> None:
    baseline = _report(_snapshot(_netlist()))
    current = _report(_snapshot(_netlist(split_return=True)))
    if blocked_side == "baseline":
        baseline = type(baseline).model_validate(baseline.model_dump() | {"status": "BLOCKED"})
    else:
        current = type(current).model_validate(current.model_dump() | {"status": "BLOCKED"})

    report = reconcile_design_lint_reports(baseline, current)

    assert report.status == "BLOCKED"
    assert report.connectivity_comparison == "UNAVAILABLE"
    assert report.pin_metadata_comparison == "UNAVAILABLE"
    assert report.connectivity_changes == ()
    assert report.pin_metadata_changes == ()


def test_serialized_blocked_report_cannot_claim_finding_transitions() -> None:
    from tests.test_design_lint_reconciliation import _finding

    baseline = _report(_snapshot(_netlist()))
    from tests.test_design_lint_reconciliation import _report as finding_report

    valid = reconcile_design_lint_reports(
        finding_report(findings=(_finding("1" * 64),)), finding_report()
    )
    blocked = reconcile_design_lint_reports(
        baseline, type(baseline).model_validate(baseline.model_dump() | {"status": "BLOCKED"})
    )
    from pydantic import ValidationError

    with pytest.raises(ValidationError, match="cannot classify finding transitions"):
        type(blocked).model_validate(blocked.model_dump() | {"transitions": valid.transitions})


@pytest.mark.parametrize(
    ("updates", "message"),
    [
        ({"connectivity_comparison": "UNAVAILABLE"}, "Unavailable connectivity comparison"),
        ({"pin_metadata_comparison": "INCOMPATIBLE"}, "Unavailable metadata comparison"),
        ({"current_project_id": "other-board"}, "Cross-project reconciliation"),
    ],
)
def test_serialized_report_rejects_contradictory_comparison_evidence(updates, message) -> None:
    from pydantic import ValidationError

    baseline = _report(_snapshot(_netlist()))
    current = _report(_snapshot(_netlist(split_return=True)))
    report = reconcile_design_lint_reports(baseline, current)
    assert report.connectivity_changes
    assert report.pin_metadata_comparison == "PARTIAL"
    if "pin_metadata_comparison" in updates:
        from kicad_tooling.hwrepo.design_lint_connectivity_snapshot_models import (
            DesignLintPinMetadataChange,
            NativePinMetadata,
        )

        change = DesignLintPinMetadataChange(
            pin="J1.9",
            fields_changed=("function",),
            baseline=NativePinMetadata(function="GND"),
            current=NativePinMetadata(function="RETURN"),
        )
        updates = updates | {"pin_metadata_changes": (change,)}
    with pytest.raises(ValidationError, match=message):
        type(report).model_validate(report.model_dump() | updates)
