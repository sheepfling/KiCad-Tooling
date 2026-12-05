"""Spi bias heuristics for deterministic KiCad bus analysis."""

from __future__ import annotations

from dataclasses import dataclass

from .bus_signal_roles import is_active_low_chip_select_function
from .netlist_contract_models import NetlistContract
from .resistor_paths import (
    VISIBLE_PULLUP_MAX_OHMS,
    VISIBLE_PULLUP_MIN_OHMS,
    positive_power_nets,
    visible_resistor_pullups,
)
from .return_nets import is_return_like_net_name
from .spi_bias_array_paths import spi_bias_array_channel_evidence
from .spi_models import SpiAnalysis


@dataclass(frozen=True, slots=True)
class SpiChipSelectBiasGap:
    net: str
    pins: tuple[str, ...]
    positive_rails: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class SpiActiveLowChipSelectInput:
    """One assigned active-low input-pin group on an SPI select net."""

    net: str
    pins: tuple[str, ...]


def active_low_spi_chip_select_inputs(
    observed: NetlistContract,
) -> tuple[SpiActiveLowChipSelectInput, ...]:
    """Return assigned, fitted active-low SPI input pins grouped by exact net."""
    positive_rails = positive_power_nets(observed)
    pin_nets: dict[str, set[str]] = {}
    for net, pins in observed.nets.items():
        for pin in pins:
            pin_nets.setdefault(pin, set()).add(net)

    dnp = {reference.casefold() for reference in observed.dnp_components}
    chip_selects_by_net: dict[str, set[str]] = {}
    for pin, function in observed.pin_functions.items():
        reference = pin.rsplit(".", 1)[0]
        if reference.casefold() in dnp or not is_active_low_chip_select_function(function):
            continue
        if observed.pin_electrical_types.get(pin, "").casefold() not in {"input", "input_low"}:
            continue
        assignments = pin_nets.get(pin, set())
        if len(assignments) != 1:
            continue
        net = next(iter(assignments))
        if net.casefold() in {item.casefold() for item in positive_rails}:
            continue
        if is_return_like_net_name(net):
            continue
        chip_selects_by_net.setdefault(net, set()).add(pin)
    return tuple(
        SpiActiveLowChipSelectInput(
            net=net,
            pins=tuple(sorted(pins, key=lambda item: (item.casefold(), item))),
        )
        for net, pins in sorted(chip_selects_by_net.items(), key=lambda item: item[0].casefold())
    )


def spi_active_low_chip_selects_without_pullups(
    observed: NetlistContract,
    analysis: SpiAnalysis | None = None,
) -> tuple[SpiChipSelectBiasGap, ...]:
    """Find assigned active-low SPI input pins without a visible local pull-up path."""
    positive_rails = positive_power_nets(observed)
    if not positive_rails:
        return ()

    visible_pullups = {net.casefold() for net in visible_resistor_pullups(observed)}
    if analysis is not None:
        recognized_rails = {net.casefold() for net in positive_rails}
        visible_pullups.update(
            item.signal_net.casefold()
            for item in spi_bias_array_channel_evidence(analysis, observed)
            if item.matches
            and item.rail_net.casefold() in recognized_rails
            and VISIBLE_PULLUP_MIN_OHMS <= item.resistance_ohms <= VISIBLE_PULLUP_MAX_OHMS
        )
    return tuple(
        SpiChipSelectBiasGap(
            net=select.net,
            pins=select.pins,
            positive_rails=tuple(sorted(positive_rails)),
        )
        for select in active_low_spi_chip_select_inputs(observed)
        if select.net.casefold() not in visible_pullups
    )
