"""Synthetic native inventory for IC decoupling coverage tests."""

from kicad_tooling.hwrepo.netlist_contract_models import NetlistContract
from tests.design_lint_fixtures.ic_decoupling import ic_decoupling_netlist


def ic_decoupling_supply_netlist(function: str = "VDDIO") -> NetlistContract:
    observed = ic_decoupling_netlist(("100nF",))
    return observed.model_copy(
        update={
            "pin_functions": {**observed.pin_functions, "U1.2": function},
            "pin_electrical_types": {**observed.pin_electrical_types, "U1.2": "power_in"},
        }
    )
