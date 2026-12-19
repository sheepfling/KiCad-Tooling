"""Validate and compare complete authored native net membership."""

from collections.abc import Mapping
from typing import TYPE_CHECKING

from .casefold_mapping_lookup import casefolded_unique_index
from .netlist_contract_models import NetlistContract
from .netlist_pin_assignments import (
    ambiguous_native_pin_spellings,
    ambiguous_native_pins,
    contradictory_native_pins,
    netlist_pin_net_assignments,
)
from .pin_net_domains import forced_pin_net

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
    components = casefolded_unique_index(observed.components)
    inventories = casefolded_unique_index(observed.component_pin_numbers)
    inventory_refs = {ref.casefold() for ref in observed.component_pin_numbers}
    unknown: set[str] = set()
    for pin in expected:
        ref, _, number = pin.rpartition(".")
        inventory = inventories.get(ref)
        if (
            ref not in components
            or (ref in inventory_refs and inventory is None)
            or (
                inventory is not None
                and (
                    len({n.casefold() for n in inventory}) != len(inventory)
                    or number not in {n.casefold() for n in inventory}
                )
            )
        ):
            unknown.add(pin)
    conflicts = (actual | expected) & (
        contradictory_native_pins(observed)
        | ambiguous_native_pins(observed)
        | {pin for pin, nets in netlist_pin_net_assignments(observed).items() if len(nets) != 1}
        | {
            pin.casefold()
            for pin, kind in observed.pin_electrical_types.items()
            if kind.strip().casefold() == "no_connect"
        }
        | ambiguous_native_pin_spellings(observed)
    )
    if actual != expected or conflicts or unknown:
        return (
            (
                f"missing={sorted(expected - actual)}, unexpected={sorted(actual - expected)}, "
                f"contradictory={sorted(conflicts)}, unknown={sorted(unknown)}"
            ),
        )
    return ()


def validate_exact_members_closure(
    rules: tuple["PinRelationshipRule", ...],
    roots: Mapping[tuple[str, str], tuple[str, str]],
    named: Mapping[tuple[str, str], list[str]],
    allowed: Mapping[tuple[str, str], set[str]],
    excluded: Mapping[tuple[str, str], set[str]],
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
        net = forced_pin_net(rule.pins[0], roots, named, allowed, excluded)
        if net is not None:
            forced = {
                pin.casefold()
                for other in rules
                for pin in (*other.pins, *other.required_peer_pins, *other.exact_net_members)
                if other.topology != "unconnected"
                and forced_pin_net(pin, roots, named, allowed, excluded) == net
            }
            if forced - permitted:
                raise ValueError(
                    f"Exact net members for {rule.id!r} exclude pins forced onto {net!r}: "
                    f"{sorted(forced - permitted)}"
                )
