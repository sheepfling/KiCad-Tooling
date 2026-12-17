"""Identify mapped return pairs missed by native role grouping."""

from .connector_coverage_models import ConnectorMappedPinEvidence
from .connector_identity import is_return_function, pin_function_is_generic


def cross_return_pair_needs_review(
    first: ConnectorMappedPinEvidence, second: ConnectorMappedPinEvidence
) -> bool:
    """Compare distinct connectors when a named role falls outside native grouping."""
    if (
        first.component_pin.rpartition(".")[0].casefold()
        == second.component_pin.rpartition(".")[0].casefold()
        or first.nets == second.nets
        or first.voltage_domain != second.voltage_domain
    ):
        return False
    first_generic = pin_function_is_generic(first.symbol_function)
    second_generic = pin_function_is_generic(second.symbol_function)
    # Generic mapped returns already share the native return comparison key.
    # Only named functions outside that key need this additional comparison.
    return any(
        not generic and not is_return_function(item.symbol_function or "")
        for item, generic in ((first, first_generic), (second, second_generic))
    )
