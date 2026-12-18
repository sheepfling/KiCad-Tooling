"""Check named connector power peers against explicit open dispositions."""

from .connector_coverage_models import ConnectorInterfaceReview


def validate_power_peer_dispositions(reviews: tuple[ConnectorInterfaceReview, ...]) -> None:
    """Reject named peer requirements that cannot hold due to reviewed opens."""
    open_pins = {
        f"{review.reference}.{pin}".casefold()
        for review in reviews
        if review.disposition == "interface"
        for pin in review.unconnected_pin_reasons
    }
    for review in reviews:
        if not review.require_external_power_peer:
            continue
        for pin, peers in review.required_power_peer_pins.items():
            source = f"{review.reference}.{pin}"
            if source.casefold() in open_pins:
                raise ValueError(f"Named power peer source {source} is explicitly open")
            unavailable = tuple(peer for peer in peers if peer.casefold() in open_pins)
            if unavailable and (
                review.require_all_power_peer_pins or len(unavailable) == len(peers)
            ):
                raise ValueError(
                    f"Named power peers for {source} conflict with reviewed open contacts: "
                    f"{', '.join(unavailable)}"
                )
