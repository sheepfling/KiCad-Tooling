"""Synthetic reachability for the fitted IC power-input coverage prompt."""

from __future__ import annotations

from kicad_tooling.hwrepo.design_lint_power_connectivity_coverage_models import (
    PowerConnectivityCoverageConfiguration,
)
from kicad_tooling.hwrepo.design_lint_power_input_coverage_review import (
    fitted_ic_power_input_coverage_configuration_candidates,
)
from tests.power_connectivity_ic_supply_support import ic_supply_netlist


def power_input_coverage_rule_ids() -> frozenset[str]:
    """Return rules emitted by fitted synthetic ICs with missing coverage policy."""
    candidates = fitted_ic_power_input_coverage_configuration_candidates(
        ic_supply_netlist(),
        PowerConnectivityCoverageConfiguration(status="missing", native_netlist_sha256="a" * 64),
    )
    return frozenset(item.rule_id for item in candidates)
