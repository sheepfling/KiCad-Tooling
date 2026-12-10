"""Project-policy helper for synthetic passive return peer cases."""

from __future__ import annotations

from typing import Literal

from kicad_tooling.hwrepo.models import (
    DesignLintIgnore,
    DesignLintPolicy,
    DesignLintRuleOverride,
)

RULE_ID = "connector.footprint_passive_return_assignment_divergence"


def passive_return_divergence_policy(
    mode: Literal["off", "review", "block"] = "review",
    ignores: tuple[DesignLintIgnore, ...] = (),
) -> DesignLintPolicy:
    """Build an explicit synthetic override for passive-return peer review."""
    return DesignLintPolicy(
        rules=(
            DesignLintRuleOverride(
                rule_id=RULE_ID,
                mode=mode,
                reason="Synthetic fixture selects passive return peer-context review.",
            ),
        ),
        ignores=ignores,
    )
