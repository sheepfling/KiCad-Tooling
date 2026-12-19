"""Compare explicit nominal voltage labels on fitted native supply pins."""

from dataclasses import dataclass
from decimal import Decimal

from .native_pin_evidence import reliable_native_pin_assignments
from .netlist_contract_models import NetlistContract
from .power_rails import explicit_voltage_rail_value


@dataclass(frozen=True, slots=True, order=True)
class SupplyVoltageLabelMismatch:
    """One uniquely assigned pin with differing positive voltage labels."""

    pin: str
    function: str
    net: str
    pin_voltage: Decimal
    net_voltage: Decimal


def supply_voltage_label_mismatches(
    observed: NetlistContract,
) -> tuple[SupplyVoltageLabelMismatch, ...]:
    """Screen exact supported positive labels without inferring electrical voltage."""
    assignments = reliable_native_pin_assignments(observed, exact_net_names=True)
    dnp = {reference.casefold() for reference in observed.dnp_components}
    findings: list[SupplyVoltageLabelMismatch] = []
    for pin, function in sorted(observed.pin_functions.items()):
        reference = pin.rpartition(".")[0]
        if reference.startswith("#") or reference.casefold() in dnp:
            continue
        net = assignments.get(pin.casefold())
        if net is None:
            continue
        pin_voltage = explicit_voltage_rail_value(function)
        net_voltage = explicit_voltage_rail_value(net)
        if (
            pin_voltage is not None
            and net_voltage is not None
            and pin_voltage > 0
            and net_voltage > 0
            and pin_voltage != net_voltage
        ):
            findings.append(
                SupplyVoltageLabelMismatch(pin, function, net, pin_voltage, net_voltage)
            )
    return tuple(findings)
