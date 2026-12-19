"""Resolve net names forced by authored pin-domain constraints."""

from collections.abc import Mapping


def forced_pin_net(
    pin: str,
    roots: Mapping[tuple[str, str], tuple[str, str]],
    named: Mapping[tuple[str, str], list[str]],
    allowed: Mapping[tuple[str, str], set[str]],
    excluded: Mapping[tuple[str, str], set[str]],
) -> str | None:
    """Return a unique required net, or None when the name remains open."""
    node = ("pin", pin.casefold())
    root = roots.get(node, node)
    candidates = set(named.get(root, ())) if named.get(root) else allowed.get(root)
    if candidates is not None:
        candidates = candidates - excluded.get(root, set())
        if len(candidates) == 1:
            return next(iter(candidates))
    return None
