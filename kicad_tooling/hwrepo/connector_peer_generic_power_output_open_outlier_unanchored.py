"""Review partial generic power-output opens without a connector peer anchor."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import ClassVar

from .connector_comparison_scope_types import ConnectorComparisonScopes
from .connector_identity import pin_function_is_generic
from .connector_peer_pin_scan import (
    ConnectorPartIdPeerPinGroup,
    scan_connector_part_id_peer_pins,
)
from .connector_peer_power_open_outlier_support import (
    GenericPowerPeerOpenOutlierEvidence,
    connector_peer_power_shared_anchors,
    partial_open_peer_assignment_state,
)
from .connector_peer_source_candidate import (
    ConnectorPeerCandidateFields,
    ConnectorPeerSourceCandidate,
)
from .design_lint_connector_all_open_candidate_evidence import ConnectorSharedAnchor
from .design_lint_rule_types import DesignLintRuleId
from .design_lint_types import Candidate
from .netlist_contract_models import NetlistContract

RULE_ID: DesignLintRuleId = "connector.generic_peer_power_output_open_outlier_unanchored"


def _candidate_fields(
    source_evidence: ConnectorGenericPowerOutputOpenOutlierUnanchoredEvidence,
) -> tuple[str, str, dict[str, tuple[str, ...]]]:
    group = source_evidence.group
    assignment_state = partial_open_peer_assignment_state(group)
    if assignment_state is None:
        raise ValueError("Generic power-output evidence requires assigned and open peers")
    assigned_net, assigned_pins, open_pins = assignment_state
    evidence: dict[str, tuple[str, ...]] = dict(group.assignments)
    evidence.update(
        {
            "peer_identity_basis": ("part_id",),
            "peer_identity": (group.part_id,),
            "peer_symbols": group.symbols,
            "pin_number": (group.pin_number,),
            "pin_function": (group.pin_function,),
            "pin_electrical_type": ("power_out",),
            "assigned_net": (assigned_net,),
            "assigned_peer_pins": assigned_pins,
            "open_peer_pins": open_pins,
            "shared_anchor_contacts": (),
            "comparison_anchor": ("none",),
        }
    )
    if group.peer_assignment_group is not None:
        evidence["peer_assignment_group"] = (group.peer_assignment_group,)
        evidence["peer_assignment_basis"] = group.peer_assignment_basis
    subject = (
        f"PART_ID {group.part_id} pin {group.pin_number}: "
        "generic power-output peer pin is open on some aliases without an anchor"
    )
    message = (
        "Fitted connector symbols with the same reviewed PART_ID share a generic native "
        "power_out pin that is assigned to one exact net on some peers and left open on "
        "others, with no separate pin providing an exact common-net anchor. Review the "
        "approved pinout for an intentionally unused contact or a missing connection. "
        "This grouped cue complements the per-pin open-power review; peer similarity does "
        "not establish that the open contact must connect or use the assigned net."
    )
    return subject, message, evidence


@dataclass(frozen=True, slots=True)
class ConnectorGenericPowerOutputOpenOutlierUnanchoredEvidence(GenericPowerPeerOpenOutlierEvidence):
    """Current source projection for one unanchored mixed-open peer group."""

    pin_electrical_type: ClassVar[str] = "power_out"
    role_name: ClassVar[str] = "unanchored power-output"
    require_shared_anchor: ClassVar[bool] = False
    observed: NetlistContract
    declared_references: tuple[str, ...]
    peer_assignment_groups: ConnectorComparisonScopes | None
    group: ConnectorPartIdPeerPinGroup
    shared_anchors: tuple[ConnectorSharedAnchor, ...]


@dataclass(frozen=True, slots=True)
class ConnectorGenericPowerOutputOpenOutlierUnanchoredCandidate(ConnectorPeerSourceCandidate):
    """Opt-in review prompt with exact assigned/open peer evidence."""

    source_evidence: ConnectorGenericPowerOutputOpenOutlierUnanchoredEvidence
    _candidate_rule_id: ClassVar[DesignLintRuleId] = RULE_ID
    _candidate_projection: ClassVar[
        Callable[
            [ConnectorGenericPowerOutputOpenOutlierUnanchoredEvidence],
            ConnectorPeerCandidateFields,
        ]
    ] = staticmethod(_candidate_fields)
    _projection_mismatch_error: ClassVar[str] = (
        "Unanchored generic power-output candidate must match its current source projection"
    )


def connector_generic_power_output_open_outlier_unanchored_candidates(
    observed: NetlistContract,
    declared_references: tuple[str, ...] = (),
    peer_assignment_groups: ConnectorComparisonScopes | None = None,
) -> tuple[Candidate, ...]:
    """Prompt on partial generic power-output opens with no shared peer anchor."""
    scan = scan_connector_part_id_peer_pins(
        observed,
        declared_references,
        peer_assignment_groups,
    )
    candidates: list[Candidate] = []
    for group in scan.pin_groups:
        if (
            group.pin_electrical_type.strip().casefold() != "power_out"
            or not pin_function_is_generic(group.pin_function)
            or partial_open_peer_assignment_state(group) is None
            or connector_peer_power_shared_anchors(scan.pin_groups, group)
        ):
            continue
        evidence = ConnectorGenericPowerOutputOpenOutlierUnanchoredEvidence(
            observed=observed,
            declared_references=declared_references,
            peer_assignment_groups=peer_assignment_groups,
            group=group,
            shared_anchors=(),
        )
        candidates.append(
            ConnectorGenericPowerOutputOpenOutlierUnanchoredCandidate.from_source_evidence(evidence)
        )
    return tuple(sorted(candidates, key=lambda item: (item.subject.casefold(), item.subject)))
