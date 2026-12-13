"""Small native-netlist cases for SPI chip-select activity coverage."""

from __future__ import annotations

from collections.abc import Mapping

from kicad_tooling.hwrepo.models import ComponentContract, NetlistContract


def spi_unconnected_chip_select_netlist(
    *,
    open_pins: tuple[str, ...] = ("U1.1",),
    dnp_components: tuple[str, ...] = (),
    functions: Mapping[str, str] | None = None,
    nets: Mapping[str, tuple[str, ...]] | None = None,
    pin_numbers: Mapping[str, tuple[str, ...]] | None = None,
) -> NetlistContract:
    """Return one fitted SPI component with configurable channel evidence."""
    pin_functions = functions or {
        "U1.1": "SPI1_NSS",
        "U1.2": "SPI1_SCK",
        "U1.3": "SPI1_MOSI",
        "U1.4": "SPI0_SCK",
    }
    assignments = nets or {
        "SPI1_SELECT": ("U1.1",),
        "SPI1_CLOCK": ("U1.2",),
        "SPI1_MOSI": ("U1.3",),
        "SPI0_CLOCK": ("U1.4",),
    }
    open_keys = {pin.casefold() for pin in open_pins}
    resolved_nets = {
        net: tuple(pin for pin in pins if pin.casefold() not in open_keys)
        for net, pins in assignments.items()
    }
    return NetlistContract(
        components={"U1": ComponentContract(value="Synthetic SPI device", footprint="")},
        nets={net: pins for net, pins in resolved_nets.items() if pins},
        unconnected_nets={"unconnected": tuple(sorted(open_pins))},
        dnp_components=dnp_components,
        component_symbols={"U1": "Synthetic:SpiDevice"},
        pin_functions=pin_functions,
        component_pin_numbers=pin_numbers or {"U1": ("1", "2", "3", "4")},
    )
