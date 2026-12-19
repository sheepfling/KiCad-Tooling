"""Reject authored isolation contradicted by forced net assignments."""

from collections.abc import Mapping, Sequence
from typing import TYPE_CHECKING

from .pin_net_domains import forced_pin_net

if TYPE_CHECKING:
    from .pin_connectivity_models import PinRelationshipRule


def validate_forced_peer_isolation(
    rules: Sequence["PinRelationshipRule"],
    roots: Mapping[tuple[str, str], tuple[str, str]],
    named: Mapping[tuple[str, str], list[str]],
    allowed: Mapping[tuple[str, str], set[str]],
    excluded: Mapping[tuple[str, str], set[str]],
) -> None:
    """Check peers forced onto the same named net through independent rules."""

    for rule in rules:
        for peer in rule.forbidden_peer_pins:
            net = forced_pin_net(peer, roots, named, allowed, excluded)
            if net is not None and any(
                forced_pin_net(pin, roots, named, allowed, excluded) == net for pin in rule.pins
            ):
                raise ValueError(
                    f"Forbidden peer {peer!r} in {rule.id!r} is required on the same net {net!r}"
                )
