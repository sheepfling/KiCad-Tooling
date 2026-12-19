"""Review equal-labelled supply inputs on unlike connector identities."""

from collections import Counter, defaultdict
from dataclasses import dataclass
from decimal import Decimal

from .casefold_mapping_lookup import casefolded_unique_index
from .connector_identity import connector_candidate_references, power_function_key
from .native_pin_evidence import reliable_native_pin_assignments
from .netlist_contract_models import NetlistContract
from .power_rails import explicit_voltage_rail_value


@dataclass(frozen=True, slots=True)
class CrossConnectorVoltageInputs:
    voltage: Decimal
    contacts: tuple[tuple[str, str, str], ...]


def cross_connector_voltage_inputs(
    observed: NetlistContract, declared_references: tuple[str, ...] = ()
) -> tuple[CrossConnectorVoltageInputs, ...]:
    """Find unlike fitted connectors with equal voltage labels on distinct nets."""
    connectors = {
        ref.casefold() for ref in connector_candidate_references(observed, declared_references)
    }
    dnp = {ref.casefold() for ref in observed.dnp_components}
    complete = {ref.casefold() for ref in observed.complete_symbol_inventories}
    components = casefolded_unique_index(observed.components)
    symbols = casefolded_unique_index(observed.component_symbols)
    functions = casefolded_unique_index(observed.pin_functions)
    types = casefolded_unique_index(observed.pin_electrical_types)
    assignments = reliable_native_pin_assignments(observed, exact_net_names=True)
    groups: dict[Decimal, list[tuple[str, str, tuple[str, str]]]] = defaultdict(list)
    for pin, function in sorted(observed.pin_functions.items()):
        ref, separator, _ = pin.rpartition(".")
        key = ref.casefold()
        component = components.get(key)
        symbol = symbols.get(key)
        net = assignments.get(pin.casefold())
        if (
            not separator
            or key not in connectors
            or key in dnp
            or key not in complete
            or component is None
            or not component.value.strip()
            or not component.footprint.strip()
            or not symbol
            or functions.get(pin.casefold()) != function
            or types.get(pin.casefold(), "").casefold() not in {"power_in", "passive"}
            or power_function_key(function) is None
            or net is None
        ):
            continue
        voltage = explicit_voltage_rail_value(net)
        if voltage is None or voltage <= 0:
            continue
        identity = (component.value.strip().casefold(), component.footprint.strip().casefold())
        groups[voltage].append((pin, net, identity))

    results: list[CrossConnectorVoltageInputs] = []
    for voltage, contacts in sorted(groups.items()):
        identities = Counter(identity for _, _, identity in contacts)
        nets = Counter(net for _, net, _ in contacts)
        both = Counter((identity, net) for _, net, identity in contacts)
        participating = [
            (pin, net, symbols[pin.rpartition(".")[0].casefold()])
            for pin, net, identity in contacts
            if len(contacts) - identities[identity] - nets[net] + both[identity, net] > 0
        ]
        if participating:
            results.append(CrossConnectorVoltageInputs(voltage, tuple(sorted(participating))))
    return tuple(results)
