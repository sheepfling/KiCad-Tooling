"""Common-net anchors for generic power-input connector peer reviews."""

from __future__ import annotations

from .connector_peer_pin_scan import ConnectorPartIdPeerPinGroup
from .design_lint_connector_all_open_candidate_evidence import ConnectorSharedAnchor


def _peer_scope_key(group: ConnectorPartIdPeerPinGroup) -> tuple[str, str, tuple[str, ...]]:
    references = tuple(
        sorted(
            {pin.rsplit(".", 1)[0].casefold() for pin in group.assignments},
        )
    )
    return (
        group.part_id.strip().casefold(),
        (group.peer_assignment_group or "").casefold(),
        references,
    )


def connector_generic_power_input_shared_anchors(
    groups: tuple[ConnectorPartIdPeerPinGroup, ...],
    target: ConnectorPartIdPeerPinGroup,
) -> tuple[ConnectorSharedAnchor, ...]:
    """Return other pins assigned to one exact net across the same peer scope."""
    target_key = _peer_scope_key(target)
    anchors: list[ConnectorSharedAnchor] = []
    for group in groups:
        if group.pin_number.casefold() == target.pin_number.casefold():
            continue
        if _peer_scope_key(group) != target_key:
            continue
        signatures = tuple(group.assignments.values())
        if not signatures or len(set(signatures)) != 1 or len(signatures[0]) != 1:
            continue
        pins = tuple(sorted(group.assignments, key=lambda item: (item.casefold(), item)))
        anchors.append(ConnectorSharedAnchor(pins=pins, net=signatures[0][0]))
    return tuple(sorted(anchors, key=lambda item: (item.display.casefold(), item.display)))
