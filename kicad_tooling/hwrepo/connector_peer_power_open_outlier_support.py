"""Shared assignment and anchor evidence for generic power peer reviews."""

from __future__ import annotations

from typing import ClassVar

from .connector_comparison_scope_types import (
    ConnectorComparisonScopes,
    connector_comparison_scopes_by_reference,
)
from .connector_identity import pin_function_is_generic
from .connector_peer_pin_scan import (
    ConnectorPartIdPeerPinGroup,
    scan_connector_part_id_peer_pins,
)
from .design_lint_connector_all_open_candidate_evidence import ConnectorSharedAnchor
from .netlist_contract_models import NetlistContract


class GenericPowerPeerOpenOutlierEvidence:
    """Shared current-source validation for generic power peer open-outliers."""

    __slots__ = ()

    pin_electrical_type: ClassVar[str]
    role_name: ClassVar[str]
    require_shared_anchor: ClassVar[bool] = True
    observed: NetlistContract
    declared_references: tuple[str, ...]
    peer_assignment_groups: ConnectorComparisonScopes | None
    group: ConnectorPartIdPeerPinGroup
    shared_anchors: tuple[ConnectorSharedAnchor, ...]

    def __post_init__(self) -> None:
        object.__setattr__(self, "declared_references", tuple(self.declared_references))
        if self.peer_assignment_groups is not None:
            object.__setattr__(
                self,
                "peer_assignment_groups",
                connector_comparison_scopes_by_reference(self.peer_assignment_groups),
            )
        self.validate_current_source()

    def validate_current_source(self) -> None:
        """Reject stale evidence that no longer matches the current source scan."""
        validate_generic_power_peer_open_outlier_source(
            self.observed,
            self.declared_references,
            self.peer_assignment_groups,
            self.group,
            self.shared_anchors,
            pin_electrical_type=self.pin_electrical_type,
            role_name=self.role_name,
            require_shared_anchor=self.require_shared_anchor,
        )


def partial_open_peer_assignment_state(
    group: ConnectorPartIdPeerPinGroup,
) -> tuple[str, tuple[str, ...], tuple[str, ...]] | None:
    """Return the one exact assigned net and open/assigned peers, if comparable."""
    if any(len(nets) > 1 for nets in group.assignments.values()):
        return None
    assigned = tuple(
        sorted(
            (pin for pin, nets in group.assignments.items() if len(nets) == 1),
            key=lambda item: (item.casefold(), item),
        )
    )
    opened = tuple(
        sorted(
            (pin for pin, nets in group.assignments.items() if not nets),
            key=lambda item: (item.casefold(), item),
        )
    )
    nets = {group.assignments[pin][0] for pin in assigned}
    if not assigned or not opened or len(nets) != 1:
        return None
    return next(iter(nets)), assigned, opened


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


def connector_peer_power_shared_anchors(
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


def validate_generic_power_peer_all_open_source(
    observed: NetlistContract,
    declared_references: tuple[str, ...],
    peer_assignment_groups: ConnectorComparisonScopes | None,
    group: ConnectorPartIdPeerPinGroup,
    shared_anchors: tuple[ConnectorSharedAnchor, ...],
    *,
    pin_electrical_type: str,
    role_name: str,
    require_shared_anchor: bool = True,
) -> None:
    """Validate an all-open generic power pin against the current peer scan."""
    scan = scan_connector_part_id_peer_pins(
        observed,
        declared_references,
        peer_assignment_groups,
    )
    current = tuple(candidate for candidate in scan.pin_groups if candidate == group)
    references = tuple(group.assignments)
    if (
        len(current) != 1
        or group.pin_electrical_type.strip().casefold() != pin_electrical_type
        or not pin_function_is_generic(group.pin_function)
        or any(group.assignments.values())
        or len({symbol.casefold() for symbol in group.symbols}) < 2
        or len(references) < 2
    ):
        raise ValueError(f"Generic {role_name} evidence must match a current all-open peer group")
    expected_anchors = connector_peer_power_shared_anchors(scan.pin_groups, group)
    if shared_anchors != expected_anchors or (bool(expected_anchors) != require_shared_anchor):
        requirement = "a current shared anchor" if require_shared_anchor else "no shared anchor"
        raise ValueError(f"Generic {role_name} evidence must retain {requirement}")


class GenericPowerPeerAllOpenEvidence:
    """Shared current-source lifecycle for generic power peer all-open evidence."""

    __slots__ = ()

    pin_electrical_type: ClassVar[str]
    role_name: ClassVar[str]
    require_shared_anchor: ClassVar[bool] = True
    observed: NetlistContract
    declared_references: tuple[str, ...]
    peer_assignment_groups: ConnectorComparisonScopes | None
    group: ConnectorPartIdPeerPinGroup
    shared_anchors: tuple[ConnectorSharedAnchor, ...]

    def __post_init__(self) -> None:
        object.__setattr__(self, "declared_references", tuple(self.declared_references))
        if self.peer_assignment_groups is not None:
            object.__setattr__(
                self,
                "peer_assignment_groups",
                connector_comparison_scopes_by_reference(self.peer_assignment_groups),
            )
        self.validate_current_source()

    def validate_current_source(self) -> None:
        """Reject all-open evidence that no longer matches the native peer scan."""
        validate_generic_power_peer_all_open_source(
            self.observed,
            self.declared_references,
            self.peer_assignment_groups,
            self.group,
            self.shared_anchors,
            pin_electrical_type=self.pin_electrical_type,
            role_name=self.role_name,
            require_shared_anchor=self.require_shared_anchor,
        )


def validate_generic_power_peer_open_outlier_source(
    observed: NetlistContract,
    declared_references: tuple[str, ...],
    peer_assignment_groups: ConnectorComparisonScopes | None,
    group: ConnectorPartIdPeerPinGroup,
    shared_anchors: tuple[ConnectorSharedAnchor, ...],
    *,
    pin_electrical_type: str,
    role_name: str,
    require_shared_anchor: bool = True,
) -> None:
    """Validate a generic power-pin open-outlier against current peer evidence."""
    scan = scan_connector_part_id_peer_pins(
        observed,
        declared_references,
        peer_assignment_groups,
    )
    current = tuple(candidate for candidate in scan.pin_groups if candidate == group)
    if (
        len(current) != 1
        or group.pin_electrical_type.strip().casefold() != pin_electrical_type
        or not pin_function_is_generic(group.pin_function)
        or len({symbol.casefold() for symbol in group.symbols}) < 2
        or len(group.assignments) < 2
        or partial_open_peer_assignment_state(group) is None
    ):
        raise ValueError(f"Generic {role_name} evidence must match a current mixed-open peer group")
    expected_anchors = connector_peer_power_shared_anchors(scan.pin_groups, group)
    if shared_anchors != expected_anchors or (bool(expected_anchors) != require_shared_anchor):
        requirement = "a current shared anchor" if require_shared_anchor else "no shared anchor"
        raise ValueError(f"Generic {role_name} evidence must retain {requirement}")
