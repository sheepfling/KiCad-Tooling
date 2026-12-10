"""Immutable indexes derived from one project-owned design-lint policy."""

from __future__ import annotations

from dataclasses import dataclass, field
from types import MappingProxyType

from .design_lint_finding_models import (
    DesignLintIgnoreIndex,
    DesignLintRuleOverrides,
)
from .design_lint_policy_models import DesignLintPolicy
from .design_lint_rule_types import DesignLintRuleId, DesignLintRuleMode


@dataclass(frozen=True, slots=True)
class DesignLintPolicyIndexes:
    """Lookup views that retain their originating immutable project policy."""

    policy: DesignLintPolicy
    rule_overrides: DesignLintRuleOverrides = field(init=False)
    ignore_index: DesignLintIgnoreIndex = field(init=False)

    def __post_init__(self) -> None:
        object.__setattr__(
            self,
            "rule_overrides",
            MappingProxyType({item.rule_id: item for item in self.policy.rules}),
        )
        object.__setattr__(
            self,
            "ignore_index",
            MappingProxyType({item.fingerprint: item for item in self.policy.ignores}),
        )

    def require_policy(self, policy: DesignLintPolicy) -> None:
        """Reject an index accidentally routed with a different policy snapshot."""
        if self.policy != policy:
            raise ValueError("Design-lint policy indexes belong to a different policy snapshot")

    def mode_for(
        self,
        rule_id: DesignLintRuleId,
        default: DesignLintRuleMode,
    ) -> DesignLintRuleMode:
        """Resolve one rule mode against its explicit catalog or capture default."""
        override = self.rule_overrides.get(rule_id)
        return default if override is None else override.mode


def policy_indexes_for(
    policy: DesignLintPolicy,
    indexes: DesignLintPolicyIndexes | None,
) -> DesignLintPolicyIndexes:
    """Resolve an optional shared index and verify that it belongs to ``policy``."""
    resolved = indexes or DesignLintPolicyIndexes(policy)
    resolved.require_policy(policy)
    return resolved
