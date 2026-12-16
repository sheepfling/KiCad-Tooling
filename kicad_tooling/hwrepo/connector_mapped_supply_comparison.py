"""Identify mapped supply pairs not covered by native function grouping."""

from __future__ import annotations

from .connector_coverage_models import ConnectorMappedPinEvidence
from .connector_identity import connector_power_function_key, pin_function_is_generic


def cross_supply_pair_needs_review(
    first: ConnectorMappedPinEvidence, second: ConnectorMappedPinEvidence
) -> bool:
    """Return whether two mapped contacts add a cross-reference comparison."""
    if (
        first.component_pin.rpartition(".")[0].casefold()
        == second.component_pin.rpartition(".")[0].casefold()
        or first.nets == second.nets
        or first.voltage_domain != second.voltage_domain
    ):
        return False
    first_generic = pin_function_is_generic(first.symbol_function)
    second_generic = pin_function_is_generic(second.symbol_function)
    if first_generic and second_generic:
        return False
    first_key = connector_power_function_key(first.symbol_function or "")
    second_key = connector_power_function_key(second.symbol_function or "")
    return first_key is None or second_key is None or first_key != second_key
