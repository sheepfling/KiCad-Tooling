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


def validate_power_peer_pin_policy(
    reference: str,
    pin_map: Mapping[str, str],
    peers: Mapping[str, tuple[str, ...]],
    *,
    enabled: bool,
) -> None:
    """Validate exact external reference.pin alternatives for mapped contacts."""
    if not peers:
        return
    if not enabled:
        raise ValueError("Named power peers require external power peer checking")
    if len({pin.casefold() for pin in peers}) != len(peers):
        raise ValueError("Power peer pin numbers must be unique")
    mapped = {pin.casefold() for pin in pin_map.values()}
    for pin, targets in peers.items():
        if pin.casefold() not in mapped or not targets:
            raise ValueError("Power peer pins must name mapped contacts and nonempty alternatives")
        if len({target.casefold() for target in targets}) != len(targets):
            raise ValueError("Power peer pins must be unique")
        for target in targets:
            component, separator, number = target.partition(".")
            if (
                not separator
                or not number
                or "." in number
                or component.casefold() == reference.casefold()
            ):
                raise ValueError("Power peer pins must name external component.pin contacts")


def validate_power_peer_options(
    reference: str,
    pin_map: Mapping[str, str],
    components: Mapping[str, tuple[str, ...]],
    pins: Mapping[str, tuple[str, ...]],
    *,
    enabled: bool,
    all_pins: bool,
    require_named: bool = False,
) -> None:
    """Validate the same power policy at project and report boundaries."""
    validate_power_peer_policy(reference, pin_map, components, enabled=enabled)
    validate_power_peer_pin_policy(reference, pin_map, pins, enabled=enabled)
    if require_named and (not enabled or not (components or pins)):
        raise ValueError("Named power role coverage requires enabled and named power peers")
    if all_pins and not pins:
        raise ValueError("All-pin power peer policy requires exact peer pins")
    if {pin.casefold() for pin in pins} & {pin.casefold() for pin in components}:
        raise ValueError("Choose component or exact-pin peers for each contact")


def validate_connector_pin_map(pin_map: Mapping[str, str]) -> None:
    """Reject case-ambiguous interface or component contact identities."""
    for label, pins in (("interface", pin_map.keys()), ("component", pin_map.values())):
        folded = {pin.casefold() for pin in pins}
        if len(folded) != len(pin_map):
            raise ValueError(f"Connector {label} pin numbers must be unique ignoring case")
