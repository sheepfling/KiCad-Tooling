"""Synthetic USB peer-reference cases through an exactly mapped inline device."""

from __future__ import annotations

from typing import Literal

from kicad_tooling.hwrepo.models import ComponentContract, NetlistContract
from kicad_tooling.hwrepo.usb_data_path_models import (
    UsbDataInterfaceRequirement,
    UsbDataPathInlineComponentRequirement,
    UsbDataPathInlinePinRequirement,
    UsbDataPathMap,
)
from kicad_tooling.hwrepo.usb_reference_pin_models import UsbReferencePinRequirement
from tests.usb_data_path_support import (
    usb_inline_component_map,
    usb_inline_component_netlist,
)
from tests.usb_peer_reference_support import (
    usb_multiport_data_map,
    usb_multiport_peer_netlist,
)


def usb_inline_peer_case(
    *,
    reference_policy: Literal["common_net", "separate_nets"] | None = None,
    extra_data_peer: bool = False,
    data_shunt: bool = False,
    inline_has_usb_names: bool = False,
) -> tuple[NetlistContract, UsbDataPathMap]:
    """Build one exact mapped inline path with either common or split references."""
    split = reference_policy != "common_net"
    connector_net = "USB_GND" if split else "GND"
    phy_net = "BOARD_GND" if split else "GND"
    interface = usb_inline_component_map().interfaces[0]
    inline = interface.inline_component
    assert inline is not None
    inline_pins = tuple(
        item.model_copy(update={"net": phy_net}) if item.pin.casefold() == "u2.5" else item
        for item in inline.pins
    )
    inline = inline.model_copy(update={"pins": inline_pins})
    connector_pins = (
        ()
        if reference_policy is None
        else (UsbReferencePinRequirement(pin="J1.4", net=connector_net),)
    )
    phy_pins = (
        () if reference_policy is None else (UsbReferencePinRequirement(pin="U1.3", net=phy_net),)
    )
    interface = interface.model_copy(
        update={
            "inline_component": inline,
            "connector_reference_pins": connector_pins,
            "phy_reference_pins": phy_pins,
            "reference_policy": reference_policy,
        }
    )
    path_map = UsbDataPathMap(
        basis="Synthetic exact USB inline path and optional reference disposition",
        interfaces=(interface,),
    )
    observed = usb_inline_component_netlist()
    nets = dict(observed.nets)
    if split:
        nets.pop("GND")
        nets[connector_net] = ("J1.4",)
        nets[phy_net] = ("U1.3", "U2.5")
    else:
        nets["GND"] = ("J1.4", "U1.3", "U2.5")
    if extra_data_peer:
        nets["USB_DP_PORT"] = (*nets["USB_DP_PORT"], "TP1.1")
    components = dict(observed.components)
    symbols = dict(observed.component_symbols)
    pin_numbers = dict(observed.component_pin_numbers)
    functions = dict(observed.pin_functions)
    electrical_types = dict(observed.pin_electrical_types)
    if inline_has_usb_names:
        functions.update(
            {
                "U2.1": "D+",
                "U2.2": "DP1",
                "U2.3": "D-",
                "U2.4": "DM1",
                "U2.5": "GND",
                "U2.6": "AUX",
            }
        )
        electrical_types.update(
            {
                "U2.1": "bidirectional",
                "U2.2": "input",
                "U2.3": "bidirectional",
                "U2.4": "input",
                "U2.5": "power_in",
                "U2.6": "passive",
            }
        )
    if data_shunt:
        components["D1"] = ComponentContract(value="Synthetic USB TVS", footprint="Synthetic:SOD")
        symbols["D1"] = "Synthetic:TVS"
        pin_numbers["D1"] = ("1", "2")
        functions.update({"D1.1": "~", "D1.2": "~"})
        electrical_types.update({"D1.1": "passive", "D1.2": "passive"})
        nets["USB_DP_PORT"] = (*nets["USB_DP_PORT"], "D1.2")
        nets[connector_net] = (*nets[connector_net], "D1.1")
    observed = observed.model_copy(
        update={
            "components": components,
            "nets": nets,
            "component_symbols": symbols,
            "component_pin_numbers": pin_numbers,
            "pin_functions": functions,
            "pin_electrical_types": electrical_types,
        }
    )
    return observed, path_map


