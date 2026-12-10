"""Source-bound evidence for crossed USB connector-to-PHY data pairs."""

from __future__ import annotations

from collections.abc import Mapping
from collections.abc import Set as AbstractSet
from dataclasses import dataclass

from .bus_signal_pairs import usb_data_function_identity
from .connector_identity import connector_candidate_references
from .design_lint_rule_types import DesignLintRuleId
from .design_lint_types import Candidate, CandidateEvidenceProjection
from .model_primitives import Digest
from .netlist_contract_models import NetlistContract
from .usb_data_path_models import UsbDataPathMap
from .usb_peer_endpoint_analysis import IC_REFERENCE, pin_net_index, usb_endpoint
from .usb_peer_path_analysis import d_designated_shunt_branches
from .usb_peer_reference_types import UsbEndpoint, UsbPeerDataShuntBranch

USB_PEER_DATA_PAIR_CROSSED_RULE_ID: DesignLintRuleId = "bus.usb_peer_data_pair_crossed"


def usb_data_path_map_matches_peer_pair(
    path_map: UsbDataPathMap | None,
    connector_reference: str,
    phy_reference: str,
    port_group: str | None,
) -> bool:
    """Return whether authored USB path scope owns this exact endpoint pair."""
    if path_map is None:
        return False
    return any(
        item.connector_reference.casefold() == connector_reference.casefold()
        and item.phy_reference.casefold() == phy_reference.casefold()
        and item.data_port_group == port_group
        for item in path_map.interfaces
    )


def usb_peer_data_crossing_shunts(
    connector_pins: tuple[str, ...],
    phy_pins: tuple[str, ...],
    net: str,
    endpoint_reference_nets: AbstractSet[str],
    net_members: Mapping[str, AbstractSet[str]],
    observed: NetlistContract,
) -> tuple[UsbPeerDataShuntBranch, ...] | None:
    """Return supported D-designated branches for one crossed data net."""
    endpoint_pins = {pin.casefold() for pin in (*connector_pins, *phy_pins)}
    members = net_members.get(net.casefold(), set())
    if not endpoint_pins <= members:
        return None
    return d_designated_shunt_branches(
        observed,
        net,
        members - endpoint_pins,
        endpoint_reference_nets,
    )


def _require_current_endpoint(
    endpoint: UsbEndpoint,
    observed: NetlistContract,
    declared_connector_references: tuple[str, ...],
    *,
    connector: bool,
) -> None:
    connector_references = connector_candidate_references(
        observed,
        declared_connector_references,
    )
    connector_keys = {reference.casefold() for reference in connector_references}
    reference_key = endpoint.reference.casefold()
    if connector:
        if reference_key not in connector_keys:
            raise ValueError("USB connector endpoint must remain in the declared source scope")
    elif reference_key in connector_keys or IC_REFERENCE.fullmatch(endpoint.reference) is None:
        raise ValueError("USB PHY endpoint must remain a non-connector U/IC source component")

    assignments = pin_net_index(observed)
    current = usb_endpoint(
        endpoint.reference,
        observed,
        connector=connector,
        assignments=assignments,
    )
    if endpoint not in current:
        raise ValueError("USB peer endpoint must match the current native netlist")


