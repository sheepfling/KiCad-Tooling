"""Scope deliberately incomplete synthetic fixtures to their reviewed rules."""

from __future__ import annotations

from typing import Any

from kicad_tooling.hwrepo.design_lint import evaluate
from kicad_tooling.hwrepo.design_lint_finding_models import DesignLintRuleOverride
from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from kicad_tooling.hwrepo.design_lint_report_models import DesignLintReport

# These fixture families omit physical board endpoints and supply circuitry.
_INCOMPLETE_FIXTURE_RULES = (
    "connector.signal_board_side_endpoint_missing",
    "connector.board_side_endpoint_missing",
    "component.power_input_without_physical_peer",
    "component.power_inputs_without_source_peer",
    "power.ic_rail_without_fitted_capacitor",
)


def isolated_policy(policy: DesignLintPolicy) -> DesignLintPolicy:
    """Preserve caller decisions while excluding unrelated synthetic checks."""
    existing = {rule.rule_id for rule in policy.rules}
    added = tuple(
        DesignLintRuleOverride(
            rule_id=rule_id,
            mode="off",
            reason="Synthetic fixture omits unrelated board endpoints and supply circuitry",
        )
        for rule_id in _INCOMPLETE_FIXTURE_RULES
        if rule_id not in existing
    )
    return policy.model_copy(update={"rules": (*policy.rules, *added)})


def scoped_report(
    report: DesignLintReport, original_policy: DesignLintPolicy | None = None
) -> DesignLintReport:
    """Remove fixture-only exclusions while retaining explicit caller decisions."""
    explicit = {rule.rule_id for rule in (original_policy or DesignLintPolicy()).rules}
    return report.model_copy(
        update={
            "findings": tuple(
                item for item in report.findings if item.mode != "off" or item.rule_id in explicit
            )
        }
    )


def evaluate_isolated(
    project_id: str, coach: Any, policy: DesignLintPolicy, **kwargs: Any
) -> DesignLintReport:
    """Evaluate a scoped synthetic case, retaining explicit caller decisions."""
    return scoped_report(evaluate(project_id, coach, isolated_policy(policy), **kwargs), policy)
