"""Typed source projections for USB peer-reference candidates."""

from __future__ import annotations

from dataclasses import dataclass

from .design_lint_rule_types import DesignLintRuleId
from .design_lint_types import Candidate, CandidateEvidenceProjection
from .design_lint_usb_data_path_inputs import UsbDataPathCandidateInputs
from .model_primitives import Digest
from .usb_peer_reference_candidate_models import (
    UsbPeerReferenceCandidateSource,
    usb_peer_reference_observation_from_source,
)
from .usb_peer_reference_decision import usb_peer_reference_policy_state
from .usb_peer_reference_models import (
    UsbPeerDataLineCoverage,
    UsbPeerReferencePathCoverageEntry,
)
from .usb_peer_reference_types import (
    UsbPeerDataInlineComponent,
    UsbPeerDataLink,
    UsbPeerDataProtectionShunt,
    UsbPeerDataProtectionShuntPin,
    UsbPeerDataSeriesResistor,
    UsbPeerDataShuntBranch,
    UsbPeerReferenceComponentObservation,
    UsbPeerReferenceReview,
    UsbPeerReferenceScan,
    UsbReferencePinAssignment,
)


@dataclass(frozen=True, slots=True)
class UsbPeerReferenceFindingEvidence:
    """One exact review, its parent scan, and the authored data-path input."""

    scan: UsbPeerReferenceScan
    review: UsbPeerReferenceReview
    data_path: UsbDataPathCandidateInputs

    def __post_init__(self) -> None:
        if not any(review is self.review for review in self.scan.reviews):
            raise ValueError("USB peer review must belong to its source scan")


@dataclass(frozen=True, slots=True)
class UsbPeerReferenceCandidatePresentation:
    """Established candidate subject and cautionary review message."""

    subject: str
    message: str


_USB_PEER_REFERENCE_REVIEW: DesignLintRuleId = "bus.usb_peer_reference_review"


@dataclass(frozen=True, slots=True)
class _UsbPeerDataLineComponents:
    """Named live components reconstructed from one persisted data-line row."""

    series_resistor: UsbPeerDataSeriesResistor | None
    shunt_branches: tuple[UsbPeerDataShuntBranch, ...]
    inline_component: UsbPeerDataInlineComponent | None


def _reference_component_observation(component: UsbPeerReferenceComponentObservation) -> str:
    symbol = component.symbol or "symbol metadata unavailable"
    value = component.value or "value metadata unavailable"
    footprint = component.footprint or "footprint metadata unavailable"
    dnp_state = "listed" if component.dnp_metadata_listed else "not listed"
    assignments = "; ".join(
        f"{pin.pin} (function={pin.function or 'unavailable'}, "
        f"type={pin.electrical_type or 'unavailable'})={pin.net}"
        for pin in component.pin_assignments
    )
    return (
        f"{component.reference}: {symbol}; value={value}; footprint={footprint}; "
        f"DNP metadata={dnp_state}; exact normalized schematic-netlist pin assignments: "
        f"{assignments}"
    )


def usb_peer_reference_candidate_presentation(
    *,
    connector_reference: str,
    phy_reference: str,
    connector_signal_family: str,
    port_group: str | None,
) -> UsbPeerReferenceCandidatePresentation:
    """Build the stable subject and message for a retained USB review candidate."""
    is_superspeed = connector_signal_family.startswith("USB SuperSpeed ")
    subject_signal_label = "USB SuperSpeed" if is_superspeed else "USB"
    message_signal_label = "USB SuperSpeed" if is_superspeed else "USB 2.0 D+/D-"
    topology_description = (
        "one exact direct SuperSpeed complementary pair"
        if is_superspeed
        else "a direct path, one fitted two-pin series resistor, or one exact mapped inline component"
    )
    return UsbPeerReferenceCandidatePresentation(
        subject=(
            f"{connector_reference} / {phy_reference}: {subject_signal_label} reference-domain review"
            + (f" (port {port_group})" if port_group is not None else "")
        ),
        message=(
            f"Supported {message_signal_label} connector-to-PHY paths ({topology_description}) "
            "have separate explicit endpoint reference nets. Review whether this interface "
            "needs a common reference, an explicit bond, or intentional isolation. Pin functions "
            "and the bounded topology only identify a candidate; this prompt does not prove the "
            "required relationship, component behavior, PCB copper, or off-board continuity."
        ),
    )


