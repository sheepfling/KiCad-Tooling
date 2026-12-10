"""Catalog-backed schematic mode selection regressions."""

from __future__ import annotations

import pytest

from kicad_tooling.hwrepo.design_lint_catalog import rule_catalog
from kicad_tooling.hwrepo.design_lint_policy_indexes import DesignLintPolicyIndexes
from kicad_tooling.hwrepo.design_lint_rule_mode_index import DesignLintRuleModeIndex
from kicad_tooling.hwrepo.design_lint_schematic_coverage import (
    SCHEMATIC_GEOMETRY_RULE_IDS,
    SchematicGeometryRuleModeSelection,
)
from kicad_tooling.hwrepo.models import DesignLintPolicy, DesignLintRuleOverride

pytestmark = [pytest.mark.design_lint, pytest.mark.schematic_lint]


def test_mode_selection_keeps_catalog_defaults_and_explicit_opt_in_separate() -> None:
    catalog = rule_catalog()
    default_rule_id = SCHEMATIC_GEOMETRY_RULE_IDS[1]
    catalog = catalog.model_copy(
        update={
            "rules": tuple(
                rule.model_copy(update={"default_mode": "review"})
                if rule.rule_id == default_rule_id
                else rule
                for rule in catalog.rules
            )
        }
    )
    no_override_modes = DesignLintRuleModeIndex(
        catalog, DesignLintPolicyIndexes(DesignLintPolicy())
    )

    unconfigured = SchematicGeometryRuleModeSelection.from_index(no_override_modes)

    assert not unconfigured.configured
    assert unconfigured.by_rule[default_rule_id] == "review"
    assert unconfigured.overall_mode is None

    policy = DesignLintPolicy(
        rules=(
            DesignLintRuleOverride(
                rule_id=SCHEMATIC_GEOMETRY_RULE_IDS[0],
                mode="block",
                reason="This project explicitly gates wire-end geometry.",
            ),
        )
    )
    configured = SchematicGeometryRuleModeSelection.from_index(
        DesignLintRuleModeIndex(catalog, DesignLintPolicyIndexes(policy))
    )

    assert configured.configured
    assert configured.by_rule[SCHEMATIC_GEOMETRY_RULE_IDS[0]] == "block"
    assert configured.by_rule[default_rule_id] == "review"
    assert configured.overall_mode == "block"
    with pytest.raises(TypeError):
        configured.by_rule[default_rule_id] = "off"  # type: ignore[index]
