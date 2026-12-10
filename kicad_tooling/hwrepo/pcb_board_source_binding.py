"""Match source-bound PCB evidence to the current board inventory."""

from __future__ import annotations

from typing import Literal, Protocol

from .model_primitives import Digest, RepositoryPath
from .source_state_models import SourceHashInventory


class PcbMappedSourceEvidence(Protocol):
    """Source identity shared by project-mapped PCB geometry reports."""

    board_path: RepositoryPath | None
    board_sha256: Digest | None
    netlist_sha256: Digest | None


PcbMappedSourceMismatch = Literal["native netlist", "PCB source"]


def pcb_board_source_matches(
    board_path: RepositoryPath | None,
    board_sha256: Digest | None,
    source_hashes: SourceHashInventory,
) -> bool:
    """Return whether a report names the board at its current source hash."""
    return bool(
        board_path is not None
        and board_sha256 is not None
        and source_hashes.get(board_path) == board_sha256
    )


def pcb_netlist_source_matches(
    report_netlist_sha256: Digest | None,
    current_netlist_sha256: Digest | None,
) -> bool:
    """Return whether mapped PCB evidence names the current native netlist."""
    return bool(
        current_netlist_sha256 is not None and report_netlist_sha256 == current_netlist_sha256
    )


def pcb_mapped_source_mismatch(
    evidence: PcbMappedSourceEvidence,
    *,
    source_hashes: SourceHashInventory,
    current_netlist_sha256: Digest | None,
) -> PcbMappedSourceMismatch | None:
    """Name the first stale native input for a mapped PCB geometry report."""
    if not pcb_netlist_source_matches(evidence.netlist_sha256, current_netlist_sha256):
        return "native netlist"
    if not pcb_board_source_matches(evidence.board_path, evidence.board_sha256, source_hashes):
        return "PCB source"
    return None
