"""Review generic power-input pins left open across exact-part connector peers."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import ClassVar

from .connector_comparison_scope_types import (
    ConnectorComparisonScope,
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

RULE_ID: DesignLintRuleId = "connector.generic_peer_power_input_all_open"


def _candidate_fields(
    source_evidence: ConnectorGenericPowerInputAllOpenEvidence,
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
            "pin_electrical_type": ("power_in",),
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
        "generic power-input peer pin is open everywhere"
    )
    message = (
        "Fitted connector symbols with the same reviewed PART_ID share a generic native "
        "power_in pin that is open on every compared peer, while another pin has one "
        "common exact net. Review the approved pinout for intentionally unused contacts "
        "or a missing connection; generic pin names and peer similarity do not identify a "
        "required net or prove that this contact must connect."
    )
    return subject, message, evidence


@dataclass(frozen=True, slots=True)
class ConnectorGenericPowerInputAllOpenEvidence:
    """Source projection for one exact PART_ID all-open power-input pin."""

    observed: NetlistContract
    declared_references: tuple[str, ...]
    peer_assignment_groups: ConnectorComparisonScopes | None
    group: ConnectorPartIdPeerPinGroup
    shared_anchors: tuple[ConnectorSharedAnchor, ...]

    def __post_init__(self) -> None:
        object.__setattr__(self, "declared_references", tuple(self.declared_references))
        if self.peer_assignment_groups is not None:
            frozen = {
                reference: ConnectorComparisonScope(scope.group, scope.basis)
                for reference, scope in self.peer_assignment_groups.items()
            }
            object.__setattr__(
                self,
                "peer_assignment_groups",
                connector_comparison_scopes_by_reference(frozen),
            )
        self.validate_current_source()

    def validate_current_source(self) -> None:
        scan = scan_connector_part_id_peer_pins(
            self.observed,
            self.declared_references,
            self.peer_assignment_groups,
        )
        current = tuple(group for group in scan.pin_groups if group == self.group)
        references = tuple(self.group.assignments)
        if (
            len(current) != 1
            or self.group.pin_electrical_type.strip().casefold() != "power_in"
            or not pin_function_is_generic(self.group.pin_function)
            or any(self.group.assignments.values())
            or len({symbol.casefold() for symbol in self.group.symbols}) < 2
            or len(references) < 2
        ):
            raise ValueError(
                "Generic power-input evidence must match a current all-open peer group"
            )
        expected_anchors = connector_generic_power_input_shared_anchors(
            scan.pin_groups,
            self.group,
        )
        if not expected_anchors or self.shared_anchors != expected_anchors:
            raise ValueError("Generic power-input evidence must retain its current shared anchor")


@dataclass(frozen=True, slots=True)
class ConnectorGenericPowerInputAllOpenCandidate(ConnectorPeerSourceCandidate):
    """Opt-in review prompt retaining exact peer and common-anchor evidence."""

    source_evidence: ConnectorGenericPowerInputAllOpenEvidence
    _candidate_rule_id: ClassVar[DesignLintRuleId] = RULE_ID
    _candidate_projection: ClassVar[
        Callable[[ConnectorGenericPowerInputAllOpenEvidence], ConnectorPeerCandidateFields]
    ] = staticmethod(_candidate_fields)
    _projection_mismatch_error: ClassVar[str] = (
        "Generic power-input candidate must match its current source projection"
    )


def connector_generic_power_input_all_open_candidates(
    observed: NetlistContract,
    declared_references: tuple[str, ...] = (),
    peer_assignment_groups: ConnectorComparisonScopes | None = None,
) -> tuple[Candidate, ...]:
    """Prompt when exact-part connector aliases leave a generic power input open everywhere."""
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
            or any(group.assignments.values())
        ):
            continue
        anchors = connector_generic_power_input_shared_anchors(scan.pin_groups, group)
        if not anchors:
            continue
        evidence = ConnectorGenericPowerInputAllOpenEvidence(
            observed=observed,
            declared_references=declared_references,
            peer_assignment_groups=peer_assignment_groups,
            group=group,
            shared_anchors=anchors,
        )
        candidates.append(ConnectorGenericPowerInputAllOpenCandidate.from_source_evidence(evidence))
    return tuple(sorted(candidates, key=lambda item: (item.subject.casefold(), item.subject)))
