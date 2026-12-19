"""Revision review retains component changes even when copper is unchanged."""

import pytest

from kicad_tooling.hwrepo.design_lint_component_identity import compare_component_identities
from kicad_tooling.hwrepo.design_lint_reconciliation import reconcile_design_lint_reports
from kicad_tooling.hwrepo.design_lint_reconciliation_text import reconciliation_text
from tests.test_design_lint_connectivity_reconciliation import _netlist, _report, _snapshot

pytestmark = [pytest.mark.design_lint, pytest.mark.evidence_lint]


@pytest.mark.parametrize("reverse", (False, True))
def test_component_identity_changes_without_connectivity_changes(reverse: bool) -> None:
    source = _netlist().model_copy(
        update={"component_symbols": {"J1": "Synthetic:Port", "U1": "Synthetic:IC"}}
    )
    component = source.components["U1"].model_copy(
        update={"value": "Replacement", "footprint": "Package:Other", "part_id": "PART-2"}
    )
    changed = source.model_copy(
        update={
            "components": {**source.components, "U1": component},
            "component_symbols": {**source.component_symbols, "U1": "Synthetic:Other"},
            "dnp_components": ("U1",),
        }
    )
    snapshots = (_snapshot(source), _snapshot(changed, source_hash="d" * 64))
    if reverse:
        snapshots = snapshots[::-1]
    report = reconcile_design_lint_reports(*(_report(item) for item in snapshots))
    assert report.component_identity_comparison == "COMPLETE"
    assert report.connectivity_changes == ()
    assert len(report.component_identity_changes) == 1
    change = report.component_identity_changes[0]
    assert change.reference == "U1"
    assert change.fields_changed == ("value", "footprint", "part_id", "symbol", "dnp")
    assert "IDENTITY_CHANGED U1" in reconciliation_text(report)


def test_legacy_component_inventory_is_unavailable() -> None:
    snapshot = _snapshot(_netlist())
    legacy = snapshot.model_copy(update={"component_identities": None})
    report = reconcile_design_lint_reports(_report(legacy), _report(snapshot))
    assert report.component_identity_comparison == "UNAVAILABLE"
    assert report.component_identity_changes == ()
    assert any(
        "Component identity comparison unavailable" in item for item in report.context_changes
    )


def test_missing_symbol_is_partial_and_cannot_prove_symbol_change() -> None:
    source = _netlist().model_copy(update={"component_symbols": {"J1": "Synthetic:Port"}})
    changed = source.model_copy(
        update={"component_symbols": {"J1": "Synthetic:Port", "U1": "Synthetic:IC"}}
    )
    report = reconcile_design_lint_reports(_report(_snapshot(source)), _report(_snapshot(changed)))
    assert report.component_identity_comparison == "PARTIAL"
    assert report.component_identity_changes == ()


def test_component_addition_and_removal_retain_native_identity() -> None:
    snapshot = _snapshot(_netlist())
    identities = snapshot.component_identities
    assert identities is not None
    reduced = {"J1": identities["J1"]}
    added = compare_component_identities(reduced, identities)
    removed = compare_component_identities(identities, reduced)
    assert [(item.kind, item.reference) for item in added] == [("COMPONENT_ADDED", "U1")]
    assert [(item.kind, item.reference) for item in removed] == [("COMPONENT_REMOVED", "U1")]
