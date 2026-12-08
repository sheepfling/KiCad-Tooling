"""Reachability input for named return width-map coverage review."""

from kicad_tooling.hwrepo.pcb_named_return_track_width_coverage import (
    named_return_net_track_width_map_candidates,
)
from kicad_tooling.hwrepo.project_models import ProjectKind
from tests.design_lint_fixtures.pcb_named_supply_width import passive_supply_netlist


def named_return_width_map_rule_ids() -> set[str]:
    """Emit the candidate from passive connector pins with a return-like net."""
    return {
        item.rule_id
        for item in named_return_net_track_width_map_candidates(
            passive_supply_netlist({"GND": ("J1.1",)}), ProjectKind.PCB, None, "a" * 64
        )
    }
