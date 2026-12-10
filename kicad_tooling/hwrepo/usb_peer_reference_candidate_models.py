"""Typed source supplements for USB peer-reference candidate reports."""

from __future__ import annotations

from pydantic import model_validator

from .model_primitives import Identifier, NetName, Reference, StrictModel
from .usb_peer_reference_decision import UsbPeerReferencePolicyState
from .usb_peer_reference_types import (
    UsbPeerReferenceComponentObservation,
    UsbPeerReferenceComponentPin,
    UsbPeerReferenceReview,
    UsbPeerSignalFamily,
)


class UsbPeerReferenceCandidatePathKey(StrictModel):
    """Stable identity for one report path that produced a USB review candidate."""

    connector_reference: Identifier
    phy_reference: Identifier
    connector_reference_net: NetName
    phy_reference_net: NetName
    connector_signal_family: UsbPeerSignalFamily
    phy_signal_family: UsbPeerSignalFamily
    port_group: str | None

    @property
    def identity(self) -> tuple[str, str, str, str, str, str, str | None]:
        """Return exact source identity, preserving native reference and net spelling."""
        return (
            self.connector_reference,
            self.phy_reference,
            self.connector_reference_net,
            self.phy_reference_net,
            self.connector_signal_family,
            self.phy_signal_family,
            self.port_group,
        )


class UsbPeerReferenceComponentPinObservation(StrictModel):
    """One exact observed pin assignment on a non-endpoint reference component."""

    pin: Reference
    net: NetName
    function: str | None
    electrical_type: str | None


class UsbPeerReferenceComponentObservationSource(StrictModel):
    """Source metadata and complete assigned pins for a component spanning both references."""

    reference: Identifier
    symbol: str | None
    value: str | None
    footprint: str | None
    dnp_metadata_listed: bool
    pin_assignments: tuple[UsbPeerReferenceComponentPinObservation, ...]

    @model_validator(mode="after")
    def assignments_match_component(self) -> UsbPeerReferenceComponentObservationSource:
        if not self.pin_assignments:
            raise ValueError("USB reference component observations require assigned pins")
        pin_keys = tuple(item.pin.casefold() for item in self.pin_assignments)
        if len(set(pin_keys)) != len(pin_keys) or any(
            item.pin.rsplit(".", 1)[0].casefold() != self.reference.casefold()
            for item in self.pin_assignments
        ):
            raise ValueError("USB reference component pins must uniquely belong to the component")
        return self


class UsbPeerReferenceCandidateSource(StrictModel):
    """The candidate-only policy and component observations missing from path coverage."""

    path: UsbPeerReferenceCandidatePathKey
    reference_policy_state: UsbPeerReferencePolicyState
    reference_component_observations: tuple[UsbPeerReferenceComponentObservationSource, ...] = ()

    @model_validator(mode="after")
    def observations_match_path(self) -> UsbPeerReferenceCandidateSource:
        component_keys = tuple(
            item.reference.casefold() for item in self.reference_component_observations
        )
        if len(set(component_keys)) != len(component_keys) or any(
            item.reference.casefold()
            in {self.path.connector_reference.casefold(), self.path.phy_reference.casefold()}
            for item in self.reference_component_observations
        ):
            raise ValueError("USB reference component observations must be unique non-endpoints")
        observed_nets = {
            assignment.net.casefold()
            for item in self.reference_component_observations
            for assignment in item.pin_assignments
        }
        required_nets = {
            self.path.connector_reference_net.casefold(),
            self.path.phy_reference_net.casefold(),
        }
        if self.reference_component_observations and not required_nets <= observed_nets:
            raise ValueError("USB reference component observations must span both endpoint nets")
        if self.path.connector_signal_family.startswith(
            "USB SuperSpeed "
        ) and self.reference_policy_state not in {"no_data_path_map", "USB_2.0_map_not_applicable"}:
            raise ValueError("USB SuperSpeed candidates cannot use a USB 2.0 policy state")
        return self


def usb_peer_reference_candidate_source(
    *,
    path: UsbPeerReferenceCandidatePathKey,
    review: UsbPeerReferenceReview,
    reference_policy_state: UsbPeerReferencePolicyState,
) -> UsbPeerReferenceCandidateSource:
    """Retain candidate-only observations from the live scan in a report model."""
    if path.identity != (
        review.connector_reference,
        review.phy_reference,
        review.connector_reference_net,
        review.phy_reference_net,
        review.data_link.connector_signal_family,
        review.data_link.phy_signal_family,
        review.data_link.port_group,
    ):
        raise ValueError("USB candidate source must match its observed path")
    return UsbPeerReferenceCandidateSource(
        path=path,
        reference_policy_state=reference_policy_state,
        reference_component_observations=tuple(
            UsbPeerReferenceComponentObservationSource(
                reference=item.reference,
                symbol=item.symbol,
                value=item.value,
                footprint=item.footprint,
                dnp_metadata_listed=item.dnp_metadata_listed,
                pin_assignments=tuple(
                    UsbPeerReferenceComponentPinObservation(
                        pin=pin.pin,
                        net=pin.net,
                        function=pin.function,
                        electrical_type=pin.electrical_type,
                    )
                    for pin in item.pin_assignments
                ),
            )
            for item in review.reference_component_observations
        ),
    )


def usb_peer_reference_candidate_path_identity(
    *,
    connector_reference: str,
    phy_reference: str,
    connector_reference_net: str,
    phy_reference_net: str,
    connector_signal_family: UsbPeerSignalFamily,
    phy_signal_family: UsbPeerSignalFamily,
    port_group: str | None,
) -> tuple[str, str, str, str, str, str, str | None]:
    """Build exact identity shared by persisted path rows and candidate sources."""
    return (
        connector_reference,
        phy_reference,
        connector_reference_net,
        phy_reference_net,
        connector_signal_family,
        phy_signal_family,
        port_group,
    )


def usb_peer_reference_observation_from_source(
    source: UsbPeerReferenceComponentObservationSource,
) -> UsbPeerReferenceComponentObservation:
    """Restore the live typed observation used by the candidate text projector."""
    return UsbPeerReferenceComponentObservation(
        reference=source.reference,
        symbol=source.symbol,
        value=source.value,
        footprint=source.footprint,
        dnp_metadata_listed=source.dnp_metadata_listed,
        pin_assignments=tuple(
            UsbPeerReferenceComponentPin(
                pin=item.pin,
                net=item.net,
                function=item.function,
                electrical_type=item.electrical_type,
            )
            for item in source.pin_assignments
        ),
    )
