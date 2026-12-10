"""Shared recognition and inventory for project control inputs."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from types import MappingProxyType

from .connector_identity import power_function_key
from .model_primitives import Digest
from .netlist_contract_models import NetlistContract
from .netlist_pin_assignments import NetlistPinNetIndex, netlist_pin_net_index
from .resistor_paths import visible_resistor_paths
from .return_nets import is_return_like_net_name

OUTPUT_CAPABLE_TYPES = frozenset(
    {
        "output",
        "bidirectional",
        "tri_state",
        "power_out",
        "open_collector",
        "open_emitter",
    }
)

_CONTROL_INPUT_TYPES = frozenset({"input", "input_low"})
_BOOTSTRAP_CAPACITOR_SYMBOLS = frozenset({"device:c", "device:c_small"})
_SWITCH_NODE_FUNCTION = re.compile(r"(?:sw|lx|ph)\d*")

# A power-stage BOOTSTRAP terminal is not an MCU boot-mode strap. Keep the
# ambiguous bare BOOT alias reviewable, but do not classify the distinct word.
_CONTROL_FUNCTION_FAMILIES = MappingProxyType(
    {
        "reset": "reset",
        "resetn": "reset",
        "nreset": "reset",
        "nrst": "reset",
        "rst": "reset",
        "rstn": "reset",
        "rstb": "reset",
        "resetb": "reset",
        "hreset": "reset",
        "rsti": "reset",
        "por": "reset",
        "perst": "reset",
        "perst0": "reset",
        "perstn": "reset",
        "en": "enable",
        "ena": "enable",
        "enb": "enable",
        "enn": "enable",
        "nen": "enable",
        "enable": "enable",
        "enablen": "enable",
        "enableb": "enable",
        "shdn": "enable",
        "shutdown": "enable",
        "powerdown": "enable",
        "standby": "enable",
        "boot": "boot/strap",
        "boot0": "boot/strap",
        "boot1": "boot/strap",
        "bootsel": "boot/strap",
        "bootmode": "boot/strap",
        "nrpiboot": "boot/strap",
        "strap0": "boot/strap",
        "strap1": "boot/strap",
    }
)


@dataclass(frozen=True, slots=True)
class UnconnectedControlInput:
    pin: str
    function: str
    family: str
    electrical_type: str
    observed: NetlistContract = field(repr=False, compare=False)
    netlist_sha256: Digest | None = field(default=None, repr=False, compare=False)


@dataclass(frozen=True, slots=True)
class ConnectedControlInput:
    pin: str
    function: str
    family: str
    electrical_type: str
    net: str


@dataclass(frozen=True, slots=True)
class ControlInputBiasGap:
    net: str
    controls: tuple[ConnectedControlInput, ...]
    output_capable_peers: tuple[str, ...]
    observed: NetlistContract = field(repr=False, compare=False)
    netlist_sha256: Digest | None = field(default=None, repr=False, compare=False)


def control_input_family(function: str) -> str | None:
    normalized = re.sub(r"[^a-z0-9]+", "", function.casefold())
    family = _CONTROL_FUNCTION_FAMILIES.get(normalized)
    if family is not None:
        return family
    tokens = re.findall(r"[a-z0-9]+", function.casefold())
    return next(
        (
            _CONTROL_FUNCTION_FAMILIES[token]
            for expected_family in ("reset", "enable", "boot/strap")
            for token in tokens
            if _CONTROL_FUNCTION_FAMILIES.get(token) == expected_family
        ),
        None,
    )


def _bootstrap_power_pin_keys(
    observed: NetlistContract, pin_nets: NetlistPinNetIndex
) -> frozenset[str]:
    """Recognize exact BOOT-to-switch bootstrap-capacitor topology."""
    pins_by_net: dict[str, set[str]] = {}
    for net, pins in observed.nets.items():
        net_key = net.casefold()
        for pin in pins:
            pins_by_net.setdefault(net_key, set()).add(pin)

    dnp_components = {reference.casefold() for reference in observed.dnp_components}
    pin_functions = {
        pin.casefold(): re.sub(r"[^a-z0-9]+", "", function.casefold())
        for pin, function in observed.pin_functions.items()
    }
    bootstrap_pins: set[str] = set()
    for reference, symbol in observed.component_symbols.items():
        capacitor_pins = observed.component_pin_numbers.get(reference, ())
        if (
            reference not in observed.components
            or reference.casefold() in dnp_components
            or symbol.casefold() not in _BOOTSTRAP_CAPACITOR_SYMBOLS
            or len(capacitor_pins) != 2
            or set(capacitor_pins) != {"1", "2"}
        ):
            continue

        capacitor_nets = [
            {
                net.casefold()
                for net in pin_nets.get(f"{reference}.{pin_number}".casefold(), frozenset())
            }
            for pin_number in ("1", "2")
        ]
        if any(len(nets) != 1 for nets in capacitor_nets):
            continue
        first_net = next(iter(capacitor_nets[0])).casefold()
        second_net = next(iter(capacitor_nets[1])).casefold()
        if first_net == second_net:
            continue

        for bootstrap_net, switch_net in ((first_net, second_net), (second_net, first_net)):
            for pin in pins_by_net.get(bootstrap_net, set()):
                if pin_functions.get(pin.casefold()) != "boot":
                    continue
                device_reference = pin.rsplit(".", maxsplit=1)[0].casefold()
                has_same_device_switch_pin = any(
                    switch_pin.rsplit(".", maxsplit=1)[0].casefold() == device_reference
                    and _SWITCH_NODE_FUNCTION.fullmatch(
                        pin_functions.get(switch_pin.casefold(), "")
                    )
                    for switch_pin in pins_by_net.get(switch_net, set())
                )
                if has_same_device_switch_pin:
                    bootstrap_pins.add(pin.casefold())

    return frozenset(bootstrap_pins)


def unconnected_control_inputs(
    observed: NetlistContract,
    *,
    netlist_sha256: Digest | None = None,
) -> tuple[UnconnectedControlInput, ...]:
    """Find unassigned input pins with a bounded reset, enable, or boot alias."""
    connected_pins = {pin.casefold() for pins in observed.nets.values() for pin in pins}
    dnp_components = {reference.casefold() for reference in observed.dnp_components}
    pin_types = {
        pin.casefold(): value.strip().casefold()
        for pin, value in observed.pin_electrical_types.items()
    }
    candidates: list[UnconnectedControlInput] = []
    for pin, function in observed.pin_functions.items():
        reference = pin.rsplit(".", maxsplit=1)[0].casefold()
        if reference in dnp_components:
            continue
        family = control_input_family(function)
        electrical_type = pin_types.get(pin.casefold(), "")
        if (
            family is not None
            and electrical_type in _CONTROL_INPUT_TYPES
            and pin.casefold() not in connected_pins
        ):
            candidates.append(
                UnconnectedControlInput(
                    pin=pin,
                    function=function,
                    family=family,
                    electrical_type=electrical_type,
                    observed=observed,
                    netlist_sha256=netlist_sha256,
                )
            )
    return tuple(sorted(candidates, key=lambda item: (item.pin.casefold(), item.function)))


def connected_control_inputs_without_visible_rail_resistor(
    observed: NetlistContract,
    *,
    netlist_sha256: Digest | None = None,
) -> tuple[ControlInputBiasGap, ...]:
    """Find connected controls without a fitted resistor path to a named rail."""
    pin_nets = netlist_pin_net_index(observed)
    pins_by_net: dict[str, set[str]] = {}
    for net, pins in observed.nets.items():
        for pin in pins:
            pins_by_net.setdefault(net, set()).add(pin)

    dnp_components = {reference.casefold() for reference in observed.dnp_components}
    pin_types = {
        pin.casefold(): value.strip().casefold()
        for pin, value in observed.pin_electrical_types.items()
    }
    bootstrap_pins = _bootstrap_power_pin_keys(observed, pin_nets)
    controls_by_net: dict[str, list[ConnectedControlInput]] = {}
    for pin, function in observed.pin_functions.items():
        if pin.rsplit(".", maxsplit=1)[0].casefold() in dnp_components:
            continue
        if pin.casefold() in bootstrap_pins:
            continue
        family = control_input_family(function)
        electrical_type = pin_types.get(pin.casefold(), "")
        assigned_nets = pin_nets.get(pin.casefold(), frozenset())
        if family is None or electrical_type not in _CONTROL_INPUT_TYPES or len(assigned_nets) != 1:
            continue
        net = next(iter(assigned_nets))
        controls_by_net.setdefault(net, []).append(
            ConnectedControlInput(
                pin=pin,
                function=function,
                family=family,
                electrical_type=electrical_type,
                net=net,
            )
        )

    positive_rails = {
        net
        for net, pins in observed.nets.items()
        if power_function_key(net) is not None
        or any(power_function_key(observed.pin_functions.get(pin, "")) is not None for pin in pins)
    }
    return_nets = {
        net
        for net, pins in observed.nets.items()
        if is_return_like_net_name(net)
        or any(is_return_like_net_name(observed.pin_functions.get(pin, "")) for pin in pins)
    }
    rail_keys = {net.casefold() for net in positive_rails | return_nets}
    bias_paths = visible_resistor_paths(observed, positive_rails | return_nets)
    control_net_keys = {net.casefold() for net in controls_by_net}
    biased_signal_keys = {
        net.casefold() for net in bias_paths if net.casefold() in control_net_keys
    }

    gaps: list[ControlInputBiasGap] = []
    for net, controls in controls_by_net.items():
        net_key = net.casefold()
        if net_key in rail_keys or net_key in biased_signal_keys:
            continue
        control_keys = {item.pin.casefold() for item in controls}
        output_capable_peers = tuple(
            sorted(
                (
                    f"{pin}: {observed.pin_functions.get(pin, 'unknown function')} "
                    f"({pin_types.get(pin.casefold(), 'unknown type')})"
                    for pin in pins_by_net.get(net, set())
                    if pin.casefold() not in control_keys
                    and pin_types.get(pin.casefold()) in OUTPUT_CAPABLE_TYPES
                ),
                key=str.casefold,
            )
        )
        gaps.append(
            ControlInputBiasGap(
                net=net,
                controls=tuple(
                    sorted(controls, key=lambda item: (item.pin.casefold(), item.function))
                ),
                output_capable_peers=output_capable_peers,
                observed=observed,
                netlist_sha256=netlist_sha256,
            )
        )
    return tuple(sorted(gaps, key=lambda item: (item.net.casefold(), item.net)))
