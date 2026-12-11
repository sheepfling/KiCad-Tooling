"""Typed source projections for serial-peer coverage and endpoint findings."""

from __future__ import annotations

from collections.abc import Set as AbstractSet
from dataclasses import dataclass
from typing import TypeAlias

from .connector_identity import connector_candidate_references
from .design_lint_rule_types import DesignLintRuleId
from .design_lint_types import Candidate, CandidateEvidenceProjection
from .netlist_contract_models import NetlistContract
from .netlist_pin_assignments import netlist_pin_inventory_contains, netlist_pin_net_index
from .serial_participants import (
    SerialPeerRosterContext,
    SerialSignalRole,
    UnmappedSerialPeer,
    is_serial_ic_reference,
    serial_function_role_and_channel,
)
from .serial_peer_reference_types import (
    SerialPeerReferenceReview,
    SerialPeerReferenceScan,
)


@dataclass(frozen=True, slots=True)
class UnmappedSerialPeerFindingEvidence:
    """One discovered endpoint and its authored peer-map scope."""

    peer: UnmappedSerialPeer
    scope: SerialPeerRosterContext


@dataclass(frozen=True, slots=True)
class SerialPeerReferenceFindingEvidence:
    """One review group bound to its full scan and authored peer-map scope."""

    scan: SerialPeerReferenceScan
    review: SerialPeerReferenceReview
    scope: SerialPeerRosterContext

    def __post_init__(self) -> None:
        if not any(candidate is self.review for candidate in self.scan.reviews):
            raise ValueError("Serial reference review must belong to its source scan")


@dataclass(frozen=True, slots=True)
class SerialRoleCollisionEndpoint:
    """One connector or controller UART endpoint retained from the source netlist."""

    reference: str
    pin: str
    function: str
    electrical_type: str


@dataclass(frozen=True, slots=True)
class SerialEndpointRoleCollisionFindingEvidence:
    """A same-role connector/controller pair bound to its exact native netlist."""

    observed: NetlistContract
    connector_endpoint: SerialRoleCollisionEndpoint
    controller_endpoint: SerialRoleCollisionEndpoint
    role: SerialSignalRole
    net: str

    def __post_init__(self) -> None:
        connector_references = {
            reference.casefold() for reference in connector_candidate_references(self.observed)
        }
        if not self._endpoint_matches(
            self.connector_endpoint, connector_references, connector=True
        ):
            raise ValueError("Serial connector endpoint must match its source netlist")
        if not self._endpoint_matches(
            self.controller_endpoint, connector_references, connector=False
        ):
            raise ValueError("Serial controller endpoint must match its source netlist")
        if (
            self.connector_endpoint.reference.casefold()
            == self.controller_endpoint.reference.casefold()
        ):
            raise ValueError("Serial collision endpoints must belong to different components")
        if (
            self._endpoint_role(self.connector_endpoint) != self.role
            or self._endpoint_role(self.controller_endpoint) != self.role
        ):
            raise ValueError("Serial collision role must match both source pin functions")

        assignments = netlist_pin_net_index(self.observed)
        connector_nets = assignments.get(self.connector_endpoint.pin.casefold(), frozenset())
        controller_nets = assignments.get(self.controller_endpoint.pin.casefold(), frozenset())
        if len(connector_nets) != 1 or len(controller_nets) != 1:
            raise ValueError("Serial collision endpoints must have unique source net assignments")
        if any(
            net.casefold() != self.net.casefold() for net in (*connector_nets, *controller_nets)
        ):
            raise ValueError("Serial collision net must match both source assignments")

        exact_net_pins = self.observed.nets.get(self.net, ())
        if len(exact_net_pins) != 2 or {pin.casefold() for pin in exact_net_pins} != {
            self.connector_endpoint.pin.casefold(),
            self.controller_endpoint.pin.casefold(),
        }:
            raise ValueError("Serial collision net must contain exactly the two source endpoints")
        if (
            self.connector_endpoint.electrical_type
            == self.controller_endpoint.electrical_type
            == "output"
        ):
            raise ValueError("Two output endpoints are not a serial role collision candidate")

    def _endpoint_matches(
        self,
        endpoint: SerialRoleCollisionEndpoint,
        connector_references: AbstractSet[str],
        *,
        connector: bool,
    ) -> bool:
        references = {reference.casefold(): reference for reference in self.observed.components}
        canonical_reference = references.get(endpoint.reference.casefold())
        pin_reference, separator, pin_number = endpoint.pin.rpartition(".")
        if (
            canonical_reference != endpoint.reference
            or not separator
            or not pin_number
            or pin_reference.casefold() != endpoint.reference.casefold()
            or netlist_pin_inventory_contains(self.observed, endpoint.pin) is not True
            or endpoint.reference.casefold()
            in {item.casefold() for item in self.observed.dnp_components}
        ):
            return False
        if (endpoint.reference.casefold() in connector_references) != connector:
            return False
        if not connector and not is_serial_ic_reference(endpoint.reference):
            return False

        functions = {
            pin.casefold(): function for pin, function in self.observed.pin_functions.items()
        }
        electrical_types = {
            pin.casefold(): value.strip().casefold()
            for pin, value in self.observed.pin_electrical_types.items()
        }
        if (
            functions.get(endpoint.pin.casefold()) != endpoint.function
            or electrical_types.get(endpoint.pin.casefold()) != endpoint.electrical_type
            or not endpoint.electrical_type
        ):
            return False

        serial_pin_count = sum(
            serial_function_role_and_channel(function) is not None
            for pin, function in self.observed.pin_functions.items()
            if pin.rpartition(".")[0].casefold() == endpoint.reference.casefold()
            and netlist_pin_inventory_contains(self.observed, pin) is True
        )
        return serial_pin_count == 2

    @staticmethod
    def _endpoint_role(endpoint: SerialRoleCollisionEndpoint) -> SerialSignalRole | None:
        identity = serial_function_role_and_channel(endpoint.function)
        return None if identity is None else identity[0]


