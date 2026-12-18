"""Validate and compare complete authored native net membership."""

from collections.abc import Mapping
from typing import TYPE_CHECKING

from .netlist_contract_models import NetlistContract
from .netlist_pin_assignments import (
    ambiguous_native_pin_spellings,
    ambiguous_native_pins,
    contradictory_native_pins,
)

if TYPE_CHECKING:
    from .pin_connectivity_models import PinRelationshipRule


def validate_exact_net_members(rule: "PinRelationshipRule") -> None:
    """Require an explicit, unique membership set for a common-net rule."""
    if not rule.exact_net_members:
        return
    if rule.topology != "common_net":
        raise ValueError("Exact net members require a common-net relationship")
    members = {pin.casefold() for pin in rule.exact_net_members}
    if len(members) != len(rule.exact_net_members) or any(pin.count(".") != 1 for pin in members):
        raise ValueError("Exact net members must be unique reference.pin identifiers")
    if not {pin.casefold() for pin in (*rule.pins, *rule.required_peer_pins)} <= members:
        raise ValueError("Exact net members must include all required relationship pins")
    if members & {pin.casefold() for pin in rule.forbidden_peer_pins}:
        raise ValueError("Exact net members cannot include forbidden peer pins")
    own = {pin.rpartition(".")[0].casefold() for pin in rule.pins}
    external = {pin for pin in members if pin.rpartition(".")[0] not in own}
    if rule.minimum_external_pins is not None and len(external) < rule.minimum_external_pins:
        raise ValueError("Exact net members cannot satisfy the external pin minimum")
    if rule.minimum_peer_components is not None:
        peer_pins = {pin.casefold() for pin in rule.peer_pins}
        peer_refs = {ref.casefold() for ref in rule.peer_references}
        eligible = {
            pin.rpartition(".")[0]
            for pin in external
            if (not peer_pins or pin in peer_pins)
            and (not peer_refs or pin.rpartition(".")[0] in peer_refs)
        }
        if len(eligible) < rule.minimum_peer_components:
            raise ValueError("Exact net members cannot satisfy the peer component minimum")


def exact_net_member_issues(
    observed: NetlistContract, assignments: Mapping[str, str], members: tuple[str, ...]
) -> tuple[str, ...]:
    """Compare all native electrical net nodes, including same-component pins."""
    if not members or len(set(assignments.values())) != 1:
        return ()
    net = next(iter(assignments.values()))
    actual = {pin.casefold() for pin in observed.nets.get(net, ())}
    expected = {pin.casefold() for pin in members}
    conflicts = actual & (
        contradictory_native_pins(observed)
        | ambiguous_native_pins(observed)
        | ambiguous_native_pin_spellings(observed)
    )
    if actual != expected or conflicts:
        return (
            f"missing={sorted(expected - actual)}, unexpected={sorted(actual - expected)}, contradictory={sorted(conflicts)}",
        )
    return ()


def validate_exact_members_closure(
    rules: tuple["PinRelationshipRule", ...], roots: Mapping[tuple[str, str], tuple[str, str]]
) -> None:
    """Reject exact membership lists excluding guaranteed common-net pins."""
    for rule in rules:
        if not rule.exact_net_members:
            continue
        first = ("pin", rule.pins[0].casefold())
        root = roots.get(first, first)
        permitted = {pin.casefold() for pin in rule.exact_net_members}
        required = {pin for (kind, pin), group in roots.items() if kind == "pin" and group == root}
        if required - permitted:
            raise ValueError(
                f"Exact net members for {rule.id!r} exclude required pins {sorted(required - permitted)}"
            )
