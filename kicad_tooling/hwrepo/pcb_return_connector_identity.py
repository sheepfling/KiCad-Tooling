"""Reconcile reviewed connector identity with mapped PCB return components."""

from .connector_coverage_models import ConnectorInterfaceReview
from .pcb_return_component_inventory import return_component_identities
from .pcb_return_path_models import PcbReturnPathsAnalysis


def validate_return_connector_identities(
    returns: PcbReturnPathsAnalysis, reviews: tuple[ConnectorInterfaceReview, ...]
) -> None:
    """Reject conflicting connector and return component metadata."""
    identities = return_component_identities(returns)
    for review in reviews:
        expected = identities.get(review.reference.casefold())
        if expected is not None and (
            (
                expected[0] is not None
                and review.expected_symbol is not None
                and expected[0] != review.expected_symbol
            )
            or (review.expected_footprint is not None and expected[1] != review.expected_footprint)
        ):
            raise ValueError(
                f"PCB return and connector review conflict on {review.reference} symbol or footprint"
            )
