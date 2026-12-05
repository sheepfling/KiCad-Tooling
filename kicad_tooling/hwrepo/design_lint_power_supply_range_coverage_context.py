"""Build source-bound context for fitted IC supply-range coverage review."""

from __future__ import annotations

from .component_supply_range_models import ComponentSupplyVoltageRangeMap
from .design_lint_policy_models import DesignLintPolicy
from .design_lint_power_supply_range_coverage_models import SupplyRangeCoverageConfiguration
from .model_primitives import Digest, RepositoryPath


def supply_range_context_from_policy(
    policy: DesignLintPolicy,
    policy_path: RepositoryPath,
    policy_sha256: Digest,
    native_netlist_sha256: Digest,
) -> SupplyRangeCoverageConfiguration:
    """Classify whether the current project policy authors IC range coverage."""
    component_range_map: ComponentSupplyVoltageRangeMap | None = (
        policy.component_supply_voltage_range_map
    )
    return SupplyRangeCoverageConfiguration(
        status="configured" if component_range_map is not None else "missing",
        policy_path=policy_path,
        policy_sha256=policy_sha256,
        native_netlist_sha256=native_netlist_sha256,
    )
