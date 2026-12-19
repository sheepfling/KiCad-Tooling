"""Review distinct native net names that differ only in case or surrounding space."""

from __future__ import annotations

from .design_lint_types import Candidate
from .netlist_contract_models import NetlistContract
from .schematic_net_name_collision_evidence import (
    NetNameCollisionCandidate,
    NetNameCollisionEvidence,
)
from .schematic_net_name_collision_scan import NetNameCollisionScan


def schematic_net_name_collision_candidates(observed: NetlistContract) -> tuple[Candidate, ...]:
    """Prompt on distinct native electrical names with the same normalized spelling."""
    scan = NetNameCollisionScan(observed)
    return tuple(
        NetNameCollisionCandidate.from_source_evidence(NetNameCollisionEvidence(scan, names))
        for names in scan.groups.values()
        if len(names) > 1
    )
