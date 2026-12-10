"""Translate USB peer-reference observations and map evidence."""

from __future__ import annotations

from .design_lint_types import Candidate
from .design_lint_usb_data_path_inputs import UsbDataPathCandidateInputs
from .design_lint_usb_peer_candidate_evidence import (
    UsbPeerReferenceCandidate,
    UsbPeerReferenceFindingEvidence,
    usb_peer_reference_candidate_presentation,
)
from .usb_data_path_models import usb_data_path_map_sha256 as _usb_data_path_map_sha256
from .usb_peer_reference_types import UsbPeerReferenceScan

# Keep the historical helper import path while the map model owns its implementation.
usb_data_path_map_sha256 = _usb_data_path_map_sha256


def usb_peer_reference_candidates(
    usb_scan: UsbPeerReferenceScan,
    usb_data_path: UsbDataPathCandidateInputs,
) -> tuple[Candidate, ...]:
    """Build bounded USB connector-to-PHY reference-domain review prompts."""
    found: list[Candidate] = []
    for peer in usb_scan.reviews:
        presentation = usb_peer_reference_candidate_presentation(
            connector_reference=peer.connector_reference,
            phy_reference=peer.phy_reference,
            connector_signal_family=peer.data_link.connector_signal_family,
            port_group=peer.data_link.port_group,
        )
        source_evidence = UsbPeerReferenceFindingEvidence(
            scan=usb_scan,
            review=peer,
            data_path=usb_data_path,
        )
        found.append(
            UsbPeerReferenceCandidate.from_source_evidence(
                source_evidence,
                subject=presentation.subject,
                message=presentation.message,
            )
        )
    return tuple(found)
