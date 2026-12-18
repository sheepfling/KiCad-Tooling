"""Identify reliable fitted native power outputs for return-label review."""

from .native_pin_evidence import reliable_native_pin_assignments
from .netlist_contract_models import NetlistContract


def fitted_power_outputs_by_net(observed: NetlistContract) -> dict[str, tuple[str, ...]]:
    """Group uniquely assigned, fitted power outputs by native net."""
    dnp = {reference.casefold() for reference in observed.dnp_components}
    assignments = reliable_native_pin_assignments(observed)
    outputs: dict[str, list[str]] = {}
    for pin, electrical_type in observed.pin_electrical_types.items():
        reference, separator, _ = pin.rpartition(".")
        if (
            electrical_type.casefold() != "power_out"
            or not separator
            or reference.startswith("#")
            or reference.casefold() in dnp
        ):
            continue
        net = assignments.get(pin.casefold())
        if net is not None:
            outputs.setdefault(net, []).append(pin)
    return {net: tuple(sorted(pins, key=str.casefold)) for net, pins in outputs.items()}
