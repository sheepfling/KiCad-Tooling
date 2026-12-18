"""Validate and evaluate exact external pin allowlists."""

from collections.abc import Mapping
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .pin_connectivity_models import PinRelationshipRule


def validate_allowed_peers(rule: "PinRelationshipRule") -> None:
    """Reject ambiguous or contradictory external pin allowlists."""
    if not rule.allowed_peer_pins:
        return
    if rule.topology not in {"assigned", "common_net"}:
        raise ValueError("Allowed peer pins require assigned or common-net rules")
    allowed = {pin.casefold() for pin in rule.allowed_peer_pins}
    own = {pin.rpartition(".")[0].casefold() for pin in rule.pins}
    if len(allowed) != len(rule.allowed_peer_pins) or any(
        pin.count(".") != 1 or pin.rpartition(".")[0] in own for pin in allowed
    ):
        raise ValueError("Allowed peer pins must be unique external reference.pin identifiers")
    if not {pin.casefold() for pin in rule.required_peer_pins} <= allowed:
        raise ValueError("Required peer pins must be within the allowed peer pins")
    if allowed & {pin.casefold() for pin in rule.forbidden_peer_pins}:
        raise ValueError("Allowed and forbidden peer pins must be disjoint")
    if rule.peer_pins or rule.peer_references:
        raise ValueError("Allowed peer pins cannot be combined with peer filters")
    if rule.minimum_peer_components is not None and rule.minimum_peer_components > len(
        {pin.rpartition(".")[0] for pin in allowed}
    ):
        raise ValueError("Peer minimum exceeds the allowed peer component inventory")


def unexpected_allowed_peers(
    index: Mapping[str, set[tuple[str, str]]],
    assignments: Mapping[str, str],
    rule_pins: tuple[str, ...],
    allowed: tuple[str, ...],
) -> tuple[str, ...]:
    """Report fitted external pins outside the authored allowlist."""
    if not allowed:
        return ()
    own = {pin.rpartition(".")[0].casefold() for pin in rule_pins}
    permitted = {pin.casefold() for pin in allowed}
    return tuple(
        f"{pin} on {net} reaches unapproved pins {sorted(unexpected)}"
        for pin, net in sorted(assignments.items())
        if (unexpected := {peer for ref, peer in index.get(net, ()) if ref not in own} - permitted)
    )