@dataclass(frozen=True, slots=True)
class UsbPeerDataCrossingEvidence:
    """One crossed endpoint pair, its authored scope, and native topology proof."""

    observed: NetlistContract
    netlist_sha256: Digest | None
    path_map: UsbDataPathMap | None
    declared_connector_references: tuple[str, ...]
    connector: UsbEndpoint
    phy: UsbEndpoint
    connector_positive_shunts: tuple[UsbPeerDataShuntBranch, ...]
    connector_negative_shunts: tuple[UsbPeerDataShuntBranch, ...]

    def __post_init__(self) -> None:
        _require_current_endpoint(
            self.connector,
            self.observed,
            self.declared_connector_references,
            connector=True,
        )
        _require_current_endpoint(
            self.phy,
            self.observed,
            self.declared_connector_references,
            connector=False,
        )
        if (
            self.connector.reference.casefold() == self.phy.reference.casefold()
            or self.connector.signal_family != "USB 2.0 data"
            or self.phy.signal_family != "USB 2.0 data"
            or self.connector.port_group != self.phy.port_group
        ):
            raise ValueError("USB crossing evidence requires one matching data endpoint pair")
        if (
            self.connector.positive_net.casefold() != self.phy.negative_net.casefold()
            or self.connector.negative_net.casefold() != self.phy.positive_net.casefold()
        ):
            raise ValueError("USB crossing evidence requires opposite native data-net assignments")
        if usb_data_path_map_matches_peer_pair(
            self.path_map,
            self.connector.reference,
            self.phy.reference,
            self.connector.port_group,
        ):
            raise ValueError("An authored USB data-path map owns this endpoint pair")
        if any(
            usb_data_function_identity(net) is not None
            for net in (self.connector.positive_net, self.connector.negative_net)
        ):
            raise ValueError("Explicit USB D+/D- labels belong to the polarity-label rule")

        reference_nets = {
            self.connector.reference_net.casefold(),
            self.phy.reference_net.casefold(),
        }
        net_members = pin_net_index(self.observed).pin_keys_by_net_key
        positive_shunts = usb_peer_data_crossing_shunts(
            self.connector.positive_pins,
            self.phy.negative_pins,
            self.connector.positive_net,
            reference_nets,
            net_members,
            self.observed,
        )
        negative_shunts = usb_peer_data_crossing_shunts(
            self.connector.negative_pins,
            self.phy.positive_pins,
            self.connector.negative_net,
            reference_nets,
            net_members,
            self.observed,
        )
        if (
            positive_shunts is None
            or negative_shunts is None
            or self.connector_positive_shunts != positive_shunts
            or self.connector_negative_shunts != negative_shunts
        ):
            raise ValueError("USB crossing shunt evidence must match the current native topology")

    @property
    def connector_identity(self) -> str:
        return f"{self.connector.reference}: {self.connector.symbol}; {self.connector.footprint}"

    @property
    def phy_identity(self) -> str:
        return f"{self.phy.reference}: {self.phy.symbol}; {self.phy.footprint}"

    @property
    def subject(self) -> str:
        return f"{self.connector.reference} / {self.phy.reference}: USB 2.0 data pair is crossed"

    @property
    def message(self) -> str:
        return (
            "The connector D+ pins share a native net with PHY D− pins, and connector "
            "D− pins share a net with PHY D+ pins. Review the endpoint pin map and "
            "intended path. Native function names identify a candidate; this check does "
            "not verify physical routing or device behavior."
        )


def project_usb_peer_data_crossing_evidence(
    source: UsbPeerDataCrossingEvidence,
) -> CandidateEvidenceProjection:
    """Project a validated endpoint pair into the established report fields."""
    return CandidateEvidenceProjection(
        rule_id=USB_PEER_DATA_PAIR_CROSSED_RULE_ID,
        evidence={
            "connector": (source.connector_identity,),
            "phy": (source.phy_identity,),
            "connector_positive_pins": source.connector.positive_pins,
            "connector_positive_net": (source.connector.positive_net,),
            "phy_negative_pins": source.phy.negative_pins,
            "connector_negative_pins": source.connector.negative_pins,
            "connector_negative_net": (source.connector.negative_net,),
            "phy_positive_pins": source.phy.positive_pins,
            "connector_reference_net": (source.connector.reference_net,),
            "phy_reference_net": (source.phy.reference_net,),
            "connector_port_group": (source.connector.port_group or "unindexed",),
            "phy_port_group": (source.phy.port_group or "unindexed",),
        },
    )


@dataclass(frozen=True, slots=True)
class UsbPeerDataCrossingCandidate(Candidate):
    """Candidate whose endpoint and topology evidence remain source-bound."""

    source_evidence: UsbPeerDataCrossingEvidence

    @classmethod
    def from_source_evidence(
        cls,
        source_evidence: UsbPeerDataCrossingEvidence,
    ) -> UsbPeerDataCrossingCandidate:
        projection = project_usb_peer_data_crossing_evidence(source_evidence)
        return cls(
            rule_id=projection.rule_id,
            subject=source_evidence.subject,
            message=source_evidence.message,
            evidence=projection.evidence,
            source_evidence=source_evidence,
        )

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = project_usb_peer_data_crossing_evidence(self.source_evidence)
        if (
            self.rule_id != projection.rule_id
            or self.subject != self.source_evidence.subject
            or self.message != self.source_evidence.message
            or self.evidence != projection.evidence
        ):
            raise ValueError("USB crossing candidate fields must match their source projection")
