"""Synthetic source-to-load contracts and netlists for mapped power paths."""

from __future__ import annotations

from kicad_tooling.hwrepo.models import ComponentContract, NetlistContract
from kicad_tooling.hwrepo.power_path_models import (
    PowerPathElementRequirement,
    PowerPathEndpointRequirement,
    PowerPathMap,
    PowerPathRequirement,
)


def power_path_map(*, two_elements: bool = False) -> PowerPathMap:
    elements = [
        PowerPathElementRequirement(
            reference="FB1",
            symbol="Device:FerriteBead",
            footprint="Synthetic:0603",
            side_a_pin="FB1.1",
            side_b_pin="FB1.2",
            side_a_net="VIN",
            side_b_net="VPROTECTED" if two_elements else "VLOAD",
        )
    ]
    end_net = "VLOAD"
    if two_elements:
        elements.append(
            PowerPathElementRequirement(
                reference="F1",
                symbol="Device:Fuse",
                footprint="Synthetic:1206",
                side_a_pin="F1.1",
                side_b_pin="F1.2",
                side_a_net="VPROTECTED",
                side_b_net="VLOAD",
            )
        )
    return PowerPathMap(
        basis="Synthetic reviewed source-to-load path requirement",
        paths=(
            PowerPathRequirement(
                id="input-to-controller",
                basis="Synthetic power tree requires the fitted bead and optional fuse",
                start=PowerPathEndpointRequirement(
                    reference="J1",
                    pin="J1.1",
                    symbol="Synthetic:PowerInput",
                    footprint="Synthetic:Conn2",
                    net="VIN",
                ),
                end=PowerPathEndpointRequirement(
                    reference="U1",
                    pin="U1.3",
                    symbol="Synthetic:Controller",
                    footprint="Synthetic:QFN",
                    net=end_net,
                ),
                elements=tuple(elements),
            ),
        ),
    )


def power_path_netlist(*, fault: str | None = None, two_elements: bool = False) -> NetlistContract:
    components = {
        "J1": ComponentContract(value="Synthetic source", footprint="Synthetic:Conn2"),
        "FB1": ComponentContract(value="Ferrite bead", footprint="Synthetic:0603"),
        "U1": ComponentContract(value="Synthetic controller", footprint="Synthetic:QFN"),
    }
    symbols = {
        "J1": "Synthetic:PowerInput",
        "FB1": "Device:FerriteBead",
        "U1": "Synthetic:Controller",
    }
    pin_numbers = {"J1": ("1", "2"), "FB1": ("1", "2"), "U1": ("1", "2", "3")}
    nets: dict[str, tuple[str, ...]] = {
        "VIN": ("J1.1", "FB1.1"),
        "VLOAD": ("FB1.2", "U1.3"),
    }
    dnp: tuple[str, ...] = ()
    if two_elements:
        components["F1"] = ComponentContract(value="2A fuse", footprint="Synthetic:1206")
        symbols["F1"] = "Device:Fuse"
        pin_numbers["F1"] = ("1", "2")
        nets["VLOAD"] = ("F1.2", "U1.3")
        nets["VPROTECTED"] = ("FB1.2", "F1.1")
    if fault == "open-source":
        nets["VIN"] = ("FB1.1",)
    elif fault == "open-element":
        if two_elements:
            nets["VLOAD"] = ("F1.2", "U1.3")
            nets["VPROTECTED"] = ("FB1.2",)
            nets["FLOATING"] = ("F1.1",)
        else:
            nets["VLOAD"] = ("U1.3",)
            nets["FLOATING"] = ("FB1.2",)
    elif fault == "open-load":
        nets["VLOAD"] = tuple(pin for pin in nets["VLOAD"] if pin != "U1.3")
        nets["FLOATING"] = ("U1.3",)
    elif fault == "dnp-element":
        dnp = ("F1" if two_elements else "FB1",)
    elif fault == "wrong-element-symbol":
        symbols["FB1"] = "Device:L"
    elif fault == "extra-element-pin":
        pin_numbers["FB1"] = ("1", "2", "3")
    elif fault == "bypassed-element":
        nets["VIN"] = ("J1.1", "FB1.1", "FB1.2")
        if two_elements:
            nets["VPROTECTED"] = ("F1.1",)
        else:
            nets["VLOAD"] = ("U1.3",)
    return NetlistContract(
        components=components,
        nets=nets,
        dnp_components=dnp,
        component_symbols=symbols,
        component_pin_numbers=pin_numbers,
    )
