"""Resolve effective design-lint modes from catalog and project policy."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from types import MappingProxyType

from .design_lint_catalog_policy_validation import validate_active_rule_overrides
from .design_lint_finding_models import DesignLintRuleOverrides
from .design_lint_policy_indexes import DesignLintPolicyIndexes
from .design_lint_policy_models import DesignLintPolicy
from .design_lint_rule_models import DesignLintRuleCatalog
from .design_lint_rule_types import DesignLintRuleId, DesignLintRuleMode


@dataclass(frozen=True, slots=True)
class DesignLintRuleModeIndex:
    """Keep catalog defaults and project overrides together at evaluation boundaries."""

    catalog: DesignLintRuleCatalog
    policy_indexes: DesignLintPolicyIndexes
    _default_modes: Mapping[DesignLintRuleId, DesignLintRuleMode] = field(
        init=False,
        repr=False,
        compare=False,
    )

    def __post_init__(self) -> None:
        validate_active_rule_overrides(
            catalog=self.catalog,
            overrides=self.policy_indexes.policy.rules,
        )
        defaults = {item.rule_id: item.default_mode for item in self.catalog.rules}
        if len(defaults) != len(self.catalog.rules):
            raise ValueError("Design-lint rule mode index requires unique catalog rule IDs")
        object.__setattr__(self, "_default_modes", MappingProxyType(defaults))

    @property
    def overrides(self) -> DesignLintRuleOverrides:
        """Expose the exact project override index for report provenance."""
        return self.policy_indexes.rule_overrides

    @property
    def policy(self) -> DesignLintPolicy:
        """Return the immutable policy snapshot that supplied these overrides."""
        return self.policy_indexes.policy

    def mode_for(self, rule_id: DesignLintRuleId) -> DesignLintRuleMode:
        """Resolve the selected mode, applying a project override over its catalog default."""
        try:
            default = self._default_modes[rule_id]
        except KeyError as exc:
            raise KeyError(
                f"Rule {rule_id!r} is absent from the supplied design-lint catalog"
            ) from exc
        return self.policy_indexes.mode_for(rule_id, default)

    def has_override(self, rule_id: DesignLintRuleId) -> bool:
        """Report whether the project explicitly configured this catalog rule."""
        return rule_id in self.policy_indexes.rule_overrides

    def has_any_override(self, rule_ids: Sequence[DesignLintRuleId]) -> bool:
        """Report whether any rule in a phase has an explicit project decision."""
        return any(self.has_override(rule_id) for rule_id in rule_ids)
