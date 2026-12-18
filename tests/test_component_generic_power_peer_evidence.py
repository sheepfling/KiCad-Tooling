"""Generic power-peer divergence requires consistent native evidence."""

import pytest

from kicad_tooling.hwrepo.component_power_input_peer_scan import (
    scan_component_peer_power_input_assignments,
)
from tests.component_peer_power_input_support import generic_peer_power_input_netlist

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.power_lint,
    pytest.mark.evidence_lint,
]


@pytest.mark.parametrize("conflict", ("open", "pin_spelling", "inventory", "component"))
def test_conflicting_evidence_withholds_divergence(conflict: str) -> None:
    source = generic_peer_power_input_netlist(assignments=("RAIL_A", "RAIL_B"))
    if conflict == "open":
        source = source.model_copy(update={"unconnected_nets": {"open": ("U2.1",)}})
    elif conflict == "pin_spelling":
        source = source.model_copy(update={"pin_functions": {**source.pin_functions, "u2.1": "1"}})
    elif conflict == "inventory":
        source = source.model_copy(
            update={"component_pin_numbers": {**source.component_pin_numbers, "u2": ("1", "2")}}
        )
    else:
        source = source.model_copy(
            update={"components": {**source.components, "u2": source.components["U2"]}}
        )
    scan = scan_component_peer_power_input_assignments(source)
    assert not scan.outliers
    if conflict in ("open", "pin_spelling"):
        assert scan.ambiguous_assignment_pin_group_count == 1
    else:
        assert scan.incomplete_pin_inventory_group_count == 1


def test_consistent_divergence_remains_reviewable() -> None:
    source = generic_peer_power_input_netlist(assignments=("RAIL_A", "RAIL_B"))
    assert len(scan_component_peer_power_input_assignments(source).outliers) == 1