def usb_multiport_inline_peer_case(
    *, connector_count: int = 3, stale_port: int | None = None
) -> tuple[NetlistContract, UsbDataPathMap]:
    """Build exact per-port maps for separate inline protection arrays."""
    if connector_count not in (2, 3):
        raise ValueError("synthetic inline USB hub supports two or three ports")
    if stale_port is not None and stale_port not in range(1, connector_count + 1):
        raise ValueError("stale inline-map port must be present in the fixture")

    observed = usb_multiport_peer_netlist(connector_count=connector_count)
    direct_map = usb_multiport_data_map(connector_count=connector_count)
    components = dict(observed.components)
    symbols = dict(observed.component_symbols)
    pin_numbers = dict(observed.component_pin_numbers)
    nets = dict(observed.nets)
    unconnected_nets = dict(observed.unconnected_nets)
    interfaces: list[UsbDataInterfaceRequirement] = []

    for port in range(1, connector_count + 1):
        connector = f"J{port}"
        inline_reference = f"U{port + 1}"
        positive_phy_pin, negative_phy_pin = {
            1: ("U1.1", "U1.2"),
            2: ("U1.4", "U1.5"),
            3: ("U1.8", "U1.9"),
        }[port]
        nets.pop(f"USB{port}_DP")
        nets.pop(f"USB{port}_DM")
        positive_port_net = f"USB{port}_DP_PORT"
        positive_phy_net = f"USB{port}_DP_PHY"
        negative_port_net = f"USB{port}_DM_PORT"
        negative_phy_net = f"USB{port}_DM_PHY"
        nets[positive_port_net] = (f"{connector}.1", f"{inline_reference}.1")
        nets[positive_phy_net] = (f"{inline_reference}.2", positive_phy_pin)
        nets[negative_port_net] = (f"{connector}.2", f"{inline_reference}.3")
        nets[negative_phy_net] = (f"{inline_reference}.4", negative_phy_pin)
        return_net = f"USB{port}_GND"
        nets[return_net] = (*nets[return_net], f"{inline_reference}.5")
        unconnected_nets[f"USB{port}_NC"] = (f"{inline_reference}.6",)

        components[inline_reference] = ComponentContract(
            value="Synthetic USB protection array",
            footprint="Synthetic:QFN",
        )
        if port == stale_port:
            components[inline_reference] = components[inline_reference].model_copy(
                update={"footprint": "Synthetic:DFN-6"}
            )
        symbols[inline_reference] = "Synthetic:UsbProtection"
        pin_numbers[inline_reference] = ("1", "2", "3", "4", "5", "6")

        mapped_interface = direct_map.interfaces[port - 1]
        inline = UsbDataPathInlineComponentRequirement(
            reference=inline_reference,
            expected_symbol="Synthetic:UsbProtection",
            expected_footprint="Synthetic:QFN",
            positive_connector_pin=f"{inline_reference}.1",
            positive_phy_pin=f"{inline_reference}.2",
            negative_connector_pin=f"{inline_reference}.3",
            negative_phy_pin=f"{inline_reference}.4",
            pins=(
                UsbDataPathInlinePinRequirement(
                    pin=f"{inline_reference}.1", disposition="net", net=positive_port_net
                ),
                UsbDataPathInlinePinRequirement(
                    pin=f"{inline_reference}.2", disposition="net", net=positive_phy_net
                ),
                UsbDataPathInlinePinRequirement(
                    pin=f"{inline_reference}.3", disposition="net", net=negative_port_net
                ),
                UsbDataPathInlinePinRequirement(
                    pin=f"{inline_reference}.4", disposition="net", net=negative_phy_net
                ),
                UsbDataPathInlinePinRequirement(
                    pin=f"{inline_reference}.5", disposition="net", net=return_net
                ),
                UsbDataPathInlinePinRequirement(
                    pin=f"{inline_reference}.6", disposition="unconnected"
                ),
            ),
        )
        interfaces.append(
            mapped_interface.model_copy(
                update={
                    "positive": mapped_interface.positive.model_copy(
                        update={
                            "connector_net": positive_port_net,
                            "phy_net": positive_phy_net,
                            "topology": "inline_component",
                        }
                    ),
                    "negative": mapped_interface.negative.model_copy(
                        update={
                            "connector_net": negative_port_net,
                            "phy_net": negative_phy_net,
                            "topology": "inline_component",
                        }
                    ),
                    "inline_component": inline,
                }
            )
        )

    return (
        observed.model_copy(
            update={
                "components": components,
                "component_symbols": symbols,
                "component_pin_numbers": pin_numbers,
                "nets": nets,
                "unconnected_nets": unconnected_nets,
            }
        ),
        UsbDataPathMap(
            basis="Synthetic independently authored per-port USB protection maps",
            interfaces=tuple(interfaces),
        ),
    )
