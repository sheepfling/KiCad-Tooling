"""Reconcile direct power endpoint identities with reviewed connectors."""

from .connector_coverage_models import ConnectorInterfaceReview
from .power_connectivity_models import PowerConnectivityAnalysis


def validate_power_connector_identities(
    rails: PowerConnectivityAnalysis, reviews: tuple[ConnectorInterfaceReview, ...]
) -> None:
    """Reject conflicting authored connector symbols and footprints."""
    by_reference = {review.reference.casefold(): review for review in reviews}
    for rail in rails.rails:
        endpoints = (
            *(endpoint for group in rail.source_groups for endpoint in group.endpoints),
            *(endpoint for load in rail.loads for endpoint in load.endpoints),
        )
        for endpoint in endpoints:
            review = by_reference.get(endpoint.reference.casefold())
            if review is None:
                continue
            for label, expected, actual in (
                ("symbol", review.expected_symbol, endpoint.symbol),
                ("footprint", review.expected_footprint, endpoint.footprint),
            ):
                if expected is not None and expected != actual:
                    raise ValueError(
                        f"Direct power and connector review conflict on {endpoint.reference} {label}"
                    )
