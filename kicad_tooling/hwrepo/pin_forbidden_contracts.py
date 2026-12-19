"""Reject authored isolation contradicted by forced net assignments."""

from collections.abc import Mapping, Sequence
from typing import TYPE_CHECKING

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

    def forced_net(pin: str) -> str | None:
        node = ("pin", pin.casefold())
        root = roots.get(node, node)
        candidates = set(named.get(root, ())) if named.get(root) else allowed.get(root)
        if candidates is not None:
            candidates = candidates - excluded.get(root, set())
            if len(candidates) == 1:
                return next(iter(candidates))
        return None

    for rule in rules:
        for peer in rule.forbidden_peer_pins:
            net = forced_net(peer)
            if net is not None and any(forced_net(pin) == net for pin in rule.pins):
                raise ValueError(
                    f"Forbidden peer {peer!r} in {rule.id!r} is required on the same net {net!r}"
                )
