"""Review distinct native net names that differ only in case or surrounding space."""

from __future__ import annotations

from .design_lint_types import Candidate
from .netlist_contract_models import NetlistContract
from .netlist_pins import is_native_unconnected_net_name
from .schematic_net_name_collision_evidence import (
    NetNameCollisionCandidate,
    NetNameCollisionEvidence,
)
from .schematic_net_name_collision_scan import NetNameCollisionScan


def schematic_net_name_collision_candidates(observed: NetlistContract) -> tuple[Candidate, ...]:
    """Prompt on distinct native electrical names with the same normalized spelling."""
    # Most projects have no collisions. Avoid copying the full native
    # inventory until a collision needs source-bound evidence.
    seen: set[str] = set()
    for name in observed.nets:
        key = name.strip().casefold()
        if not key or is_native_unconnected_net_name(name):
            continue
        if key in seen:
            break
        seen.add(key)
    else:
        return ()
    scan = NetNameCollisionScan(observed)
    return tuple(
        NetNameCollisionCandidate.from_source_evidence(NetNameCollisionEvidence(scan, names))
        for names in scan.groups.values()
        if len(names) > 1
    )
