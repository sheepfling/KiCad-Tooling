"""Check transitive implications of authored common-net relationships."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Mapping
from typing import TYPE_CHECKING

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
        pins = tuple(("pin", pin.casefold()) for pin in rule.pins)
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
