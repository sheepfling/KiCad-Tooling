"""Reconcile component identities shared by direct rails and series paths."""

from .power_connectivity_models import PowerConnectivityAnalysis
from .power_path_models import PowerPathMap
from .power_signature_inventory import validate_power_signature_inventory


def validate_power_path_rail_identities(
    paths: PowerPathMap, rails: PowerConnectivityAnalysis
) -> None:
    """Require a shared reference to describe the same symbol and footprint."""
    identities: dict[str, tuple[str, str]] = {}
    for path in paths.paths:
        for component in (path.start, *path.elements, path.end):
            identities[component.reference.casefold()] = (component.symbol, component.footprint)
    for rail in rails.rails:
        endpoints = (
            *(endpoint for group in rail.source_groups for endpoint in group.endpoints),
            *(endpoint for load in rail.loads for endpoint in load.endpoints),
        )
        for endpoint in endpoints:
            expected = identities.get(endpoint.reference.casefold())
            if expected is not None and expected != (endpoint.symbol, endpoint.footprint):
                raise ValueError(
                    f"Power path and direct rail conflict on {endpoint.reference} symbol or footprint"
                )

    signatures: list[tuple[str, str | None, str | None]] = []
    for path in paths.paths:
        for endpoint in (path.start, path.end):
            signatures.append((endpoint.pin, endpoint.pin_function, endpoint.pin_electrical_type))
        for element in path.elements:
            signatures.extend(
                (
                    (element.side_a_pin, element.side_a_function, element.side_a_electrical_type),
                    (element.side_b_pin, element.side_b_function, element.side_b_electrical_type),
                )
            )
    for rail in rails.rails:
        for endpoint in (
            *(item for group in rail.source_groups for item in group.endpoints),
            *(item for load in rail.loads for item in load.endpoints),
        ):
            signatures.extend(
                (item.pin, item.function, item.electrical_type) for item in endpoint.pin_signatures
            )
    validate_power_signature_inventory(signatures)
