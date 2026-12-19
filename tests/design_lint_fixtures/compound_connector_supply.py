"""Synthetic native connector supply-role evidence."""

from kicad_tooling.hwrepo.netlist_contract_models import NetlistContract
from tests.design_lint_fixtures.power_pin_net_roles import positive_supply_on_return_netlist


def compound_connector_supply() -> NetlistContract:
    source = positive_supply_on_return_netlist()
    return source.model_copy(
        update={
            "components": {"J1": source.components["U1"]},
            "component_symbols": {"J1": "Lint:Port"},
            "component_pin_numbers": {"J1": ("1", "2")},
            "complete_symbol_inventories": ("J1",),
            "pin_functions": {"J1.1": "USB_VBUS", "J1.2": "GND"},
            "pin_electrical_types": {"J1.1": "passive", "J1.2": "passive"},
            "nets": {"GND": ("J1.1", "J1.2")},
        }
    )
