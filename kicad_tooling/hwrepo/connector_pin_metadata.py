"""Canonical interpretation of native connector pin-function metadata."""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass, field
from types import MappingProxyType

from .netlist_contract_models import NetlistContract

_GENERIC_PIN_FUNCTION = re.compile(r"^pin[_\s]*[0-9]+$", re.IGNORECASE)


@dataclass(frozen=True, slots=True)
class ConnectorPinMetadataIndexes:
    """Immutable pin metadata indexes retaining their admitted netlist source."""

    source_netlist: NetlistContract
    functions_by_pin_key: Mapping[str, str] = field(init=False)
    electrical_types_by_pin_key: Mapping[str, str] = field(init=False)
    ambiguous_function_pin_keys: frozenset[str] = field(init=False)
    ambiguous_electrical_type_pin_keys: frozenset[str] = field(init=False)

    def __post_init__(self) -> None:
        functions, ambiguous_functions = _casefold_index(self.source_netlist.pin_functions)
        electrical_types, ambiguous_electrical_types = _casefold_index(
            self.source_netlist.pin_electrical_types
        )
        object.__setattr__(self, "functions_by_pin_key", MappingProxyType(functions))
        object.__setattr__(self, "electrical_types_by_pin_key", MappingProxyType(electrical_types))
        object.__setattr__(self, "ambiguous_function_pin_keys", ambiguous_functions)
        object.__setattr__(self, "ambiguous_electrical_type_pin_keys", ambiguous_electrical_types)


def _casefold_index(values: Mapping[str, str]) -> tuple[dict[str, str], frozenset[str]]:
    index: dict[str, str] = {}
    ambiguous: set[str] = set()
    for key, value in values.items():
        normalized = key.casefold()
        if normalized in index:
            ambiguous.add(normalized)
        else:
            index[normalized] = value
    return index, frozenset(ambiguous)


def connector_pin_metadata_matches_inventory(
    reference: str,
    pin_numbers: tuple[str, ...],
    pin_metadata: ConnectorPinMetadataIndexes,
) -> bool:
    """Require exact, unambiguous function and type metadata for an inventory."""
    reference_key = reference.casefold()
    expected = {number.casefold() for number in pin_numbers}
    for metadata, ambiguous_keys in (
        (pin_metadata.functions_by_pin_key, pin_metadata.ambiguous_function_pin_keys),
        (
            pin_metadata.electrical_types_by_pin_key,
            pin_metadata.ambiguous_electrical_type_pin_keys,
        ),
    ):
        actual = {
            pin.rsplit(".", 1)[1]
            for pin in metadata
            if pin.rpartition(".")[0] == reference_key and "." in pin
        }
        if actual != expected:
            return False
        if any(f"{reference_key}.{number}" in ambiguous_keys for number in expected):
            return False
        if any(not metadata.get(f"{reference_key}.{number}") for number in expected):
            return False
    return True


def has_meaningful_pin_function(function: str | None) -> bool:
    """Treat absent roles and KiCad's generic Pin_N labels as unknown metadata."""
    return function is not None and _GENERIC_PIN_FUNCTION.fullmatch(function.strip()) is None


def native_pin_metadata_is_missing(value: str | None) -> bool:
    """Recognize absent and unnamed values in native pin metadata fields."""
    return value is None or not value.strip() or value.strip() == "~"


def pin_function_is_generic(function: str | None) -> bool:
    """Return whether native pin metadata does not identify an electrical role."""
    return (
        function is None
        or not function.strip()
        or _GENERIC_PIN_FUNCTION.fullmatch(function.strip()) is not None
        or re.fullmatch(r"[0-9]+", function.strip()) is not None
    )
