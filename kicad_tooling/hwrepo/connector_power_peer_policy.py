"""Validate project-authored board-side connector power peer requirements."""

from collections.abc import Mapping


def validate_power_peer_policy(
    reference: str,
    pin_map: Mapping[str, str],
    peers: Mapping[str, tuple[str, ...]],
    *,
    enabled: bool,
) -> None:
    """Reject ambiguous, unused or self-referential peer requirements."""
    if not peers:
        return
    if not enabled:
        raise ValueError("Named power peers require external power peer checking")
    if len({pin.casefold() for pin in peers}) != len(peers):
        raise ValueError("Power peer pin numbers must be unique")
    mapped = {pin.casefold() for pin in pin_map.values()}
    for pin, references in peers.items():
        if pin.casefold() not in mapped:
            raise ValueError("Power peer requirements must name mapped component pins")
        folded = {item.casefold() for item in references}
        if not references or len(folded) != len(references) or reference.casefold() in folded:
            raise ValueError("Power peer references must be nonempty, unique and external")
        if any("." in item or item.startswith("#") for item in references):
            raise ValueError("Power peers must name physical component references")
