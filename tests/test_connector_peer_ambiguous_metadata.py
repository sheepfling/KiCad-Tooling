"""Duplicate native metadata cannot establish connector peer identity."""

import pytest

from kicad_tooling.hwrepo.connector_peer_pin_scan import scan_connector_part_id_peer_pins
from tests.connector_part_id_peer_support import connector_netlist

pytestmark = [pytest.mark.design_lint, pytest.mark.connector_lint, pytest.mark.evidence_lint]


@pytest.mark.parametrize("field", ("pin_functions", "pin_electrical_types"))
def test_duplicate_pin_metadata_leaves_peer_group_incomplete(field):
    source = connector_netlist()
    assert scan_connector_part_id_peer_pins(source).eligible_peer_group_count == 1
    mapping = getattr(source, field)
    changed = source.model_copy(update={field: {**mapping, "j1.2": mapping["J1.2"]}})
    scan = scan_connector_part_id_peer_pins(changed)
    assert scan.incomplete_pin_metadata_group_count == 1
    assert not scan.pin_groups
