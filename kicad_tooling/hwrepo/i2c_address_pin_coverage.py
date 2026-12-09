"""Bounded review hints for address-like pins omitted from an I2C map."""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType

from .i2c_address_models import I2cAddressCoverageReport, I2cAddressMap
from .netlist_contract_models import NetlistContract

_ADDRESS_FUNCTIONS = frozenset(
    {
        *(f"a{bit}" for bit in range(7)),
        *(f"addr{bit}" for bit in range(7)),
        "addr",
        "address",
        "i2caddr",
        "i2caddress",
        "sa0",
        "sa1",
    }
)


@dataclass(frozen=True, slots=True)
class UnmappedI2cAddressPin:
    """One native address-like pin absent from its mapped responder entry."""

    reference: str
    segment_id: str
    pin: str
    function: str
    nets: tuple[str, ...]


def _address_function_tokens(function: str) -> tuple[str, ...]:
    return tuple(
        re.sub(r"[^a-z0-9]", "", token.casefold())
        for token in re.split(r"[/,;|]", function)
        if token.strip()
    )


def _is_address_function(function: str) -> bool:
    return any(token in _ADDRESS_FUNCTIONS for token in _address_function_tokens(function))


def _nets_by_pin(observed: NetlistContract) -> Mapping[str, tuple[str, ...]]:
    nets: dict[str, set[str]] = {}
    for net, pins in observed.nets.items():
        for pin in pins:
            nets.setdefault(pin.casefold(), set()).add(net)
    return MappingProxyType({pin: tuple(sorted(names)) for pin, names in nets.items()})


def unmapped_i2c_address_pins(
    observed: NetlistContract,
    address_map: I2cAddressMap | None,
    coverage: I2cAddressCoverageReport,
) -> tuple[UnmappedI2cAddressPin, ...]:
    """Find bounded native address-pin functions absent from current mapped entries.

    This is a review cue only. Exact I2C roles and project-authored map coverage
    are required before pin functions are compared; it does not prove that a
    recognized function is an address strap for the fitted part.
    """
    if (
        address_map is None
        or coverage.status not in {"COMPLETE", "INCOMPLETE"}
        or coverage.netlist_sha256 is None
    ):
        return ()

    coverage_by_reference = {entry.reference.casefold(): entry for entry in coverage.entries}
    symbols_by_reference = {
        reference.casefold(): symbol for reference, symbol in observed.component_symbols.items()
    }
    pin_numbers = {
        reference.casefold(): {number.casefold() for number in numbers}
        for reference, numbers in observed.component_pin_numbers.items()
    }
    dnp_references = {reference.casefold() for reference in observed.dnp_components}
    nets_by_pin = _nets_by_pin(observed)

    findings: list[UnmappedI2cAddressPin] = []
    for segment in address_map.segments:
        for responder in segment.responders:
            reference_key = responder.reference.casefold()
            entry = coverage_by_reference.get(reference_key)
            if (
                entry is None
                or entry.segment_id.casefold() != segment.id.casefold()
                or entry.status not in {"COMPLETE", "DYNAMIC"}
                or reference_key in dnp_references
                or symbols_by_reference.get(reference_key) != responder.expected_symbol
            ):
                continue

            native_numbers = pin_numbers.get(reference_key)
            if native_numbers is None:
                continue
            mapped_address_pins = {bit.pin.casefold() for bit in responder.address_bits}
            observed_functions: dict[str, tuple[str, str]] = {}
            ambiguous_pins: set[str] = set()
            for pin, function in observed.pin_functions.items():
                reference, separator, pin_number = pin.rpartition(".")
                if (
                    not separator
                    or reference.casefold() != reference_key
                    or pin_number.casefold() not in native_numbers
                    or pin.casefold() in mapped_address_pins
                    or not _is_address_function(function)
                ):
                    continue
                pin_key = f"{reference_key}.{pin_number.casefold()}"
                previous = observed_functions.get(pin_key)
                if previous is not None and previous[1] != function:
                    ambiguous_pins.add(pin_key)
                else:
                    observed_functions[pin_key] = (pin, function)

            for pin_key, (pin, function) in sorted(observed_functions.items()):
                if pin_key in ambiguous_pins:
                    continue
                findings.append(
                    UnmappedI2cAddressPin(
                        reference=responder.reference,
                        segment_id=segment.id,
                        pin=pin,
                        function=function,
                        nets=nets_by_pin.get(pin.casefold(), ()),
                    )
                )

    return tuple(
        sorted(findings, key=lambda item: (item.reference.casefold(), item.pin.casefold()))
    )