def project_usb_peer_reference_evidence(
    source: UsbPeerReferenceFindingEvidence,
) -> CandidateEvidenceProjection:
    """Project one source-bound USB peer review into stable finding fields."""
    return _project_usb_peer_reference_review(
        source.review,
        data_map_state=(
            "configured" if source.data_path.authored_map is not None else "not_configured"
        ),
        reference_policy_state=usb_peer_reference_policy_state(
            source.review,
            source.data_path.authored_map,
        ),
        data_map_sha256=source.data_path.map_sha256,
    )


def project_usb_peer_reference_coverage_evidence(
    path: UsbPeerReferencePathCoverageEntry,
    source: UsbPeerReferenceCandidateSource,
    data_map_sha256: Digest | None,
) -> CandidateEvidenceProjection:
    """Project retained USB path and policy rows through the live finding renderer."""
    review = _review_from_coverage(path, source)
    return _project_usb_peer_reference_review(
        review,
        data_map_state="configured" if data_map_sha256 is not None else "not_configured",
        reference_policy_state=source.reference_policy_state,
        data_map_sha256=data_map_sha256,
    )


def _project_usb_peer_reference_review(
    peer: UsbPeerReferenceReview,
    *,
    data_map_state: str,
    reference_policy_state: str,
    data_map_sha256: Digest | None,
) -> CandidateEvidenceProjection:
    """Render stable finding fields from normalized path, map, and policy evidence."""
    is_superspeed = peer.data_link.connector_signal_family.startswith("USB SuperSpeed ")
    positive_link_key = "USB_SuperSpeed_positive_link" if is_superspeed else "USB_D+_link"
    negative_link_key = "USB_SuperSpeed_negative_link" if is_superspeed else "USB_D-_link"

    positive_link = (
        f"{', '.join(peer.data_link.connector_positive_pins)} / "
        f"{', '.join(peer.data_link.phy_positive_pins)}"
    )
    negative_link = (
        f"{', '.join(peer.data_link.connector_negative_pins)} / "
        f"{', '.join(peer.data_link.phy_negative_pins)}"
    )
    if peer.data_link.positive_inline_component is not None:
        positive_link += (
            f"={peer.data_link.connector_positive_net} to "
            f"{peer.data_link.phy_positive_net} through mapped inline component "
            f"{peer.data_link.positive_inline_component.reference}"
        )
    elif peer.data_link.positive_series_resistor is None:
        positive_link += f"={peer.data_link.connector_positive_net}"
    else:
        positive_link += (
            f"={peer.data_link.connector_positive_net} to "
            f"{peer.data_link.phy_positive_net} through "
            f"{peer.data_link.positive_series_resistor.reference}"
        )
    if peer.data_link.negative_inline_component is not None:
        negative_link += (
            f"={peer.data_link.connector_negative_net} to "
            f"{peer.data_link.phy_negative_net} through mapped inline component "
            f"{peer.data_link.negative_inline_component.reference}"
        )
    elif peer.data_link.negative_series_resistor is None:
        negative_link += f"={peer.data_link.connector_negative_net}"
    else:
        negative_link += (
            f"={peer.data_link.connector_negative_net} to "
            f"{peer.data_link.phy_negative_net} through "
            f"{peer.data_link.negative_series_resistor.reference}"
        )

    evidence = {
        "connector": (
            f"{peer.connector_reference}: {peer.connector_symbol}; {peer.connector_footprint}",
        ),
        "phy": (f"{peer.phy_reference}: {peer.phy_symbol}; {peer.phy_footprint}",),
        "connector_reference_net": (peer.connector_reference_net,),
        "connector_reference_pin_assignments": tuple(
            f"{item.pin} ({item.function}, {item.electrical_type})={item.net}"
            for item in peer.connector_reference_pins
        ),
        "phy_reference_net": (peer.phy_reference_net,),
        "phy_reference_pin_assignments": tuple(
            f"{item.pin} ({item.function}, {item.electrical_type})={item.net}"
            for item in peer.phy_reference_pins
        ),
        positive_link_key: (positive_link,),
        negative_link_key: (negative_link,),
        "USB_data_map_state": (data_map_state,),
        "USB_reference_policy_state": (reference_policy_state,),
        "USB_components_with_pins_on_both_reference_nets": (
            tuple(
                _reference_component_observation(item)
                for item in peer.reference_component_observations
            )
            or (
                (
                    "No non-endpoint component has uniquely assigned pins on both endpoint "
                    "reference nets in the normalized schematic netlist."
                ),
            )
        ),
    }
    if is_superspeed:
        evidence["USB_connector_pair_family"] = (peer.data_link.connector_signal_family,)
        evidence["USB_PHY_pair_family"] = (peer.data_link.phy_signal_family,)
    if peer.data_link.port_group is not None:
        evidence["USB_port_group"] = (peer.data_link.port_group,)
    if peer.data_link.positive_shunt_branches:
        evidence["USB_D+_shunt_branches"] = tuple(
            f"{branch.data_pin} ({branch.symbol}) to {branch.reference_pin}={branch.reference_net}"
            for branch in peer.data_link.positive_shunt_branches
        )
    if peer.data_link.negative_shunt_branches:
        evidence["USB_D-_shunt_branches"] = tuple(
            f"{branch.data_pin} ({branch.symbol}) to {branch.reference_pin}={branch.reference_net}"
            for branch in peer.data_link.negative_shunt_branches
        )
    if peer.data_link.protection_shunts:
        evidence["USB_mapped_protection_shunts"] = tuple(
            f"{item.reference} ({item.symbol}; {item.footprint})"
            for item in peer.data_link.protection_shunts
        )
        evidence["USB_mapped_protection_shunt_pin_assignments"] = tuple(
            assignment
            for item in peer.data_link.protection_shunts
            for assignment in item.pin_assignments
        )
    if peer.data_link.positive_series_resistor is not None:
        resistor = peer.data_link.positive_series_resistor
        evidence["USB_D+_series_resistor"] = (
            (
                f"{resistor.reference} ({resistor.symbol}, {resistor.value or 'unspecified'}; "
                f"{resistor.connector_pin}={resistor.connector_net}, "
                f"{resistor.phy_pin}={resistor.phy_net})"
            ),
        )
    if peer.data_link.negative_series_resistor is not None:
        resistor = peer.data_link.negative_series_resistor
        evidence["USB_D-_series_resistor"] = (
            (
                f"{resistor.reference} ({resistor.symbol}, {resistor.value or 'unspecified'}; "
                f"{resistor.connector_pin}={resistor.connector_net}, "
                f"{resistor.phy_pin}={resistor.phy_net})"
            ),
        )
    if peer.data_link.positive_inline_component is not None:
        inline = peer.data_link.positive_inline_component
        evidence["USB_inline_component"] = (
            f"{inline.reference} ({inline.symbol}; {inline.footprint})",
        )
        evidence["USB_inline_component_pin_assignments"] = inline.pin_assignments
    if data_map_sha256 is not None:
        evidence["USB_data_map_sha256"] = (data_map_sha256,)
    return CandidateEvidenceProjection(rule_id=_USB_PEER_REFERENCE_REVIEW, evidence=evidence)


