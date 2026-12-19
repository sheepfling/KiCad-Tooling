"""Review distinct native net names that differ only in case or surrounding space."""

from __future__ import annotations

from .design_lint_types import Candidate
from .netlist_contract_models import NetlistContract
from .netlist_pins import is_native_unconnected_net_name
from .netlist_snapshot import snapshot_netlist
from .schematic_net_name_collision_evidence import (
    NetNameCollisionCandidate,
    NetNameCollisionEvidence,
)


def schematic_net_name_collision_candidates(observed: NetlistContract) -> tuple[Candidate, ...]:
    """Prompt on distinct native electrical names with the same normalized spelling."""
    groups: dict[str, list[str]] = {}
    for name in observed.nets:
        if not is_native_unconnected_net_name(name) and name.strip():
            groups.setdefault(name.strip().casefold(), []).append(name)
    collisions = tuple(
        tuple(sorted(names)) for _, names in sorted(groups.items()) if len(names) > 1
    )
    if not collisions:
        return ()
    snapshot = snapshot_netlist(observed)
    return tuple(
        NetNameCollisionCandidate.from_source_evidence(NetNameCollisionEvidence(snapshot, names))
        for names in collisions
    )
