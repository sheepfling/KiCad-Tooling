"""Replay the USB peer capability group from retained report inputs."""

from __future__ import annotations

from dataclasses import dataclass

from .design_lint_types import Candidate
from .design_lint_usb_data_path_inputs import UsbDataPathCandidateInputs
from .design_lint_usb_peer_group_candidates import usb_peer_group_candidates
from .model_primitives import Digest
from .netlist_contract_models import NetlistContract
from .usb_peer_reference_scan import scan_usb_peer_reference_reviews
from .usb_peer_reference_types import UsbPeerReferenceScan


@dataclass(frozen=True, slots=True)
class UsbPeerReportReplayInputs:
    """One report-bound netlist, authored map, and reviewed connector scope."""

    observed_netlist: NetlistContract
    netlist_sha256: Digest | None
    usb_data_path: UsbDataPathCandidateInputs
    reviewed_connector_references: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class UsbPeerReportReplay:
    """Canonical USB scan and all peer-family candidates derived from it."""

    scan: UsbPeerReferenceScan
    candidates: tuple[Candidate, ...]


def replay_usb_peer_report_inputs(inputs: UsbPeerReportReplayInputs) -> UsbPeerReportReplay:
    """Rerun USB peer predicates using the canonical scan and candidate coordinator."""
    scan = scan_usb_peer_reference_reviews(
        inputs.observed_netlist,
        inputs.usb_data_path.authored_map,
        inputs.reviewed_connector_references,
    )
    candidates = usb_peer_group_candidates(
        inputs.observed_netlist,
        scan,
        inputs.usb_data_path,
        inputs.reviewed_connector_references,
        netlist_sha256=inputs.netlist_sha256,
    )
    return UsbPeerReportReplay(scan=scan, candidates=candidates)
