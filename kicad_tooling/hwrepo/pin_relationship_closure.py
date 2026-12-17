"""Check transitive implications of authored common-net relationships."""

from __future__ import annotations

from collections import defaultdict
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .pin_connectivity_models import PinRelationshipRule


def validate_pin_relationship_closure(rules: tuple[PinRelationshipRule, ...]) -> None:
    """Reject incompatible net names or separation after common-net closure."""
    edges: dict[tuple[str, str], set[tuple[str, str]]] = defaultdict(set)

    def connect(first: tuple[str, str], second: tuple[str, str]) -> None:
        edges[first].add(second)
        edges[second].add(first)

    for rule in rules:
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