SerialPeerFindingSource: TypeAlias = (
    UnmappedSerialPeerFindingEvidence
    | SerialPeerReferenceFindingEvidence
    | SerialEndpointRoleCollisionFindingEvidence
)

_UNMAPPED_SERIAL_PEER: DesignLintRuleId = "bus.serial_unmapped_peer"
_SERIAL_PEER_REFERENCE: DesignLintRuleId = "bus.serial_peer_reference_review"
_SERIAL_ENDPOINT_ROLE_COLLISION: DesignLintRuleId = "bus.serial_endpoint_role_collision"


def _project_unmapped_peer(
    source: UnmappedSerialPeerFindingEvidence,
) -> CandidateEvidenceProjection:
    peer = source.peer
    evidence = {
        "interface_channel": (peer.channel,),
        "TX_pins": peer.tx_pins,
        "RX_pins": peer.rx_pins,
        "assigned_signal_pins": peer.signal_assignments,
        "discovery_basis": (peer.discovery_basis,),
        "serial_peer_map_state": (source.scope.state,),
    }
    if source.scope.source_path is not None:
        evidence["electrical_contract_path"] = (source.scope.source_path,)
    if source.scope.source_sha256 is not None:
        evidence["electrical_contract_sha256"] = (source.scope.source_sha256,)
    return CandidateEvidenceProjection(rule_id=_UNMAPPED_SERIAL_PEER, evidence=evidence)


def _project_reference_review(
    source: SerialPeerReferenceFindingEvidence,
) -> CandidateEvidenceProjection:
    peer = source.review
    shared_links = tuple(
        f"{link.net}: {link.output_pin} ({link.output_function}, {link.output_type}) -> "
        f"{link.input_pin} ({link.input_function}, {link.input_type})"
        for link in peer.links
    )
    evidence = {
        "first_component": (peer.first_reference,),
        "second_component": (peer.second_reference,),
        "first_reference_net": (peer.first_reference_domain.net,),
        "first_reference_pin_assignments": tuple(
            f"{item.pin} ({item.function}, {item.electrical_type})={item.net}"
            for item in peer.first_reference_domain.pins
        ),
        "second_reference_net": (peer.second_reference_domain.net,),
        "second_reference_pin_assignments": tuple(
            f"{item.pin} ({item.function}, {item.electrical_type})={item.net}"
            for item in peer.second_reference_domain.pins
        ),
        "serial_peer_map_state": (source.scope.state,),
    }
    if peer.links:
        evidence["shared_serial_pin_assignments"] = shared_links
    if peer.label_links:
        evidence["serial_label_link_assignments"] = tuple(
            f"{link.channel}: TX {link.tx_net} ({link.first_tx_pin}, {link.second_tx_pin}); "
            f"RX {link.rx_net} ({link.first_rx_pin}, {link.second_rx_pin})"
            for link in peer.label_links
        )
        evidence["discovery_basis"] = (
            ("native_pin_function", "net_label") if peer.links else ("net_label",)
        )
    if source.scope.source_path is not None:
        evidence["electrical_contract_path"] = (source.scope.source_path,)
    if source.scope.source_sha256 is not None:
        evidence["electrical_contract_sha256"] = (source.scope.source_sha256,)
    return CandidateEvidenceProjection(rule_id=_SERIAL_PEER_REFERENCE, evidence=evidence)


def _project_endpoint_role_collision(
    source: SerialEndpointRoleCollisionFindingEvidence,
) -> CandidateEvidenceProjection:
    connector = source.connector_endpoint
    controller = source.controller_endpoint
    evidence = {
        "connector": (connector.reference,),
        "controller": (controller.reference,),
        "role": (source.role.upper(),),
        "pins": tuple(sorted((connector.pin, controller.pin), key=str.casefold)),
        "functions": tuple(sorted((connector.function, controller.function), key=str.casefold)),
        "pin_types": tuple(sorted((connector.electrical_type, controller.electrical_type))),
        "net": (source.net,),
    }
    return CandidateEvidenceProjection(rule_id=_SERIAL_ENDPOINT_ROLE_COLLISION, evidence=evidence)


def project_serial_peer_evidence(
    source: SerialPeerFindingSource,
) -> CandidateEvidenceProjection:
    """Project one serial-peer source variant into its existing report fields."""
    if isinstance(source, UnmappedSerialPeerFindingEvidence):
        return _project_unmapped_peer(source)
    if isinstance(source, SerialPeerReferenceFindingEvidence):
        return _project_reference_review(source)
    return _project_endpoint_role_collision(source)


@dataclass(frozen=True, slots=True)
class SerialPeerCandidate(Candidate):
    """Serial-peer candidate retaining its typed scan and authored scope."""

    source_evidence: SerialPeerFindingSource

    @classmethod
    def from_source_evidence(
        cls,
        source_evidence: SerialPeerFindingSource,
        *,
        subject: str,
        message: str,
    ) -> SerialPeerCandidate:
        projection = project_serial_peer_evidence(source_evidence)
        return cls(
            rule_id=projection.rule_id,
            subject=subject,
            message=message,
            evidence=projection.evidence,
            source_evidence=source_evidence,
        )

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = project_serial_peer_evidence(self.source_evidence)
        if self.rule_id != projection.rule_id or self.evidence != projection.evidence:
            raise ValueError("Serial-peer fields must match their typed source projection")
