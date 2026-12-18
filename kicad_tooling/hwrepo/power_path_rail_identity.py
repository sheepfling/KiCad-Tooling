"""Reconcile component identities shared by direct rails and series paths."""

from .power_connectivity_models import PowerConnectivityAnalysis
from .power_path_models import PowerPathMap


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
