"""Reject fanout ceilings contradicted by authored common-net closure."""

from collections.abc import Mapping
from typing import TYPE_CHECKING

from .pin_net_domains import forced_pin_net

if TYPE_CHECKING:
    from .pin_connectivity_models import PinRelationshipRule


def validate_fanout_contracts(
    rules: tuple["PinRelationshipRule", ...],
    roots: Mapping[tuple[str, str], tuple[str, str]],
    named: Mapping[tuple[str, str], list[str]],
    allowed: Mapping[tuple[str, str], set[str]],
    excluded: Mapping[tuple[str, str], set[str]],
) -> None:
    """Use only guaranteed common-net pins when checking authored ceilings."""
    members: dict[tuple[str, str], set[str]] = {}
    for (kind, pin), root in roots.items():
        if kind == "pin":
            members.setdefault(root, set()).add(pin)
    forced: dict[str, set[str]] = {}
    for rule in rules:
        if rule.topology == "unconnected":
            continue
        for pin in (*rule.pins, *rule.required_peer_pins, *rule.exact_net_members):
            net = forced_pin_net(pin, roots, named, allowed, excluded)
            if net is not None:
                forced.setdefault(net, set()).add(pin.casefold())
    for rule in rules:
        if (
            rule.maximum_external_pins is None
            and rule.maximum_external_references is None
            and not rule.allowed_peer_pins
        ):
            continue
        own = {pin.rpartition(".")[0].casefold() for pin in rule.pins}
        permitted = {pin.casefold() for pin in rule.allowed_peer_pins}
        for pin in rule.pins:
            node = ("pin", pin.casefold())
            peers = {
                member
                for member in members.get(roots.get(node, node), set())
                if member.rpartition(".")[0] not in own
            }
            net = forced_pin_net(pin, roots, named, allowed, excluded)
            if net is not None:
                peers.update(
                    peer for peer in forced.get(net, ()) if peer.rpartition(".")[0] not in own
                )
            references = {peer.rpartition(".")[0] for peer in peers}
            if permitted and not peers <= permitted:
                raise ValueError(
                    f"Pin relationship {rule.id!r} excludes guaranteed common-net peers "
                    f"{sorted(peers - permitted)}"
                )
            if (
                rule.maximum_external_pins is not None and len(peers) > rule.maximum_external_pins
            ) or (
                rule.maximum_external_references is not None
                and len(references) > rule.maximum_external_references
            ):
                raise ValueError(
                    f"Pin relationship {rule.id!r} has a conflicting external fanout ceiling"
                )
