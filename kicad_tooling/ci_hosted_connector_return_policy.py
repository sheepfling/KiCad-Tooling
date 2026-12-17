"""Policy for synthetic connector-only native fixture reviews."""

from .hwrepo.design_lint_finding_models import DesignLintRuleOverride
from .hwrepo.models import DesignLintPolicy


def connector_fixture_policy() -> DesignLintPolicy:
    """Exclude board-side endpoint inference from connector-only fixtures."""
    return DesignLintPolicy(
        rules=(
            DesignLintRuleOverride(
                rule_id="component.power_inputs_without_source_peer",
                mode="off",
                reason="Synthetic connector fixtures omit upstream supply circuitry.",
            ),
            DesignLintRuleOverride(
                rule_id="power.ic_rail_without_fitted_capacitor",
                mode="off",
                reason="Synthetic connector fixtures omit decoupling circuitry.",
            ),
            DesignLintRuleOverride(
                rule_id="connector.signal_board_side_endpoint_missing",
                mode="off",
                reason="Synthetic connector fixtures omit board-side signal circuitry.",
            ),
            DesignLintRuleOverride(
                rule_id="connector.board_side_endpoint_missing",
                mode="off",
                reason="These synthetic connector fixtures omit board-side circuitry.",
            ),
        )
    )
