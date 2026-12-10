"""Translate generic connector Ethernet pair assignments into review candidates."""

from __future__ import annotations

from .connector_coverage_models import ConnectorCoverageReport
from .design_lint_ethernet_generic_connector_candidate_evidence import (
    EthernetGenericConnectorCandidate,
    EthernetGenericConnectorFindingEvidence,
)
from .design_lint_types import Candidate
from .ethernet_generic_connector_candidates import generic_ethernet_connector_pairs
from .netlist_contract_models import NetlistContract


def ethernet_generic_connector_pair_review_candidates(
    observed: NetlistContract,
    reviewed_connector_references: tuple[str, ...] = (),
    connector_coverage: ConnectorCoverageReport | None = None,
) -> tuple[Candidate, ...]:
    """Request review when generic connector pins occupy an exact PHY pair."""
    found: list[Candidate] = []
    for pair in generic_ethernet_connector_pairs(
        observed, reviewed_connector_references, connector_coverage
    ):
        role = pair.pair_role
        found.append(
            EthernetGenericConnectorCandidate.from_source_evidence(
                EthernetGenericConnectorFindingEvidence(pair),
                subject=f"{pair.connector_reference}: generic pins match Ethernet {role} pair nets",
                message=(
                    f"Native assignments place generic connector contacts on both exact Ethernet "
                    f"{role} pair nets of a recognized fitted IC endpoint. Review whether the "
                    "connector is part of this Ethernet interface and document its exact pinout. "
                    "The prompt does not infer connector identity or determine whether magnetics "
                    "or termination are required. It does not require reference or shield pins to "
                    "be common, prove PCB copper, or establish off-board wiring."
                ),
            )
        )
    return tuple(found)
