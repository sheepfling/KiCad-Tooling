"""Minimal native-contract fixtures for footprint-only connector-pin regressions."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Literal

from kicad_tooling.hwrepo.netlist_contract_models import ComponentContract, NetlistContract

FootprintOnlyPowerType = Literal["power_in", "power_out"]
FootprintOnlySignalType = Literal[
    "input",
    "output",
    "bidirectional",
    "tri_state",
    "open_collector",
    "open_emitter",
    "passive",
]


def footprint_only_connector_netlist(
    *,
    a7_pin_electrical_types: Mapping[str, FootprintOnlySignalType | FootprintOnlyPowerType],
    a7_pin_numbers: tuple[str, ...] = ("1", "2"),
    connected_pins: tuple[str, ...] = (),
    a7_footprint: str = "Connector_PinHeader_2.54mm:PinHeader_1x02_P2.54mm_Vertical",
    a7_symbol: str = "Vendor:CustomPort",
    other_electrical_type: FootprintOnlySignalType | FootprintOnlyPowerType = "passive",
    include_native_connector: bool = True,
) -> NetlistContract:
    """Build exact footprint candidates with caller-authored synthetic pin types."""
    components = {
        "A7": ComponentContract(value="Synthetic custom port", footprint=a7_footprint),
        "A8": ComponentContract(
            value="Synthetic terminal block",
            footprint="TerminalBlock:TerminalBlock_MaiXu_MX126-5.0-02P_1x02_P5.00mm",
        ),
        "B4": ComponentContract(value="Synthetic ordinary part", footprint="Device:R_0603"),
        "TP2": ComponentContract(
            value="Synthetic test point",
            footprint="Connector_TestPoint:TestPoint_Pad_D1.0mm",
        ),
    }
    symbols = {
        "A7": a7_symbol,
        "A8": "Vendor:CustomPort",
        "B4": "Vendor:CustomPort",
        "TP2": "Vendor:CustomTestPoint",
    }
    if include_native_connector:
        components["J1"] = ComponentContract(value="Conn_01x02", footprint="")
        symbols["J1"] = "Connector_Generic:Conn_01x02"

    pin_numbers_by_reference = {
        reference: (
            a7_pin_numbers
            if reference == "A7"
            else ("1", "2")
            if reference in {"A8", "J1"}
            else ("1",)
        )
        for reference in components
    }
    pin_functions = {
        f"{reference}.{number}": number
        for reference, numbers in pin_numbers_by_reference.items()
        for number in numbers
    }
    pin_electrical_types = {
        **{
            f"A7.{number}": electrical_type
            for number, electrical_type in a7_pin_electrical_types.items()
        },
        **{
            f"{reference}.1": other_electrical_type
            for reference in components
            if reference != "A7"
        },
    }
    nets = {"SYNTHETIC_CONNECTED": connected_pins} if connected_pins else {}
    return NetlistContract(
        components=components,
        nets=nets,
        component_symbols=symbols,
        component_pin_numbers=pin_numbers_by_reference,
        pin_functions=pin_functions,
        pin_electrical_types=pin_electrical_types,
    )


def footprint_only_power_netlist(
    *,
    electrical_type: FootprintOnlyPowerType,
    connected_pins: tuple[str, ...] = (),
    a7_footprint: str = "Connector_PinHeader_2.54mm:PinHeader_1x02_P2.54mm_Vertical",
    include_native_connector: bool = True,
) -> NetlistContract:
    """Build matched power-pin candidates and exact identity controls."""
    return footprint_only_connector_netlist(
        a7_pin_electrical_types={"1": electrical_type},
        connected_pins=connected_pins,
        a7_footprint=a7_footprint,
        other_electrical_type=electrical_type,
        include_native_connector=include_native_connector,
    )
