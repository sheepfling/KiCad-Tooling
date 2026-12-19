"""Find distinct explicit native supply labels on an opaque shared net."""

from collections import defaultdict
from dataclasses import dataclass
from decimal import Decimal

from .casefold_mapping_lookup import casefolded_unique_index
from .connector_voltage_labels import connector_voltage_label_values
from .native_pin_evidence import reliable_native_pin_assignments
from .netlist_contract_models import NetlistContract
from .power_rails import explicit_ground_or_voltage_value


@dataclass(frozen=True, slots=True)
class SharedSupplyVoltageLabels:
    net: str
    contacts: tuple[tuple[str, str, Decimal], ...]


def shared_supply_voltage_labels(
    observed: NetlistContract,
) -> tuple[SharedSupplyVoltageLabels, ...]:
    """Review differing named supply voltages where the net label provides no voltage."""
    assignments = reliable_native_pin_assignments(observed, exact_net_names=True)
    functions = casefolded_unique_index(
        {pin: (pin, function) for pin, function in observed.pin_functions.items()}
    )
    types = casefolded_unique_index(observed.pin_electrical_types)
    connector_values = connector_voltage_label_values(observed)
    dnp = {ref.casefold() for ref in observed.dnp_components}
    groups: dict[str, list[tuple[str, str, Decimal]]] = defaultdict(list)
    for key, (pin, function) in sorted(functions.items()):
        reference = key.rpartition(".")[0]
        net = assignments.get(key)
        if reference.startswith("#") or reference in dnp or net is None:
            continue
        if explicit_ground_or_voltage_value(net) is not None:
            continue
        value = explicit_ground_or_voltage_value(function)
        if value is not None and types.get(key, "").casefold() not in {"power_in", "power_out"}:
            continue
        if value is None:
            value = connector_values.get(key)
        if value is not None:
            groups[net].append((pin, function, value))
    return tuple(
        SharedSupplyVoltageLabels(net, tuple(sorted(contacts)))
        for net, contacts in sorted(groups.items())
        if len({value for _, _, value in contacts}) > 1
        and (
            all(value != 0 for _, _, value in contacts)
            or any(value < 0 for _, _, value in contacts)
        )
    )