def _review_from_coverage(
    path: UsbPeerReferencePathCoverageEntry,
    source: UsbPeerReferenceCandidateSource,
) -> UsbPeerReferenceReview:
    """Restore the candidate projection input from retained typed report rows."""
    link = path.data_path
    positive = _line_components(link.positive)
    negative = _line_components(link.negative)
    data_link = UsbPeerDataLink(
        connector_positive_pin=link.positive.connector_pins[0],
        phy_positive_pin=link.positive.phy_pins[0],
        connector_positive_net=link.positive.connector_net,
        phy_positive_net=link.positive.phy_net,
        connector_negative_pin=link.negative.connector_pins[0],
        phy_negative_pin=link.negative.phy_pins[0],
        connector_negative_net=link.negative.connector_net,
        phy_negative_net=link.negative.phy_net,
        connector_positive_pins=link.positive.connector_pins,
        phy_positive_pins=link.positive.phy_pins,
        connector_negative_pins=link.negative.connector_pins,
        phy_negative_pins=link.negative.phy_pins,
        positive_shunt_branches=positive.shunt_branches,
        negative_shunt_branches=negative.shunt_branches,
        positive_series_resistor=positive.series_resistor,
        negative_series_resistor=negative.series_resistor,
        positive_inline_component=positive.inline_component,
        negative_inline_component=negative.inline_component,
        protection_shunts=tuple(
            UsbPeerDataProtectionShunt(
                reference=item.reference,
                symbol=item.symbol,
                footprint=item.footprint,
                data_pins=tuple(
                    UsbPeerDataProtectionShuntPin(line=pin.line, pin=pin.pin, net=pin.net)
                    for pin in item.data_pins
                ),
                pin_assignments=item.pin_assignments,
            )
            for item in link.protection_shunts
        ),
        port_group=link.port_group,
        connector_signal_family=link.connector_signal_family,
        phy_signal_family=link.phy_signal_family,
    )
    return UsbPeerReferenceReview(
        connector_reference=path.connector_reference,
        phy_reference=path.phy_reference,
        connector_symbol=path.connector_symbol,
        phy_symbol=path.phy_symbol,
        connector_footprint=path.connector_footprint,
        phy_footprint=path.phy_footprint,
        connector_reference_net=path.connector_reference_net,
        phy_reference_net=path.phy_reference_net,
        connector_reference_pins=tuple(
            UsbReferencePinAssignment(
                pin=item.pin,
                function=item.function,
                electrical_type=item.electrical_type,
                net=item.net,
            )
            for item in path.connector_reference_pins
        ),
        phy_reference_pins=tuple(
            UsbReferencePinAssignment(
                pin=item.pin,
                function=item.function,
                electrical_type=item.electrical_type,
                net=item.net,
            )
            for item in path.phy_reference_pins
        ),
        data_link=data_link,
        reference_component_observations=tuple(
            usb_peer_reference_observation_from_source(item)
            for item in source.reference_component_observations
        ),
    )


