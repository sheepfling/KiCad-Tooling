"""Identify mapped return pairs missed by native role grouping."""

from .connector_coverage_models import ConnectorMappedPinEvidence
from .connector_identity import native_mapped_return_group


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
    # Compare the actual native grouping behavior, including compound labels
    # that contain both return and positive-supply tokens.
    return not (
        native_mapped_return_group(first.symbol_function)
        and native_mapped_return_group(second.symbol_function)
    )
