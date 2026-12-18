"""Reject conflicting authored symbol metadata across pin rules."""

from collections.abc import Iterable, Mapping
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .pin_connectivity_models import PinRelationshipRule


def validate_pin_metadata_contracts(rules: Iterable["PinRelationshipRule"]) -> None:
    """Require one function and one electrical type per exact native pin."""
    functions: dict[str, str] = {}
    types: dict[str, str] = {}
    symbols: dict[str, str] = {}
    footprints: dict[str, str] = {}
    part_ids: dict[str, str] = {}
    for rule in rules:
        _merge_metadata(functions, rule.expected_pin_functions, "function", casefold=False)
        _merge_metadata(types, rule.expected_pin_electrical_types, "electrical type", casefold=True)
        _merge_metadata(symbols, rule.expected_component_symbols, "symbol", casefold=False)
        _merge_metadata(footprints, rule.expected_component_footprints, "footprint", casefold=False)
        _merge_metadata(part_ids, rule.expected_component_part_ids, "part ID", casefold=False)


def _merge_metadata(
    known: dict[str, str], values: Mapping[str, str], label: str, *, casefold: bool
) -> None:
    for pin, value in values.items():
        key = pin.casefold()
        normalized = value.casefold() if casefold else value
        if key in known and known[key] != normalized:
            raise ValueError(f"Conflicting expected {label} for {pin!r}")
        known[key] = normalized
