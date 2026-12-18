"""Native pin inventories alone cannot establish open connectivity."""

import pytest

from kicad_tooling.hwrepo.design_lint_connectivity_snapshot import capture_connectivity_snapshot
from kicad_tooling.hwrepo.models import ComponentContract, NetlistContract

pytestmark = [pytest.mark.design_lint, pytest.mark.evidence_lint]


def _capture(explicit_open: bool):
    observed = NetlistContract(
        components={"J1": ComponentContract(value="Synthetic", footprint="Synthetic:Header")},
        component_pin_numbers={"J1": ("1", "2")},
        complete_symbol_inventories=("J1",),
        nets={"GND": ("J1.1",)},
        unconnected_nets={"unconnected": ("J1.2",)} if explicit_open else {},
    )
    return capture_connectivity_snapshot(
        project_id="synthetic",
        observed=observed,
        source_hashes={"board.kicad_sch": "a" * 64},
        netlist_sha256="b" * 64,
        kicad_version="10.0.5",
        toolchain_image="synthetic",
    )


def test_absent_assignment_is_unknown() -> None:
    snapshot = _capture(False)
    assert snapshot.coverage == "PARTIAL"
    assert "J1.2" not in snapshot.pin_states
    assert "assignments are missing" in (snapshot.issue or "")


def test_explicit_open_is_observed() -> None:
    snapshot = _capture(True)
    assert snapshot.coverage == "COMPLETE"
    assert snapshot.pin_states["J1.2"].net is None


def test_unconfirmed_symbol_inventory_remains_partial() -> None:
    observed = NetlistContract(
        components={"J1": ComponentContract(value="Synthetic", footprint="Synthetic:Header")},
        component_pin_numbers={"J1": ("1",)},
        nets={"GND": ("J1.1",)},
    )
    snapshot = capture_connectivity_snapshot(
        project_id="synthetic",
        observed=observed,
        source_hashes={"board.kicad_sch": "a" * 64},
        netlist_sha256="b" * 64,
        kicad_version="10.0.5",
        toolchain_image="synthetic",
    )
    assert snapshot.coverage == "PARTIAL"
    assert "completeness" in (snapshot.issue or "")
    assert snapshot.pin_states["J1.1"].net == "GND"


@pytest.mark.parametrize(
    "changes",
    [
        {"nets": {"GND": ("J1.1", "J1.1")}},
        {"nets": {"GND": ("J1.1",), "OTHER": ("j1.1",)}},
        {"component_pin_numbers": {"J1": ("1", "A", "a")}},
    ],
)
def test_ambiguous_native_pin_evidence_cannot_be_complete(changes: dict) -> None:
    observed = NetlistContract(
        components={"J1": ComponentContract(value="Synthetic", footprint="Synthetic:Header")},
        component_pin_numbers={"J1": ("1",)},
        complete_symbol_inventories=("J1",),
        nets={"GND": ("J1.1",)},
    )
    observed = observed.model_copy(update=changes)
    snapshot = capture_connectivity_snapshot(
        project_id="synthetic",
        observed=observed,
        source_hashes={"board.kicad_sch": "a" * 64},
        netlist_sha256="b" * 64,
        kicad_version="10.0.5",
        toolchain_image="synthetic",
    )
    assert snapshot.coverage == "PARTIAL"
    assert snapshot.pin_states == {}
    assert "ambiguously" in (snapshot.issue or "")
