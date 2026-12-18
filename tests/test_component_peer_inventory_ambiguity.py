"""Peer comparisons require an unambiguous inventory for every instance."""

import pytest

from kicad_tooling.hwrepo.component_power_input_peer_scan import (
    scan_component_peer_power_input_open_assignments,
)
from tests.component_peer_power_input_support import named_peer_power_input_netlist

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.power_lint,
    pytest.mark.evidence_lint,
]


@pytest.mark.parametrize("reference", ("U1", "U2"))
@pytest.mark.parametrize("duplicate", ("2A", "2a"))
def test_duplicate_pin_in_any_peer_withholds_comparison(reference: str, duplicate: str) -> None:
    source = named_peer_power_input_netlist(assignments=("RAIL", None))
    inventory: dict[str, tuple[str, ...]] = {
        key: ("1", "2A") for key in source.component_pin_numbers
    }
    inventory[reference] = ("1", "2A", duplicate)
    source = source.model_copy(update={"component_pin_numbers": inventory})
    scan = scan_component_peer_power_input_open_assignments(source)
    assert not scan.outliers
    assert scan.incomplete_pin_inventory_group_count == 1


@pytest.mark.parametrize("reverse", (False, True))
def test_conflicting_reference_spellings_withhold_comparison(reverse: bool) -> None:
    source = named_peer_power_input_netlist(assignments=("RAIL", None))
    entries = [("U1", ("1", "2")), ("U2", ("1", "2")), ("u2", ("1", "2"))]
    inventory = dict(reversed(entries) if reverse else entries)
    source = source.model_copy(update={"component_pin_numbers": inventory})
    scan = scan_component_peer_power_input_open_assignments(source)
    assert not scan.outliers
    assert scan.incomplete_pin_inventory_group_count == 1


def test_unique_complete_inventory_preserves_open_review() -> None:
    source = named_peer_power_input_netlist(assignments=("RAIL", None))
    scan = scan_component_peer_power_input_open_assignments(source)
    assert len(scan.outliers) == 1
    assert scan.complete_pin_inventory_group_count == 1


@pytest.mark.parametrize("field", ("components", "component_symbols"))
def test_ambiguous_peer_identity_withholds_comparison(field: str) -> None:
    source = named_peer_power_input_netlist(assignments=("RAIL", None))
    if field == "components":
        components = {**source.components, "u2": source.components["U2"]}
        source = source.model_copy(update={"components": components})
    else:
        symbols = {**source.component_symbols, "u2": source.component_symbols["U2"]}
        source = source.model_copy(update={"component_symbols": symbols})
    scan = scan_component_peer_power_input_open_assignments(source)
    assert not scan.outliers
    assert scan.incomplete_pin_inventory_group_count >= 1
