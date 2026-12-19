"""Ambiguous native inventories cannot establish a voltage-named supply."""

import pytest

from kicad_tooling.hwrepo.digital_peer_voltage_analysis import (
    endpoint_matches_native,
    pin_assignment_index,
    unambiguous_voltage_named_supply,
)
from tests.design_lint_fixtures import spi_peer_voltage_netlist
from tests.test_digital_peer_voltages import observed, requirement

pytestmark = [pytest.mark.design_lint, pytest.mark.interface_lint, pytest.mark.evidence_lint]


@pytest.mark.parametrize(
    "fault", ("duplicate-number", "duplicate-reference", "open-return", "incomplete")
)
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
    elif fault == "incomplete":
        source = source.model_copy(update={"complete_symbol_inventories": ()})
    else:
        source = source.model_copy(update={"unconnected_nets": {"open": ("U1.9",)}})
    assert unambiguous_voltage_named_supply("U1", source, pin_assignment_index(source)) is None


@pytest.mark.parametrize("field", ("components", "component_symbols"))
def test_ambiguous_reference_cannot_suppress_peer_review(field):
    source = observed()
    endpoint = requirement().links[0].driver
    assert endpoint_matches_native(endpoint, source, pin_assignment_index(source))
    mapping = getattr(source, field)
    ambiguous = source.model_copy(update={field: {**mapping, "u1": mapping["U1"]}})
    assert not endpoint_matches_native(endpoint, ambiguous, pin_assignment_index(ambiguous))


def test_positive_voltage_label_cannot_be_discarded_as_return_by_pin_function() -> None:
    source = spi_peer_voltage_netlist()
    contradictory = source.model_copy(
        update={"pin_functions": {**source.pin_functions, "U1.8": "GND"}}
    )
    assert unambiguous_voltage_named_supply("U1", source, pin_assignment_index(source))
    assert (
        unambiguous_voltage_named_supply("U1", contradictory, pin_assignment_index(contradictory))
        is None
    )
