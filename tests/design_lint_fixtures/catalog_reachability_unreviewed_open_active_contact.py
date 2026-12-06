"""Synthetic active-rule reachability input for an open named connector pin."""

from __future__ import annotations

from kicad_tooling.hwrepo.connector_coverage import evaluate as evaluate_connector_coverage
from kicad_tooling.hwrepo.connector_coverage_models import ConnectorInventoryReview
from kicad_tooling.hwrepo.design_lint import candidates
from tests.design_lint_fixtures.connector_unreviewed_pinout import (
    unreviewed_connector_pinout_netlist,
)


def unreviewed_open_active_contact_rule_ids() -> set[str]:
    """Return rules reached by one source-bound unreviewed open active contact."""
    observed = unreviewed_connector_pinout_netlist(
        electrical_type="input",
        connected=False,
    )
    coverage = evaluate_connector_coverage(
        observed,
        (),
        (),
        inventory_review=ConnectorInventoryReview(
            basis="Synthetic reachability review covers the connector inventory"
        ),
    )
    return {
        item.rule_id
        for item in candidates(
            observed,
            connector_coverage=coverage,
            netlist_sha256="a" * 64,
        )
    }
