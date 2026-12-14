"""Review generic power-output pins open across exact-part connector peers."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import ClassVar

from .connector_comparison_scope_types import (
    ConnectorComparisonScopes,
)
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

RULE_ID: DesignLintRuleId = "connector.generic_peer_power_output_all_open"


def _candidate_fields(
    source_evidence: ConnectorGenericPowerOutputAllOpenEvidence,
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
        "generic power-output peer pin is open everywhere"
    )
    message = (
        "Fitted connector symbols with the same reviewed PART_ID share a generic native "
        "power_out pin that is open on every compared peer, while another pin has one "
        "common exact net. Review the approved pinout for intentionally unused contacts "
        "or a missing connection; generic pin names and peer similarity do not identify a "
        "required net or prove that this contact must connect."
    )
    return subject, message, evidence


@dataclass(frozen=True, slots=True)
class ConnectorGenericPowerOutputAllOpenEvidence(GenericPowerPeerAllOpenEvidence):
    """Source projection for one exact PART_ID all-open power-output pin."""

    pin_electrical_type: ClassVar[str] = "power_out"
    role_name: ClassVar[str] = "power-output"
    observed: NetlistContract
    declared_references: tuple[str, ...]
    peer_assignment_groups: ConnectorComparisonScopes | None
    group: ConnectorPartIdPeerPinGroup
    shared_anchors: tuple[ConnectorSharedAnchor, ...]


@dataclass(frozen=True, slots=True)
class ConnectorGenericPowerOutputAllOpenCandidate(ConnectorPeerSourceCandidate):
    """Opt-in review prompt retaining exact peer and common-anchor evidence."""

    source_evidence: ConnectorGenericPowerOutputAllOpenEvidence
    _candidate_rule_id: ClassVar[DesignLintRuleId] = RULE_ID
    _candidate_projection: ClassVar[
        Callable[[ConnectorGenericPowerOutputAllOpenEvidence], ConnectorPeerCandidateFields]
    ] = staticmethod(_candidate_fields)
    _projection_mismatch_error: ClassVar[str] = (
        "Generic power-output candidate must match its current source projection"
    )


def connector_generic_power_output_all_open_candidates(
    observed: NetlistContract,
    declared_references: tuple[str, ...] = (),
    peer_assignment_groups: ConnectorComparisonScopes | None = None,
) -> tuple[Candidate, ...]:
    """Prompt when exact-part connector aliases leave generic power outputs open everywhere."""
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
        ):
            continue
        anchors = connector_peer_power_shared_anchors(scan.pin_groups, group)
        if not anchors:
            continue
        evidence = ConnectorGenericPowerOutputAllOpenEvidence(
            observed=observed,
            declared_references=declared_references,
            peer_assignment_groups=peer_assignment_groups,
            group=group,
            shared_anchors=anchors,
        )
        candidates.append(
            ConnectorGenericPowerOutputAllOpenCandidate.from_source_evidence(evidence)
        )
    return tuple(sorted(candidates, key=lambda item: (item.subject.casefold(), item.subject)))
