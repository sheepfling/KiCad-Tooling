"""Ambiguous native inventories cannot establish a voltage-named supply."""

import pytest

from kicad_tooling.hwrepo.digital_peer_voltage_analysis import (
    pin_assignment_index,
    unambiguous_voltage_named_supply,
)
from tests.design_lint_fixtures import spi_peer_voltage_netlist

pytestmark = [pytest.mark.design_lint, pytest.mark.interface_lint, pytest.mark.evidence_lint]


@pytest.mark.parametrize("fault", ("duplicate-number", "duplicate-reference", "open-return"))
def test_supply_requires_unique_complete_native_inventory(fault):
    source = spi_peer_voltage_netlist()
    assert unambiguous_voltage_named_supply("U1", source, pin_assignment_index(source))
    if fault == "duplicate-number":
        source = source.model_copy(
            update={
                "component_pin_numbers": {
                    **source.component_pin_numbers,
                    "U1": ("1", "2", "8", "8"),
                }
            }
        )
    elif fault == "duplicate-reference":
        source = source.model_copy(
            update={
                "component_pin_numbers": {
                    **source.component_pin_numbers,
                    "u1": ("1", "2", "8", "9"),
                }
            }
        )
    else:
        source = source.model_copy(update={"unconnected_nets": {"open": ("U1.9",)}})
    assert unambiguous_voltage_named_supply("U1", source, pin_assignment_index(source)) is None