def _line_components(
    line: UsbPeerDataLineCoverage,
) -> _UsbPeerDataLineComponents:
    """Convert one persisted data-line row to its live candidate components."""
    resistor = line.series_resistor
    live_resistor = (
        None
        if resistor is None
        else UsbPeerDataSeriesResistor(
            reference=resistor.reference,
            symbol=resistor.symbol,
            footprint=resistor.footprint,
            value=resistor.value,
            connector_pin=resistor.connector_pin,
            phy_pin=resistor.phy_pin,
            connector_net=resistor.connector_net,
            phy_net=resistor.phy_net,
        )
    )
    inline = line.inline_component
    live_inline = (
        None
        if inline is None
        else UsbPeerDataInlineComponent(
            reference=inline.reference,
            symbol=inline.symbol,
            footprint=inline.footprint,
            connector_pin=inline.connector_pin,
            phy_pin=inline.phy_pin,
            connector_net=inline.connector_net,
            phy_net=inline.phy_net,
            pin_assignments=inline.pin_assignments,
        )
    )
    return _UsbPeerDataLineComponents(
        series_resistor=live_resistor,
        shunt_branches=tuple(
            UsbPeerDataShuntBranch(
                data_pin=branch.data_pin,
                reference_pin=branch.reference_pin,
                symbol=branch.symbol,
                data_net=branch.data_net,
                reference_net=branch.reference_net,
            )
            for branch in line.shunt_branches
        ),
        inline_component=live_inline,
    )


@dataclass(frozen=True, slots=True)
class UsbPeerReferenceCandidate(Candidate):
    """USB reference prompt retaining its exact scan, review, and map input."""

    source_evidence: UsbPeerReferenceFindingEvidence

    @classmethod
    def from_source_evidence(
        cls,
        source_evidence: UsbPeerReferenceFindingEvidence,
        *,
        subject: str,
        message: str,
    ) -> UsbPeerReferenceCandidate:
        projection = project_usb_peer_reference_evidence(source_evidence)
        return cls(
            rule_id=projection.rule_id,
            subject=subject,
            message=message,
            evidence=projection.evidence,
            source_evidence=source_evidence,
        )

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = project_usb_peer_reference_evidence(self.source_evidence)
        if self.rule_id != projection.rule_id or self.evidence != projection.evidence:
            raise ValueError("USB peer fields must match their typed source projection")
