"""Keep supply-range configuration coverage in focused power-owned modules."""

from __future__ import annotations

import ast

import pytest

from kicad_tooling.hwrepo.design_lint import rule_catalog
from tests.lint_architecture_support import HWREPO, IMPLEMENTATION_MAX_LINES, REPO_ROOT, line_count

pytestmark = [pytest.mark.architecture, pytest.mark.design_lint, pytest.mark.power_lint]

RULE_ID = "power.component_supply_range_map_unconfigured"
OWNER = (
    "kicad_tooling/hwrepo/design_lint_power_supply_range_coverage_review.py#"
    "supply_range_map_configuration_candidates"
)
MODULES = (
    "design_lint_power_supply_range_coverage_context.py",
    "design_lint_power_supply_range_coverage_models.py",
    "design_lint_power_supply_range_coverage_review.py",
)


def test_catalog_names_the_source_bound_power_rule_owner() -> None:
    rule = next(item for item in rule_catalog().rules if item.rule_id == RULE_ID)

    assert rule.theme == "power"
    assert rule.default_mode == "review"
    assert rule.implementation_owner == OWNER
    assert OWNER in rule.implementation_refs
    assert rule.required_native_fixtures == ("KICAD_RUN_NATIVE_COMPONENT_RATING_FIXTURES",)


def test_owner_support_and_regression_modules_stay_below_500_lines() -> None:
    assert all(line_count(HWREPO / module) < IMPLEMENTATION_MAX_LINES for module in MODULES)
    assert line_count(REPO_ROOT / "tests/test_design_lint_supply_range_coverage_review.py") < 500
    assert line_count(REPO_ROOT / "tests/test_design_lint_mcp_parity_supply_range_map.py") < 500


def test_power_dispatcher_imports_the_theme_owned_predicate() -> None:
    path = HWREPO / "design_lint_power_candidates.py"
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=path.name)
    imports = {
        alias.name
        for node in tree.body
        if isinstance(node, ast.ImportFrom)
        and node.module == "design_lint_power_supply_range_coverage_review"
        for alias in node.names
    }

    assert "supply_range_map_configuration_candidates" in imports


def test_rule_source_identity_is_bound_to_policy_and_native_netlist() -> None:
    source = (HWREPO / "design_lint_power_supply_range_coverage_context.py").read_text(
        encoding="utf-8"
    )
    assert "policy_sha256" in source
    assert "native_netlist_sha256" in source
    assert "policy_path" in source


def test_theme_models_are_not_added_to_the_shared_compatibility_registry() -> None:
    shared_models = (HWREPO / "models.py").read_text(encoding="utf-8")
    theme_inputs = (HWREPO / "design_lint_power_inputs.py").read_text(encoding="utf-8")

    assert "SupplyRangeCoverageConfiguration" in theme_inputs
    assert "SupplyRangeCoverageConfiguration" not in shared_models
