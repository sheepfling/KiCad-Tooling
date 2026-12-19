"""Review conventional diodes forward-oriented across named voltage rails."""

from dataclasses import dataclass
from decimal import Decimal

from .casefold_mapping_lookup import casefolded_unique_index
from .component_diode_symbols import diode_terminal_numbers
from .native_pin_evidence import reliable_native_pin_assignments
from .netlist_contract_models import NetlistContract
from .power_rails import explicit_ground_or_voltage_value


@dataclass(frozen=True, slots=True)
class DiodeForwardRailBridge:
    reference: str
    symbol: str
    anode: str
    cathode: str
    anode_net: str
    cathode_net: str
    anode_voltage: Decimal
    cathode_voltage: Decimal


def diode_forward_rail_bridges(observed: NetlistContract) -> tuple[DiodeForwardRailBridge, ...]:
    """Find supported diodes with a higher labelled anode potential than cathode."""
    symbols = casefolded_unique_index(observed.component_symbols)
    inventories = casefolded_unique_index(observed.component_pin_numbers)
    fitted = {ref.casefold() for ref in observed.components}
    dnp = {ref.casefold() for ref in observed.dnp_components}
    assignments = reliable_native_pin_assignments(observed)
    findings: list[DiodeForwardRailBridge] = []
    for reference, symbol in sorted(observed.component_symbols.items()):
        key = reference.casefold()
        if key not in fitted or key in dnp or symbols.get(key) != symbol:
            continue
        roles = diode_terminal_numbers(
            reference, symbol, inventories.get(key, ()), observed.pin_functions
        )
        if roles is None:
            continue
        anode, cathode = f"{reference}.{roles.anode}", f"{reference}.{roles.cathode}"
        a_net, c_net = assignments.get(anode.casefold()), assignments.get(cathode.casefold())
        if a_net is None or c_net is None or a_net == c_net:
            continue
        a, c = explicit_ground_or_voltage_value(a_net), explicit_ground_or_voltage_value(c_net)
        if a is None or c is None or a <= c:
            continue
        findings.append(
            DiodeForwardRailBridge(reference, symbol, anode, cathode, a_net, c_net, a, c)
        )
    return tuple(findings)
