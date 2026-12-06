"""Catalog reachability for mapped connector-supply coverage prompts."""

from __future__ import annotations

from kicad_tooling.hwrepo.connector_coverage import evaluate as evaluate_connector_coverage
from kicad_tooling.hwrepo.design_lint_power_connectivity_coverage_models import (
    PowerConnectivityCoverageConfiguration,
)
from kicad_tooling.hwrepo.design_lint_power_connector_supply_coverage_review import (
    connector_supply_coverage_configuration_candidates,
)
from tests.design_lint_fixtures.connector_coverage import (
    connector_supply_role_catalog,
    connector_supply_role_netlist,
    connector_supply_role_reviews,
    inventory_review,
)


def power_connector_supply_coverage_rule_ids() -> frozenset[str]:
    """Return the configuration prompt emitted for exact mapped supply contacts."""
    observed = connector_supply_role_netlist()
    coverage = evaluate_connector_coverage(
        observed,
        ("usb-power", "serial-power"),
        connector_supply_role_reviews(),
        interfaces=connector_supply_role_catalog(),
        interface_catalog_path="catalog/interfaces.json",
        interface_catalog_sha256="b" * 64,
        inventory_review=inventory_review(),
    )
    candidates = connector_supply_coverage_configuration_candidates(
        observed,
        PowerConnectivityCoverageConfiguration(
            status="missing",
            native_netlist_sha256="a" * 64,
        ),
        coverage,
    )
    return frozenset(item.rule_id for item in candidates)
