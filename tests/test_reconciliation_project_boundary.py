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
