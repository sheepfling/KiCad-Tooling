"""Compare explicit nominal voltage labels on fitted native supply pins."""

from dataclasses import dataclass
from decimal import Decimal

from .casefold_mapping_lookup import casefolded_unique_index
from .connector_voltage_labels import connector_voltage_label_values
from .native_pin_evidence import reliable_native_pin_assignments
from .netlist_contract_models import NetlistContract
from .power_rails import explicit_ground_or_voltage_value, explicit_voltage_rail_value


@dataclass(frozen=True, slots=True, order=True)
class SupplyVoltageLabelMismatch:
    """One uniquely assigned pin with differing explicit voltage labels."""

    pin: str
    function: str
    net: str
    pin_voltage: Decimal
    net_voltage: Decimal


def supply_voltage_label_mismatches(
    observed: NetlistContract,
) -> tuple[SupplyVoltageLabelMismatch, ...]:
    """Screen explicit labels, leaving positive pins on negative rails to the polarity rule."""
    assignments = reliable_native_pin_assignments(observed, exact_net_names=True)
    connector_values = connector_voltage_label_values(observed)
    dnp = {reference.casefold() for reference in observed.dnp_components}
    functions = casefolded_unique_index(
        {pin: (pin, function) for pin, function in observed.pin_functions.items()}
    )
    findings: list[SupplyVoltageLabelMismatch] = []
    for pin, function in sorted(functions.values()):
        reference = pin.rpartition(".")[0]
        if reference.startswith("#") or reference.casefold() in dnp:
            continue
        net = assignments.get(pin.casefold())
        if net is None:
            continue
        pin_voltage = explicit_voltage_rail_value(function)
        if pin_voltage is None:
            pin_voltage = connector_values.get(pin.casefold())
        net_voltage = explicit_ground_or_voltage_value(net)
        if (
            pin_voltage is not None
            and net_voltage is not None
            and not (pin_voltage > 0 and net_voltage <= 0)
            and pin_voltage != net_voltage
        ):
            findings.append(
                SupplyVoltageLabelMismatch(pin, function, net, pin_voltage, net_voltage)
            )
    return tuple(findings)
