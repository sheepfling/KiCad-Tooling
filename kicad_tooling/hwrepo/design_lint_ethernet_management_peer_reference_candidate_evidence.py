"""Source-bound evidence for shared Ethernet management peer references."""

from __future__ import annotations

from dataclasses import dataclass

from .component_peer_pin_findings import component_peer_power_pin_assignment_divergences
from .design_lint_component_peer_candidate_evidence import PeerPowerPinDivergenceEvidence
from .design_lint_rule_types import DesignLintRuleId
from .design_lint_types import Candidate, CandidateEvidenceProjection
from .ethernet_management_peer_reference_scan import (
    EthernetManagementPeerReferenceGroup,
    ethernet_management_peer_reference_groups,
)
from .netlist_contract_models import NetlistContract
from .peer_reference_candidate_suppression import component_peer_review_covers_references

RULE_ID: DesignLintRuleId = "bus.ethernet_management_peer_reference_review"


@dataclass(frozen=True, slots=True)
class EthernetManagementPeerReferenceSourceEvidence:
    """A current management-bus group and the findings used to suppress duplicates."""

    observed: NetlistContract
    group: EthernetManagementPeerReferenceGroup
    component_peer_return_evidence: tuple[PeerPowerPinDivergenceEvidence, ...]
    reviewed_connector_references: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        self.validate_current_source()

    @property
    def participants(self) -> tuple[str, ...]:
        return tuple(peer.reference for peer in self.group.peers)

    @property
    def subject(self) -> str:
        self.validate_current_source()
        return (
            f"MDC {self.group.clock_net} / MDIO {self.group.data_net}: "
            f"{', '.join(self.participants)}"
        )

    def validate_current_source(self) -> None:
        """Rebuild the bus and typed suppression inputs from current native evidence."""
        if self.group not in ethernet_management_peer_reference_groups(self.observed):
            raise ValueError("Ethernet management group must match the current native netlist")

        current_component_peer_return_evidence = tuple(
            PeerPowerPinDivergenceEvidence(divergence=divergence)
            for divergence in component_peer_power_pin_assignment_divergences(
                self.observed,
                self.reviewed_connector_references,
            )
            if divergence.role == "ground/return"
        )
        if any(
            evidence not in current_component_peer_return_evidence
            for evidence in self.component_peer_return_evidence
        ):
            raise ValueError("Component-peer return evidence must match the current native netlist")

        endpoints = tuple((peer.reference, peer.reference_pins) for peer in self.group.peers)
        if component_peer_review_covers_references(
            endpoints,
            self.component_peer_return_evidence,
        ):
            raise ValueError("Component-peer findings already cover this split reference evidence")


def project_ethernet_management_peer_reference_evidence(
    source: EthernetManagementPeerReferenceSourceEvidence,
) -> CandidateEvidenceProjection:
    """Project typed current assignments into the established report fields."""
    source.validate_current_source()
    peers = source.group.peers
    evidence: dict[str, tuple[str, ...]] = {
        "MDC": (source.group.clock_net,),
        "MDIO": (source.group.data_net,),
        "participants": source.participants,
        "management_assignments": tuple(
            f"{peer.reference}: {peer.clock_pin} on {peer.clock_net}; "
            f"{peer.data_pin} on {peer.data_net}"
            for peer in peers
        ),
        "reference_assignments": tuple(
            f"{peer.reference}: "
            + (
                "; ".join(f"{pin.pin} on {pin.net}" for pin in peer.reference_pins)
                if peer.reference_pins
                else "no supported explicit return-pin assignment"
            )
            for peer in peers
        ),
    }
    unavailable = tuple(peer.reference for peer in peers if not peer.reference_pins)
    if unavailable:
        evidence["unavailable_reference_evidence"] = unavailable
    return CandidateEvidenceProjection(rule_id=RULE_ID, evidence=evidence)


@dataclass(frozen=True, slots=True)
class EthernetManagementPeerReferenceCandidate(Candidate):
    """Finding whose report projection remains bound to both source inputs."""

    source_evidence: EthernetManagementPeerReferenceSourceEvidence

    @classmethod
    def from_source_evidence(
        cls,
        source_evidence: EthernetManagementPeerReferenceSourceEvidence,
    ) -> EthernetManagementPeerReferenceCandidate:
        projection = project_ethernet_management_peer_reference_evidence(source_evidence)
        return cls(
            rule_id=projection.rule_id,
            subject=source_evidence.subject,
            message=(
                "Fitted Ethernet management endpoints share the same exact native MDC and "
                "MDIO nets, while explicit return pins span separate nets. Review the "
                "approved common, bonded, or isolated reference policy. Shared management "
                "signals do not prove that return domains must be common, and this check "
                "does not establish a physical return path."
            ),
            evidence=projection.evidence,
            source_evidence=source_evidence,
        )

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = project_ethernet_management_peer_reference_evidence(self.source_evidence)
        if (
            self.rule_id != projection.rule_id
            or self.subject != self.source_evidence.subject
            or self.evidence != projection.evidence
        ):
            raise ValueError("Ethernet management candidate must match its typed source projection")
