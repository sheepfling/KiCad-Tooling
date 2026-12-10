"""Minimal typed inputs for Ethernet candidate analysis."""

from __future__ import annotations

from dataclasses import dataclass

from .connector_coverage_models import ConnectorCoverageReport
from .netlist_contract_models import NetlistContract


@dataclass(frozen=True, slots=True)
class EthernetCandidateInputs:
    """Source and connector-review context consumed by Ethernet checks."""

    observed: NetlistContract
    reviewed_connector_references: tuple[str, ...]
    connector_coverage: ConnectorCoverageReport | None
