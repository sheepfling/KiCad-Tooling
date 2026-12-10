"""Translate generic debug connector assignments into review candidates."""

from __future__ import annotations

from .connector_coverage_models import ConnectorCoverageReport
from .debug_connector_candidates import generic_debug_connector_pairs
from .design_lint_debug_connector_candidate_evidence import (
    DebugConnectorCandidate,
    DebugConnectorFindingEvidence,
)
from .design_lint_types import Candidate
from .netlist_contract_models import NetlistContract


def debug_connector_pair_review_candidates(
    observed: NetlistContract,
    reviewed_connector_references: tuple[str, ...] = (),
    connector_coverage: ConnectorCoverageReport | None = None,
) -> tuple[Candidate, ...]:
    """Request review when generic contacts occupy both native debug signal nets."""
    found: list[Candidate] = []
    for pair in generic_debug_connector_pairs(
        observed,
        reviewed_connector_references,
        connector_coverage,
    ):
        modes = tuple(sorted({item.mode for item in pair.endpoint_pairs}))
        mode_label = "/".join(modes)
        found.append(
            DebugConnectorCandidate.from_source_evidence(
                DebugConnectorFindingEvidence(pair),
                subject=f"{pair.connector_reference}: generic pins match {mode_label} debug signal nets",
                message=(
                    "Native MCU pin functions identify an SWD or JTAG signal pair, and this "
                    "complete connector inventory has generic contacts on both exact nets. "
                    "Review whether the connector is an intended debug/programming interface "
                    "and record its approved pinout. This does not infer that reset, reference, "
                    "power, shield, or other contacts are missing or should be connected, and "
                    "does not prove PCB copper or off-board wiring."
                ),
            )
        )
    return tuple(found)
