"""Review partial opens on generic power-input connector peer pins."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import ClassVar

from .connector_comparison_scope_types import (
    ConnectorComparisonScopes,
    connector_comparison_scopes_by_reference,
)
from .connector_identity import pin_function_is_generic
from .connector_peer_generic_power_input_anchors import (
    connector_generic_power_input_shared_anchors,
)
from .connector_peer_pin_scan import (
    ConnectorPartIdPeerPinGroup,
    scan_connector_part_id_peer_pins,
)
from .connector_peer_source_candidate import (
    ConnectorPeerCandidateFields,
    ConnectorPeerSourceCandidate,
)
from .design_lint_connector_all_open_candidate_evidence import ConnectorSharedAnchor
from .design_lint_rule_types import DesignLintRuleId
from .design_lint_types import Candidate
from .netlist_contract_models import NetlistContract

RULE_ID: DesignLintRuleId = "connector.generic_peer_power_input_open_outlier"


def _assignment_state(
    group: ConnectorPartIdPeerPinGroup,
) -> tuple[str, tuple[str, ...], tuple[str, ...]] | None:
    """Accept open peers and a single exact net shared by all assigned peers."""
    if any(len(nets) > 1 for nets in group.assignments.values()):
        return None
    assigned = tuple(pin for pin, nets in group.assignments.items() if len(nets) == 1)
    opened = tuple(pin for pin, nets in group.assignments.items() if not nets)
    nets = {group.assignments[pin][0] for pin in assigned}
    if not assigned or not opened or len(nets) != 1:
        return None
    return next(iter(nets)), assigned, opened


def _candidate_fields(
    source_evidence: ConnectorGenericPowerInputOpenOutlierEvidence,
) -> tuple[str, str, dict[str, tuple[str, ...]]]:
    group = source_evidence.group
    assignment_state = _assignment_state(group)
    if assignment_state is None:
        raise ValueError("Generic power-input evidence requires one assigned net and open peers")
    assigned_net, assigned_pins, open_pins = assignment_state
    evidence: dict[str, tuple[str, ...]] = dict(group.assignments)
    evidence.update(
        {
            "peer_identity_basis": ("part_id",),
            "peer_identity": (group.part_id,),
            "peer_symbols": group.symbols,
            "pin_number": (group.pin_number,),
            "pin_function": (group.pin_function,),
            "pin_electrical_type": ("power_in",),
            "assigned_net": (assigned_net,),
            "assigned_peer_pins": assigned_pins,
            "open_peer_pins": open_pins,
            "shared_anchor_contacts": tuple(
                anchor.display for anchor in source_evidence.shared_anchors
            ),
        }
    )
    if group.peer_assignment_group is not None:
        evidence["peer_assignment_group"] = (group.peer_assignment_group,)
        evidence["peer_assignment_basis"] = group.peer_assignment_basis
    subject = (
        f"PART_ID {group.part_id} pin {group.pin_number}: "
        "generic power-input peer pin is open on some aliases"
    )
    message = (
        "Fitted connector symbols with the same reviewed PART_ID share a generic native "
        "power_in pin that is assigned to one exact net on some peers and left open on "
        "others, while a different pin is common across the peer group. Review the approved "
        "pinout for an intentionally unused contact or a missing connection; peer similarity "
        "does not establish that the open contact must be connected or share the assigned net."
    )
    return subject, message, evidence


@dataclass(frozen=True, slots=True)
class ConnectorGenericPowerInputOpenOutlierEvidence:
    """Current source projection for one mixed-open generic power-input peer pin."""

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
        scan = scan_connector_part_id_peer_pins(
            self.observed,
            self.declared_references,
            self.peer_assignment_groups,
        )
        current = tuple(group for group in scan.pin_groups if group == self.group)
        if (
            len(current) != 1
            or self.group.pin_electrical_type.strip().casefold() != "power_in"
            or not pin_function_is_generic(self.group.pin_function)
            or len({symbol.casefold() for symbol in self.group.symbols}) < 2
            or len(self.group.assignments) < 2
            or _assignment_state(self.group) is None
        ):
            raise ValueError(
                "Generic power-input evidence must match a current mixed-open peer group"
            )
        expected_anchors = connector_generic_power_input_shared_anchors(
            scan.pin_groups,
            self.group,
        )
        if not expected_anchors or self.shared_anchors != expected_anchors:
            raise ValueError("Generic power-input evidence must retain its current shared anchor")


@dataclass(frozen=True, slots=True)
class ConnectorGenericPowerInputOpenOutlierCandidate(ConnectorPeerSourceCandidate):
    """Opt-in peer review prompt with exact assigned/open pin evidence."""

    source_evidence: ConnectorGenericPowerInputOpenOutlierEvidence
    _candidate_rule_id: ClassVar[DesignLintRuleId] = RULE_ID
    _candidate_projection: ClassVar[
        Callable[[ConnectorGenericPowerInputOpenOutlierEvidence], ConnectorPeerCandidateFields]
    ] = staticmethod(_candidate_fields)
    _projection_mismatch_error: ClassVar[str] = (
        "Generic power-input candidate must match its current source projection"
    )


def connector_generic_power_input_open_outlier_candidates(
    observed: NetlistContract,
    declared_references: tuple[str, ...] = (),
    peer_assignment_groups: ConnectorComparisonScopes | None = None,
) -> tuple[Candidate, ...]:
    """Prompt when exact-part peers share an anchored generic power-input open outlier."""
    scan = scan_connector_part_id_peer_pins(
        observed,
        declared_references,
        peer_assignment_groups,
    )
    candidates: list[Candidate] = []
    for group in scan.pin_groups:
        if (
            group.pin_electrical_type.strip().casefold() != "power_in"
            or not pin_function_is_generic(group.pin_function)
            or _assignment_state(group) is None
        ):
            continue
        anchors = connector_generic_power_input_shared_anchors(scan.pin_groups, group)
        if not anchors:
            continue
        evidence = ConnectorGenericPowerInputOpenOutlierEvidence(
            observed=observed,
            declared_references=declared_references,
            peer_assignment_groups=peer_assignment_groups,
            group=group,
            shared_anchors=anchors,
        )
        candidates.append(
            ConnectorGenericPowerInputOpenOutlierCandidate.from_source_evidence(evidence)
        )
    return tuple(sorted(candidates, key=lambda item: (item.subject.casefold(), item.subject)))
