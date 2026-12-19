"""Ambiguous native component records cannot establish revision changes."""

import pytest

from kicad_tooling.hwrepo.design_lint import rule_catalog
from kicad_tooling.hwrepo.design_lint_component_identity import (
    capture_component_identities,
    compare_component_identities,
)
from kicad_tooling.hwrepo.design_lint_connectivity_snapshot import capture_connectivity_snapshot
from kicad_tooling.hwrepo.design_lint_connectivity_snapshot_models import (
    DesignLintConnectivitySnapshot,
)
from kicad_tooling.hwrepo.design_lint_reconciliation import reconcile_design_lint_reports
from kicad_tooling.hwrepo.design_lint_report_models import DesignLintReport
from kicad_tooling.hwrepo.models import ComponentContract, NetlistContract

pytestmark = [pytest.mark.design_lint, pytest.mark.evidence_lint]


def _netlist() -> NetlistContract:
    return NetlistContract(
        components={
            "J1": ComponentContract(value="Port", footprint="Connector:Port"),
            "U1": ComponentContract(value="IC", footprint="Package:IC"),
        },
        nets={"DATA": ("J1.1", "U1.1")},
        component_pin_numbers={"J1": ("1",), "U1": ("1",)},
        complete_symbol_inventories=("J1", "U1"),
    )


def _snapshot(source: NetlistContract) -> DesignLintConnectivitySnapshot:
    return capture_connectivity_snapshot(
        "synthetic-board",
        source,
        {"board.kicad_sch": "a" * 64},
        "b" * 64,
        "10.0.5",
        "registry.example/kicad@sha256:" + "c" * 64,
    )


def _report(snapshot: DesignLintConnectivitySnapshot) -> DesignLintReport:
    return DesignLintReport(
        status="PASS",
        project_id="synthetic-board",
        source_hashes=snapshot.source_hashes,
        netlist_sha256=snapshot.netlist_sha256,
        connectivity_snapshot=snapshot,
        rule_catalog=rule_catalog(),
    )


def test_case_insensitive_population_and_symbol_match_native_components() -> None:
    source = _netlist().model_copy(
        update={
            "component_symbols": {"j1": "Synthetic:Port", "u1": "Synthetic:IC"},
            "dnp_components": ("u1",),
        }
    )
    identities = capture_component_identities(source)
    assert identities is not None
    assert identities["U1"].dnp
    assert identities["U1"].symbol == "Synthetic:IC"
    assert (
        compare_component_identities(identities, {k.lower(): v for k, v in identities.items()})
        == ()
    )


@pytest.mark.parametrize(
    "change",
    [
        {"component_symbols": {"U1": "A", "u1": "B"}},
        {"dnp_components": ("U1", "u1")},
        {"dnp_components": ("U9",)},
        {"component_symbols": {"U9": "Synthetic:Unknown"}},
    ],
)
def test_conflicting_or_orphan_records_make_identity_unavailable(change: dict[str, object]) -> None:
    source = _netlist().model_copy(update=change)
    assert capture_component_identities(source) is None
    report = reconcile_design_lint_reports(
        _report(_snapshot(_netlist())), _report(_snapshot(source))
    )
    assert report.component_identity_comparison == "UNAVAILABLE"
    assert report.component_identity_changes == ()


def test_ambiguous_retained_identity_does_not_report_added_component() -> None:
    snapshot = _snapshot(_netlist())
    identities = snapshot.component_identities
    assert identities is not None
    ambiguous = {**identities, "u1": identities["U1"]}
    assert compare_component_identities(ambiguous, identities) == ()
    report = reconcile_design_lint_reports(
        _report(snapshot.model_copy(update={"component_identities": ambiguous})), _report(snapshot)
    )
    assert report.component_identity_comparison == "UNAVAILABLE"
