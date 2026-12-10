"""Coordinate protocol-specific peer candidate translators."""

from __future__ import annotations

from .design_lint_peer_inputs import PeerCandidateInputs, PeerCandidateScanInputs
from .design_lint_peer_scan import scan_peer_candidates
from .design_lint_types import Candidate
from .design_lint_usb_data_path_inputs import UsbDataPathCandidateInputs
from .digital_peer_voltage_types import DigitalPeerVoltageLintContext
from .netlist_contract_models import NetlistContract
from .spi_participants import SpiRosterContext
from .usb_data_path_models import UsbDataPathMap

__all__ = (
    "DigitalPeerVoltageLintContext",
    "PeerCandidateInputs",
    "PeerCandidateScanInputs",
    "peer_candidates",
    "scan_peer_candidates",
)


def peer_candidates(
    observed: NetlistContract,
    inputs: PeerCandidateInputs,
    *,
    reviewed_connector_references: tuple[str, ...] = (),
    spi_roster: SpiRosterContext | None = None,
    usb_data_path_map: UsbDataPathMap | None = None,
    usb_data_map_sha256: str | None = None,
) -> tuple[Candidate, ...]:
    """Compatibility adapter for callers using separate peer-scan arguments."""
    return scan_peer_candidates(
        PeerCandidateScanInputs(
            observed=observed,
            peer=inputs,
            reviewed_connector_references=reviewed_connector_references,
            spi_roster=spi_roster,
            usb_data_path=UsbDataPathCandidateInputs(
                authored_map=usb_data_path_map,
                map_sha256=usb_data_map_sha256,
            ),
            netlist_sha256=inputs.netlist_sha256,
        )
    )
