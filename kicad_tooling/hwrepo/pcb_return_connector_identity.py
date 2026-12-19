"""Reconcile reviewed connector identity with mapped PCB return components."""

from .connector_coverage_models import ConnectorInterfaceReview
from .pcb_return_path_models import PcbReturnPathsAnalysis


def validate_return_connector_identities(
    returns: PcbReturnPathsAnalysis, reviews: tuple[ConnectorInterfaceReview, ...]
) -> None:
    """Reject conflicting connector and return component metadata."""
    identities: dict[str, tuple[str | None, str]] = {}
    for domain in returns.domains:
        for endpoint in domain.endpoints:
            identity = endpoint.schematic_identity
            identities[endpoint.pad.split(".", 1)[0].casefold()] = (
                identity.symbol if identity is not None else None,
                endpoint.footprint,
            )
        for bond in domain.bonds:
            identity = bond.schematic_identity
            identities[bond.reference.casefold()] = (
                identity.symbol if identity is not None else None,
                bond.footprint,
            )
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
