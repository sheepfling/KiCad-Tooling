"""Check transitive implications of authored common-net relationships."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Mapping
from typing import TYPE_CHECKING

from .pin_cardinality_contracts import validate_cardinality_contracts
from .pin_exact_net_members import validate_exact_members_closure
from .pin_fanout_contracts import validate_fanout_contracts
from .pin_forbidden_contracts import validate_forced_peer_isolation

if TYPE_CHECKING:
    from .pin_connectivity_models import PinRelationshipRule


def validate_pin_relationship_closure(
    rules: tuple[PinRelationshipRule, ...], fixed_nets: Mapping[str, str] | None = None
) -> None:
    """Reject incompatible net names or separation after common-net closure."""
    edges: dict[tuple[str, str], set[tuple[str, str]]] = defaultdict(set)

    def connect(first: tuple[str, str], second: tuple[str, str]) -> None:
        edges[first].add(second)
        edges[second].add(first)

    fixed = {pin.casefold(): net for pin, net in (fixed_nets or {}).items()}
    for pin, net in fixed.items():
        connect(("pin", pin.casefold()), ("net", net))

    for rule in rules:
        if rule.topology == "unconnected":
            assigned = tuple(sorted(pin for pin in rule.pins if pin.casefold() in fixed))
            if assigned:
                raise ValueError(
                    f"Unconnected pin relationship {rule.id!r} conflicts with assigned pins {assigned}"
                )
        if rule.topology != "common_net":
            continue
        pins = tuple(
            ("pin", pin.casefold())
            for pin in (*rule.pins, *rule.required_peer_pins, *rule.exact_net_members)
        )
        for pin in pins[1:]:
            connect(pins[0], pin)
        if rule.net is not None:
            connect(pins[0], ("net", rule.net))

    roots: dict[tuple[str, str], tuple[str, str]] = {}
    for node in sorted(edges):
        if node in roots:
            continue
        pending = [node]
        while pending:
            current = pending.pop()
            if current in roots:
                continue
            roots[current] = node
            pending.extend(edges[current] - roots.keys())

    named: dict[tuple[str, str], list[str]] = defaultdict(list)
    for (kind, name), root in roots.items():
        if kind == "net":
            named[root].append(name)
    for names in named.values():
        if len(names) > 1:
            raise ValueError(
                f"Common-net pin relationships conflict on exact net names {sorted(names)}"
            )

    assigned_roots = {
        roots.get(("pin", pin.casefold()), ("pin", pin.casefold()))
        for rule in rules
        if rule.topology != "unconnected"
        for pin in (*rule.pins, *rule.required_peer_pins)
    }
    for rule in rules:
        for pin in rule.forbidden_peer_pins:
            other = ("pin", pin.casefold())
            other_root = roots.get(other, other)
            if any(
                roots.get(("pin", own.casefold()), ("pin", own.casefold())) == other_root
                for own in rule.pins
            ):
                raise ValueError(
                    f"Forbidden peer {pin!r} in {rule.id!r} is required on the same net"
                )
    for rule in rules:
        if rule.topology == "unconnected":
            for pin in rule.pins:
                node = ("pin", pin.casefold())
                if roots.get(node, node) in assigned_roots:
                    raise ValueError(
                        f"Unconnected pin {pin!r} in {rule.id!r} is also required connected"
                    )

    for rule in rules:
        if rule.topology != "separate_nets":
            continue
        seen: dict[tuple[str, str], str] = {}
        for pin in rule.pins:
            node = ("pin", pin.casefold())
            root = roots.get(node, node)
            if root in seen:
                raise ValueError(
                    f"Pin relationship {rule.id!r} conflicts with common-net relationships: "
                    f"{seen[root]} and {pin} must share a net."
                )
            seen[root] = pin

    for rule in rules:
        if not rule.forbidden_nets:
            continue
        for pin in rule.pins:
            root = roots.get(("pin", pin.casefold()))
            if root is not None:
                excluded = set(named.get(root, ())) & set(rule.forbidden_nets)
                if excluded:
                    raise ValueError(
                        f"Assigned pin {pin!r} in {rule.id!r} is required on forbidden nets "
                        f"{sorted(excluded)}"
                    )

    allowed_by_root: dict[tuple[str, str], set[str]] = {}
    excluded_by_root: dict[tuple[str, str], set[str]] = defaultdict(set)
    for rule in rules:
        if not rule.allowed_nets and not rule.forbidden_nets:
            continue
        for pin in rule.pins:
            node = ("pin", pin.casefold())
            root = roots.get(node, node)
            if rule.allowed_nets:
                allowed = set(rule.allowed_nets)
                if root in allowed_by_root:
                    allowed &= allowed_by_root[root]
                allowed_by_root[root] = allowed
            excluded_by_root[root].update(rule.forbidden_nets)
    for root, allowed in allowed_by_root.items():
        candidates = allowed - excluded_by_root[root]
        named_nets = set(named.get(root, ()))
        if not candidates or (named_nets and not named_nets <= candidates):
            raise ValueError("Assigned pin relationships have conflicting allowed nets")

    validate_fanout_contracts(rules, roots, named, allowed_by_root, excluded_by_root)
    validate_exact_members_closure(rules, roots, named, allowed_by_root, excluded_by_root)
    validate_forced_peer_isolation(rules, roots, named, allowed_by_root, excluded_by_root)
    validate_cardinality_contracts(rules, roots, named, allowed_by_root, excluded_by_root)

    for rule in rules:
        if rule.topology != "separate_nets":
            continue
        choices: list[set[str] | None] = []
        seen_roots: dict[tuple[str, str], str] = {}
        for pin in rule.pins:
            node = ("pin", pin.casefold())
            root = roots.get(node, node)
            if root in seen_roots:
                raise ValueError(
                    f"Pin relationship {rule.id!r} conflicts with common-net relationships: "
                    f"{seen_roots[root]} and {pin} must share a net"
                )
            seen_roots[root] = pin
            named_nets = named.get(root, ())
            allowed = allowed_by_root.get(root)
            if named_nets:
                choices.append(set(named_nets))
            elif allowed is not None:
                choices.append(allowed - excluded_by_root[root])
            else:
                # An unrestricted pin can use a fresh net and cannot prevent separation.
                choices.append(None)
        if not distinct_net_choices_possible(choices):
            raise ValueError(
                f"Separate-net relationship {rule.id!r} cannot assign distinct nets "
                "within the reviewed allowed nets"
            )


def distinct_net_choices_possible(choices: list[set[str] | None]) -> bool:
    """Find a distinct net for every finite set using augmenting paths."""
    owners: dict[str, int] = {}

    def assign(index: int, visited: set[str]) -> bool:
        candidates = choices[index]
        if candidates is None:
            return True
        for net in sorted(candidates - visited):
            visited.add(net)
            owner = owners.get(net)
            if owner is None or assign(owner, visited):
                owners[net] = index
                return True
        return False

    return all(assign(index, set()) for index in range(len(choices)))
