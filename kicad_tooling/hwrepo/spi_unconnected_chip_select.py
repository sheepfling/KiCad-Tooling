"""Review an open SPI chip-select pin only on an otherwise active channel."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass

from .netlist_contract_models import NetlistContract
from .spi_participants import is_spi_ic_reference, spi_signal_role_and_channel


@dataclass(frozen=True, slots=True)
class UnconnectedSpiChipSelectPin:
    """One open chip-select pin, its active same-channel peers, and source."""

    pin: str
    function: str
    channel: str
    active_peer_pins: tuple[str, ...]
    source_netlist: NetlistContract
    source_sha256: str

    def __post_init__(self) -> None:
        self.assert_current()

    def assert_current(self) -> None:
        """Reject a candidate if its captured netlist or scan result changed."""
        if _netlist_sha256(self.source_netlist) != self.source_sha256:
            raise ValueError("SPI chip-select evidence no longer matches its native netlist")
        expected = (self.pin, self.function, self.channel, self.active_peer_pins)
        if expected not in _unconnected_spi_chip_select_facts(self.source_netlist):
            raise ValueError("SPI chip-select evidence is not current for its native netlist")


def _netlist_sha256(observed: NetlistContract) -> str:
    payload = json.dumps(
        observed.model_dump(mode="json"), sort_keys=True, separators=(",", ":")
    ).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def _unconnected_spi_chip_select_facts(
    observed: NetlistContract,
) -> tuple[tuple[str, str, str, tuple[str, ...]], ...]:
    """Return supported open chip-select facts for fitted ICs with active peers."""
    pin_nets: dict[str, set[str]] = {}
    for net, pins in observed.nets.items():
        for pin in pins:
            pin_nets.setdefault(pin.casefold(), set()).add(net)

    components = {reference.casefold() for reference in observed.components}
    dnp = {reference.casefold() for reference in observed.dnp_components}
    inventories = {
        reference.casefold(): {number.casefold() for number in numbers}
        for reference, numbers in observed.component_pin_numbers.items()
    }
    rows: dict[tuple[str, str], list[tuple[str, str, str, str]]] = {}
    pin_casefold_counts: dict[str, int] = {}

    for pin, function in observed.pin_functions.items():
        reference, separator, number = pin.rpartition(".")
        reference_key = reference.casefold()
        if (
            not separator
            or reference_key not in components
            or reference_key in dnp
            or not is_spi_ic_reference(reference)
            or number.casefold() not in inventories.get(reference_key, set())
        ):
            continue
        identity = spi_signal_role_and_channel(function)
        if identity is None:
            continue
        role, channel = identity
        group_key = (reference_key, channel.casefold())
        rows.setdefault(group_key, []).append((pin, function, role, channel))
        pin_casefold_counts[pin.casefold()] = pin_casefold_counts.get(pin.casefold(), 0) + 1

    findings: list[tuple[str, str, str, tuple[str, ...]]] = []
    for group_rows in rows.values():
        active_peers = tuple(
            sorted(
                (
                    pin
                    for pin, _function, _role, _channel in group_rows
                    if pin_casefold_counts.get(pin.casefold()) == 1
                    and len(pin_nets.get(pin.casefold(), ())) == 1
                ),
                key=str.casefold,
            )
        )
        if not active_peers:
            continue
        for pin, function, role, channel in group_rows:
            if (
                role == "chip_select"
                and pin_casefold_counts.get(pin.casefold()) == 1
                and not pin_nets.get(pin.casefold())
            ):
                findings.append((pin, function, channel, active_peers))
    return tuple(sorted(findings, key=lambda item: (item[0].casefold(), item[2].casefold())))


def unconnected_spi_chip_select_function_pins(
    observed: NetlistContract,
) -> tuple[UnconnectedSpiChipSelectPin, ...]:
    """Return open SPI selects only when their fitted IC/channel is active."""
    digest = _netlist_sha256(observed)
    return tuple(
        UnconnectedSpiChipSelectPin(
            pin=pin,
            function=function,
            channel=channel,
            active_peer_pins=active_peers,
            source_netlist=observed,
            source_sha256=digest,
        )
        for pin, function, channel, active_peers in _unconnected_spi_chip_select_facts(observed)
    )
