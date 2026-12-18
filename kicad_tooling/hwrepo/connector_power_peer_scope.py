"""Check named board-side power peers against reviewed connector identities."""

from .connector_coverage_models import ConnectorInterfaceReview


def validate_power_peer_scope(reviews: tuple[ConnectorInterfaceReview, ...]) -> None:
    """Reject policies that can only select known connector components."""
    connectors = {review.reference.casefold() for review in reviews}
    for review in reviews:
        if not review.require_external_power_peer:
            continue
        for number, references in review.required_power_peer_components.items():
            if all(reference.casefold() in connectors for reference in references):
                raise ValueError(
                    f"Power peer for {review.reference}.{number} names only reviewed connectors"
                )
        for number, pins in review.required_power_peer_pins.items():
            excluded = tuple(pin for pin in pins if pin.rpartition(".")[0].casefold() in connectors)
            if excluded and (review.require_all_power_peer_pins or len(excluded) == len(pins)):
                raise ValueError(
                    f"Power peer for {review.reference}.{number} names reviewed connector pins: "
                    f"{', '.join(excluded)}"
                )
