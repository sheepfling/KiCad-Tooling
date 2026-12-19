"""Partial inventories must not turn absent peers into confirmed rewiring."""

import pytest

from kicad_tooling.hwrepo.design_lint_connectivity_snapshot import compare_connectivity_snapshots
from kicad_tooling.hwrepo.design_lint_connectivity_snapshot_models import (
    DesignLintConnectivitySnapshot,
    NetlistPinConnectivityState,
)
from kicad_tooling.hwrepo.design_lint_reconciliation import reconcile_design_lint_reports
from kicad_tooling.hwrepo.design_lint_report_models import DesignLintReport

pytestmark = [pytest.mark.design_lint, pytest.mark.evidence_lint]


def _snapshot(states: dict[str, NetlistPinConnectivityState], *, partial: bool = False):
    return DesignLintConnectivitySnapshot(
        project_id="synthetic",
        source_hashes={"board.kicad_sch": "a" * 64},
        netlist_sha256="b" * 64,
        kicad_version="10.0.5",
        toolchain_image="synthetic",
        coverage="PARTIAL" if partial else "COMPLETE",
        pin_states=states,
        issue="Incomplete inventory" if partial else None,
    )


def _state(net: str, *peers: str) -> NetlistPinConnectivityState:
    return NetlistPinConnectivityState(net=net, peers=peers)


def test_missing_peer_in_partial_inventory_is_not_a_rewire() -> None:
    complete = _snapshot(
        {
            "J1.1": _state("GND", "J2.1", "J3.1"),
            "J2.1": _state("GND", "J1.1", "J3.1"),
            "J3.1": _state("GND", "J1.1", "J2.1"),
        }
    )
    partial = _snapshot(
        {
            "J1.1": _state("GND", "J2.1"),
            "J2.1": _state("GND", "J1.1"),
        },
        partial=True,
    )
    assert compare_connectivity_snapshots(complete, partial) == ()
    assert compare_connectivity_snapshots(partial, complete) == ()


def test_known_net_change_remains_visible_with_partial_inventory() -> None:
    complete = _snapshot(
        {
            "J1.1": _state("GND", "J2.1"),
            "J2.1": _state("GND", "J1.1"),
        }
    )
    partial = _snapshot({"J1.1": _state("RETURN"), "J2.1": _state("GND")}, partial=True)
    changes = compare_connectivity_snapshots(complete, partial)
    assert tuple(item.pin for item in changes) == ("J1.1", "J2.1")


def test_partial_unassigned_pin_does_not_prove_disconnect() -> None:
    complete = _snapshot({"J1.1": _state("GND")})
    partial = _snapshot({"J1.1": NetlistPinConnectivityState()}, partial=True)
    assert compare_connectivity_snapshots(complete, partial) == ()
    assert compare_connectivity_snapshots(partial, complete) == ()


def test_unknown_partial_peer_does_not_rewire_its_known_neighbor() -> None:
    complete = _snapshot(
        {
            "J1.1": _state("GND", "J2.1"),
            "J2.1": _state("GND", "J1.1"),
        }
    )
    partial = _snapshot(
        {
            "J1.1": _state("GND"),
            "J2.1": NetlistPinConnectivityState(),
        },
        partial=True,
    )
    assert compare_connectivity_snapshots(complete, partial) == ()
    assert compare_connectivity_snapshots(partial, complete) == ()


def test_open_evidence_upgrade_does_not_report_a_rewire() -> None:
    legacy = _snapshot({"J1.1": NetlistPinConnectivityState()}, partial=True)
    current = _snapshot({"J1.1": NetlistPinConnectivityState(explicitly_open=True)}, partial=True)
    assert compare_connectivity_snapshots(legacy, current) == ()
    assert compare_connectivity_snapshots(current, legacy) == ()


def test_explicit_open_is_retained_in_saved_snapshot() -> None:
    snapshot = _snapshot({"J1.1": NetlistPinConnectivityState(explicitly_open=True)}, partial=True)
    restored = DesignLintConnectivitySnapshot.model_validate_json(snapshot.model_dump_json())
    assert restored.pin_states["J1.1"].explicitly_open
    connected = _snapshot({"J1.1": _state("GND")}, partial=True)
    assert tuple(item.pin for item in compare_connectivity_snapshots(restored, connected)) == (
        "J1.1",
    )


def test_assigned_pin_cannot_claim_explicit_open_evidence() -> None:
    with pytest.raises(ValueError, match="explicitly open"):
        NetlistPinConnectivityState(net="GND", explicitly_open=True)


def test_complete_snapshot_requires_known_pin_states() -> None:
    partial = _snapshot({"J1.1": NetlistPinConnectivityState()}, partial=True)
    data = partial.model_dump()
    data.update(coverage="COMPLETE", issue=None)
    with pytest.raises(ValueError, match="assigned or explicitly open"):
        DesignLintConnectivitySnapshot.model_validate(data)
    data["pin_states"] = {"J1.1": {"explicitly_open": True}}
    assert DesignLintConnectivitySnapshot.model_validate(data).coverage == "COMPLETE"


def test_legacy_complete_snapshot_can_still_be_loaded() -> None:
    partial = _snapshot({"J1.1": NetlistPinConnectivityState()}, partial=True)
    data = partial.model_dump()
    data.update(schema_version="3", coverage="COMPLETE", issue=None)
    legacy = DesignLintConnectivitySnapshot.model_validate(data)
    assert legacy.schema_version == "3"
    report = DesignLintReport(
        status="PASS",
        project_id=legacy.project_id,
        source_hashes=legacy.source_hashes,
        netlist_sha256=legacy.netlist_sha256,
        connectivity_snapshot=legacy,
    )
    assert reconcile_design_lint_reports(report, report).connectivity_comparison == "PARTIAL"
