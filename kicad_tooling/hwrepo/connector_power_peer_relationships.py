"""Translate mandatory named power peers into common-net relationships."""

from .connector_coverage_models import ConnectorInterfaceReview
from .pin_connectivity_models import PinRelationshipRule


def mandatory_power_peer_relationships(
    reviews: tuple[ConnectorInterfaceReview, ...],
) -> tuple[PinRelationshipRule, ...]:
    """Only require peers individually when the policy makes them mandatory."""
    rules: list[PinRelationshipRule] = []
    for review in reviews:
        if not review.require_external_power_peer:
            continue
        for index, (pin, peers) in enumerate(sorted(review.required_power_peer_pins.items())):
            if len(peers) != 1 and not review.require_all_power_peer_pins:
                continue
            rules.append(
                PinRelationshipRule(
                    id=f"connector-{review.reference}-power-{index}",
                    basis=review.basis,
                    topology="common_net",
                    pins=(f"{review.reference}.{pin}", *peers),
                )
            )
    return tuple(rules)


def alternative_power_peer_relationships(
    reviews: tuple[ConnectorInterfaceReview, ...],
) -> tuple[tuple[PinRelationshipRule, ...], ...]:
    """Represent one-of peer policies as alternative common-net rules."""
    groups: list[tuple[PinRelationshipRule, ...]] = []
    for review in reviews:
        if not review.require_external_power_peer or review.require_all_power_peer_pins:
            continue
        for index, (pin, peers) in enumerate(sorted(review.required_power_peer_pins.items())):
            if len(peers) < 2:
                continue
            groups.append(
                tuple(
                    PinRelationshipRule(
                        id=f"connector-{review.reference}-alternative-{index}-{choice}",
                        basis=review.basis,
                        topology="common_net",
                        pins=(f"{review.reference}.{pin}", peer),
                    )
                    for choice, peer in enumerate(peers)
                )
            )
    return tuple(groups)
