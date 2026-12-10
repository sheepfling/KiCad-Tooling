"""Review candidates for likely SPI peripherals missing from the project roster."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Literal

from .electrical_contract_source_binding import ElectricalContractSourceIdentity
from .model_primitives import Digest, RepositoryPath
from .netlist_contract_models import NetlistContract
from .netlist_pin_assignments import netlist_pin_net_index
from .spi_models import SpiAnalysis

_SPI_DEVICE_REFERENCE = re.compile(r"^(?:U|IC)[0-9]+$", re.IGNORECASE)
_SPI_CLOCK_FUNCTIONS = frozenset({"sck", "sclk"})
_SPI_PARTICIPANT_CLOCK_FUNCTIONS = _SPI_CLOCK_FUNCTIONS | frozenset({"spc"})
_SPI_INPUT_DATA_FUNCTIONS = frozenset({"mosi", "sdi", "copi"})
_SPI_OUTPUT_DATA_FUNCTIONS = frozenset({"miso", "sdo", "cipo"})
_SPI_SELECT_FUNCTIONS = frozenset(
    {
        "cs",
        "csn",
        "ncs",
        "nss",
        "ss",
        "ssn",
        "ssel",
        "ce0",
        "ce1",
        "chipselect",
        "chipselectn",
    }
)

SpiRosterState = Literal["not_configured", "pending", "not_applicable", "required"]


@dataclass(frozen=True, slots=True)
class SpiRosterContext:
    """Authored SPI membership state and its source binding for one lint run."""

    state: SpiRosterState
    analysis: SpiAnalysis | None = None
    source_identity: ElectricalContractSourceIdentity | None = None

    @property
    def source_path(self) -> RepositoryPath | None:
        """Compatibility projection of the typed electrical-contract identity."""
        return None if self.source_identity is None else self.source_identity.path

    @property
    def source_sha256(self) -> Digest | None:
        """Compatibility projection of the typed electrical-contract identity."""
        return None if self.source_identity is None else self.source_identity.sha256


@dataclass(frozen=True, slots=True)
class UnmappedSpiParticipant:
    """Likely SPI-capable IC with connected clock/data pins absent from the roster."""

    reference: str
    clock_pins: tuple[str, ...]
    input_data_pins: tuple[str, ...]
    output_data_pins: tuple[str, ...]
    chip_select_pins: tuple[str, ...]
    signal_assignments: tuple[str, ...]


def _canonical_function_and_channel(value: str) -> tuple[str, str]:
    """Normalize an SPI pin function and retain an optional numeric channel."""
    function = re.sub(r"[^a-z0-9]", "", value.casefold())
    channel = "default"
    if function.startswith("spi"):
        function = function[3:]
        match = re.match(r"^(\d+)(.*)$", function)
        if match is not None:
            channel = f"index{match.group(1)}"
            function = match.group(2)
    return function, channel


def _canonical_function(value: str) -> str:
    """Normalize exact SPI pin-function aliases without inspecting part names."""
    function, _channel = _canonical_function_and_channel(value)
    return function


def _spi_participant_roles(value: str) -> frozenset[str]:
    """Resolve only exact SPI aliases in a plain or slash-separated pin function."""
    aliases = {_canonical_function(part) for part in value.split("/") if part.strip()}
    roles: set[str] = set()
    if aliases & _SPI_PARTICIPANT_CLOCK_FUNCTIONS:
        roles.add("clock")
    if aliases & _SPI_INPUT_DATA_FUNCTIONS:
        roles.add("input")
    if aliases & _SPI_OUTPUT_DATA_FUNCTIONS:
        roles.add("output")
    if aliases & _SPI_SELECT_FUNCTIONS:
        roles.add("chip_select")
    return frozenset(roles)


def spi_data_function_role_and_channel(value: str) -> tuple[str, str] | None:
    """Recognize bounded SPI data aliases while preserving an optional channel index."""
    function, channel = _canonical_function_and_channel(value)
    if function in _SPI_INPUT_DATA_FUNCTIONS:
        return "input", channel
    if function in _SPI_OUTPUT_DATA_FUNCTIONS:
        return "output", channel
    return None


def spi_data_label_role(value: str) -> Literal["MOSI", "MISO"] | None:
    """Recognize only unindexed MOSI/MISO net-label spellings."""
    function = re.sub(r"[^a-z0-9]", "", value.casefold())
    if function in {"mosi", "spimosi"}:
        return "MOSI"
    if function in {"miso", "spimiso"}:
        return "MISO"
    return None


def spi_signal_role_and_channel(value: str) -> tuple[str, str] | None:
    """Recognize bounded SPI clock, data, and chip-select roles with channel identity."""
    data_role = spi_data_function_role_and_channel(value)
    if data_role is not None:
        direction, channel = data_role
        return f"data_{direction}", channel

    function, channel = _canonical_function_and_channel(value)
    if function in _SPI_CLOCK_FUNCTIONS:
        return "clock", channel
    if function in _SPI_SELECT_FUNCTIONS:
        return "chip_select", channel
    return None


def is_spi_ic_reference(reference: str) -> bool:
    """Return whether a reference follows the bounded fitted IC convention."""
    return _SPI_DEVICE_REFERENCE.fullmatch(reference) is not None


def is_spi_chip_select_function(function: str) -> bool:
    """Recognize bounded chip-select aliases, including indexed SPI NSS names."""
    return _canonical_function(function) in _SPI_SELECT_FUNCTIONS


def is_spi_data_output_function(function: str) -> bool:
    """Recognize bounded SPI peripheral-to-controller data pin aliases."""
    role_channel = spi_data_function_role_and_channel(function)
    return role_channel is not None and role_channel[0] == "output"


def _mapped_references(analysis: SpiAnalysis | None) -> set[str]:
    if analysis is None:
        return set()
    return {
        reference.casefold()
        for bus in analysis.buses
        for reference in (
            bus.controller.reference,
            *(device.reference for device in bus.devices),
            *(bridge.reference for bridge in bus.bridges),
        )
    }


def unmapped_spi_participants(
    observed: NetlistContract,
    roster: SpiRosterContext,
) -> tuple[UnmappedSpiParticipant, ...]:
    """Find connected SPI-like ICs absent from the independently authored roster.

    This is a review-only coverage prompt. It uses exact exported symbol pin
    functions and assigned nets; it does not infer intent from component values,
    footprint names, or net labels. A project roster covers references even if
    its separate source-bound comparison reports wrong pin mappings.
    """
    pin_nets = netlist_pin_net_index(observed)

    references = {reference.casefold(): reference for reference in observed.components}
    dnp_references = {reference.casefold() for reference in observed.dnp_components}
    mapped_references = _mapped_references(roster.analysis)
    by_reference: dict[str, dict[str, list[tuple[str, str]]]] = {}
    select_pins: dict[str, set[str]] = {}

    for pin, function in observed.pin_functions.items():
        reference, separator, _pin_number = pin.rpartition(".")
        if not separator:
            continue
        canonical_reference = references.get(reference.casefold())
        if canonical_reference is None or not is_spi_ic_reference(canonical_reference):
            continue
        reference_key = canonical_reference.casefold()
        if reference_key in dnp_references or reference_key in mapped_references:
            continue

        roles = _spi_participant_roles(function)
        if "chip_select" in roles:
            select_pins.setdefault(reference_key, set()).add(pin)
        signal_roles = roles & {"clock", "input", "output"}
        if not signal_roles:
            continue
        assigned_nets = pin_nets.get(pin.casefold(), frozenset())
        if len(assigned_nets) != 1:
            continue
        for role in signal_roles:
            by_reference.setdefault(reference_key, {}).setdefault(role, []).append(
                (pin, next(iter(assigned_nets)))
            )

    findings: list[UnmappedSpiParticipant] = []
    for reference_key, role_pins in sorted(by_reference.items()):
        clocks = sorted(role_pins.get("clock", ()))
        inputs = sorted(role_pins.get("input", ()))
        outputs = sorted(role_pins.get("output", ()))
        selects = tuple(sorted(select_pins.get(reference_key, ())))
        if not clocks or not (inputs or outputs) or not selects:
            continue

        reference = references[reference_key]
        assignments = tuple(sorted({f"{pin}={net}" for pin, net in (*clocks, *inputs, *outputs)}))
        findings.append(
            UnmappedSpiParticipant(
                reference=reference,
                clock_pins=tuple(pin for pin, _net in clocks),
                input_data_pins=tuple(pin for pin, _net in inputs),
                output_data_pins=tuple(pin for pin, _net in outputs),
                chip_select_pins=selects,
                signal_assignments=assignments,
            )
        )

    return tuple(findings)
