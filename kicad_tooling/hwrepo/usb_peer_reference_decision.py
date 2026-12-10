"""Choose the bounded USB peer-reference disposition for a supported path."""

from __future__ import annotations

from typing import Literal

from .usb_data_path_models import UsbDataPathMap
from .usb_peer_reference_contract import usb_reference_map_matches
from .usb_peer_reference_types import UsbEndpoint, UsbPeerDataLink, UsbPeerReferenceReview

UsbPeerReferenceDisposition = Literal[
    "COMMON_REFERENCE",
    "SEPARATE_REFERENCE_REVIEW",
    "MAP_COVERED_SEPARATE_REFERENCE",
]

UsbPeerReferencePolicyState = Literal[
    "no_data_path_map",
    "USB_2.0_map_not_applicable",
    "no_matching_interface_map",
    "not_configured",
    "configured_but_not_matching_observation",
]


def usb_peer_reference_disposition(
    connector: UsbEndpoint,
    phy: UsbEndpoint,
    data_link: UsbPeerDataLink,
    path_map: UsbDataPathMap | None,
) -> UsbPeerReferenceDisposition:
    """Classify whether a supported USB peer path needs a default review prompt."""
    if connector.reference_net.casefold() == phy.reference_net.casefold():
        return "COMMON_REFERENCE"
    if usb_reference_map_matches(connector, phy, data_link, path_map):
        return "MAP_COVERED_SEPARATE_REFERENCE"
    return "SEPARATE_REFERENCE_REVIEW"


def usb_peer_reference_policy_state(
    review: UsbPeerReferenceReview,
    path_map: UsbDataPathMap | None,
) -> UsbPeerReferencePolicyState:
    """Classify the authored USB map state retained with a reference candidate."""
    if path_map is None:
        return "no_data_path_map"
    if review.data_link.connector_signal_family.startswith("USB SuperSpeed "):
        return "USB_2.0_map_not_applicable"
    matching_interfaces = tuple(
        interface
        for interface in path_map.interfaces
        if interface.connector_reference.casefold() == review.connector_reference.casefold()
        and interface.phy_reference.casefold() == review.phy_reference.casefold()
    )
    if not matching_interfaces:
        return "no_matching_interface_map"
    if all(interface.reference_policy is None for interface in matching_interfaces):
        return "not_configured"
    return "configured_but_not_matching_observation"
