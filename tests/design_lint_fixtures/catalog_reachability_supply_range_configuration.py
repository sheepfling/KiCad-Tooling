"""Synthetic catalog reachability for unconfigured IC supply-range coverage."""

from __future__ import annotations

from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from kicad_tooling.hwrepo.design_lint_power_supply_range_coverage_context import (
    supply_range_context_from_policy,
)
from kicad_tooling.hwrepo.design_lint_power_supply_range_coverage_review import (
    supply_range_map_configuration_candidates,
)
from tests.design_lint_fixtures.component_supply_voltage_ranges import (
    supply_range_map_coverage_netlist,
)


def supply_range_configuration_rule_ids() -> frozenset[str]:
    """Return rule IDs emitted by fitted synthetic ICs with no authored range map."""
    configuration = supply_range_context_from_policy(
        DesignLintPolicy(), "tests/contract.json", "b" * 64, "a" * 64
    )
    candidates = supply_range_map_configuration_candidates(
        supply_range_map_coverage_netlist(), configuration
    )
    return frozenset(item.rule_id for item in candidates)
