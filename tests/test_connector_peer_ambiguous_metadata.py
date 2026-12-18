"""Duplicate native metadata cannot establish connector peer identity."""

import pytest

from kicad_tooling.hwrepo.connector_peer_pin_scan import scan_connector_part_id_peer_pins
from tests.connector_part_id_peer_support import connector_netlist

pytestmark = [pytest.mark.design_lint, pytest.mark.connector_lint, pytest.mark.evidence_lint]


@pytest.mark.parametrize("field", ("pin_functions", "pin_electrical_types"))
def test_duplicate_pin_metadata_leaves_peer_group_incomplete(field: str) -> None:
    source = connector_netlist()
    assert scan_connector_part_id_peer_pins(source).eligible_peer_group_count == 1
    if field == "pin_functions":
        mapping = source.pin_functions
    else:
        mapping = source.pin_electrical_types
    changed = source.model_copy(update={field: {**mapping, "j1.2": mapping["J1.2"]}})
    scan = scan_connector_part_id_peer_pins(changed)
    assert scan.incomplete_pin_metadata_group_count == 1
    assert not scan.pin_groups


@pytest.mark.parametrize("conflict", ("open", "pin_spelling"))
def test_conflicting_native_assignment_withholds_peer_group(conflict: str) -> None:
    source = connector_netlist()
    if conflict == "open":
        changed = source.model_copy(update={"unconnected_nets": {"open": ("J1.1",)}})
    else:
        changed = source.model_copy(update={"unconnected_nets": {"open": ("j2.2",)}})
    scan = scan_connector_part_id_peer_pins(changed)
    assert scan.incomplete_pin_metadata_group_count == 1
    assert not scan.pin_groups


@pytest.mark.parametrize("field", ("components", "symbols"))
def test_conflicting_reference_identity_withholds_alias_group(field: str) -> None:
    source = connector_netlist()
    if field == "components":
        changed = source.model_copy(
            update={"components": {**source.components, "j2": source.components["J2"]}}
        )
    else:
        changed = source.model_copy(
            update={"component_symbols": {**source.component_symbols, "j2": "Synthetic:Other"}}
        )
    scan = scan_connector_part_id_peer_pins(changed)
    assert scan.incomplete_component_identity_group_count == 1
    assert not scan.pin_groups
