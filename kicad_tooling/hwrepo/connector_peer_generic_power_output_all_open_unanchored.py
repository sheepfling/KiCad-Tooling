"""Review unanchored generic power-output pins open across exact-part peers."""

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
    GenericPowerPeerAllOpenEvidence,
    connector_peer_power_shared_anchors,
)
from .connector_peer_source_candidate import (
    ConnectorPeerCandidateFields,
    ConnectorPeerSourceCandidate,
)
from .design_lint_connector_all_open_candidate_evidence import ConnectorSharedAnchor
from .design_lint_rule_types import DesignLintRuleId
from .design_lint_types import Candidate
from .netlist_contract_models import NetlistContract

RULE_ID: DesignLintRuleId = "connector.generic_peer_power_output_all_open_unanchored"


def _candidate_fields(
    source_evidence: ConnectorGenericPowerOutputAllOpenUnanchoredEvidence,
) -> tuple[str, str, dict[str, tuple[str, ...]]]:
    group = source_evidence.group
    evidence: dict[str, tuple[str, ...]] = dict(group.assignments)
    evidence.update(
        {
            "peer_identity_basis": ("part_id",),
            "peer_identity": (group.part_id,),
            "peer_symbols": group.symbols,
            "pin_number": (group.pin_number,),
            "pin_function": (group.pin_function,),
            "pin_electrical_type": ("power_out",),
            "shared_anchor_contacts": (),
            "comparison_anchor": ("none",),
        }
    )
    if group.peer_assignment_group is not None:
        evidence["peer_assignment_group"] = (group.peer_assignment_group,)
        evidence["peer_assignment_basis"] = group.peer_assignment_basis
    subject = (
        f"PART_ID {group.part_id} pin {group.pin_number}: "
        "generic power-output peer pin is open everywhere without a shared anchor"
    )
    message = (
        "Fitted connector symbols with the same reviewed PART_ID share a generic native "
        "power_out pin that is open on every compared peer, and no other pin provides an "
        "exact common-net anchor. Review the approved pinout for intentionally unused "
        "contacts or a missing connection; peer similarity and native pin metadata do not "
        "identify a required net or prove that this contact must connect."
    )
    return subject, message, evidence


@dataclass(frozen=True, slots=True)
class ConnectorGenericPowerOutputAllOpenUnanchoredEvidence(GenericPowerPeerAllOpenEvidence):
    """Current-source projection for one unanchored exact-PART_ID peer group."""

    pin_electrical_type: ClassVar[str] = "power_out"
    role_name: ClassVar[str] = "unanchored power-output"
    require_shared_anchor: ClassVar[bool] = False
    observed: NetlistContract
    declared_references: tuple[str, ...]
    peer_assignment_groups: ConnectorComparisonScopes | None
    group: ConnectorPartIdPeerPinGroup
    shared_anchors: tuple[ConnectorSharedAnchor, ...] = ()


@dataclass(frozen=True, slots=True)
class ConnectorGenericPowerOutputAllOpenUnanchoredCandidate(ConnectorPeerSourceCandidate):
    """Opt-in review prompt retaining unanchored exact-peer evidence."""

    source_evidence: ConnectorGenericPowerOutputAllOpenUnanchoredEvidence
    _candidate_rule_id: ClassVar[DesignLintRuleId] = RULE_ID
    _candidate_projection: ClassVar[
        Callable[
            [ConnectorGenericPowerOutputAllOpenUnanchoredEvidence], ConnectorPeerCandidateFields
        ]
    ] = staticmethod(_candidate_fields)
    _projection_mismatch_error: ClassVar[str] = (
        "Unanchored generic power-output candidate must match its current source projection"
    )


def connector_generic_power_output_all_open_unanchored_candidates(
    observed: NetlistContract,
    declared_references: tuple[str, ...] = (),
    peer_assignment_groups: ConnectorComparisonScopes | None = None,
) -> tuple[Candidate, ...]:
    """Prompt when exact-part peers leave a generic power output open without an anchor."""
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
            or any(group.assignments.values())
            or connector_peer_power_shared_anchors(scan.pin_groups, group)
        ):
            continue
        evidence = ConnectorGenericPowerOutputAllOpenUnanchoredEvidence(
            observed=observed,
            declared_references=declared_references,
            peer_assignment_groups=peer_assignment_groups,
            group=group,
            shared_anchors=(),
        )
        candidates.append(
            ConnectorGenericPowerOutputAllOpenUnanchoredCandidate.from_source_evidence(evidence)
        )
    return tuple(sorted(candidates, key=lambda item: (item.subject.casefold(), item.subject)))
