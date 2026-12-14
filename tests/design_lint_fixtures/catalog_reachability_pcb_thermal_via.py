"""Synthetic active-rule reachability for authored thermal-via coverage."""

from __future__ import annotations

from kicad_tooling.hwrepo.design_lint import candidates
from kicad_tooling.hwrepo.pcb_thermal_via_coverage import pcb_thermal_via_coverage
from tests.pcb_thermal_via_support import (
    NETLIST_SHA256,
    netlist,
    requirement,
    snapshot,
    source_evidence,
    thermal_map,
)


def thermal_via_rule_ids() -> set[str]:
    """Return the rule raised by a synthetic undersupplied thermal pad."""
    authored = thermal_map(requirement(minimum=2))
    evidence = source_evidence(
        snapshot(
            connected_offsets_nm=((500_000, 0),),
            unconnected_offsets_nm=((-500_000, 0),),
        )
    )
    coverage = pcb_thermal_via_coverage(
        authored,
        evidence=evidence,
        netlist_sha256=NETLIST_SHA256,
        netlist=netlist(),
        mode="review",
    )
    return {item.rule_id for item in candidates(netlist(), pcb_thermal_via_coverage=coverage)}
