"""Validate project rule decisions against their catalog snapshot."""

from __future__ import annotations

from .design_lint_finding_models import DesignLintRuleOverride
from .design_lint_rule_models import DesignLintRuleCatalog


def validate_active_rule_overrides(
    *,
    catalog: DesignLintRuleCatalog,
    overrides: tuple[DesignLintRuleOverride, ...],
) -> None:
    """Reject policy decisions that cannot apply to an active catalog rule."""
    active_rule_ids = {rule.rule_id for rule in catalog.rules if rule.status == "active"}
    unknown_rule_ids = sorted({override.rule_id for override in overrides} - active_rule_ids)
    if unknown_rule_ids:
        raise ValueError(
            f"Design-lint overrides use rules absent from the active catalog: {unknown_rule_ids}"
        )
