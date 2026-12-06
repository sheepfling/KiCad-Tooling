"""Keep IC power endpoint coverage prompts in small power-owned modules."""

from __future__ import annotations

import ast

import pytest

from kicad_tooling.hwrepo.design_lint import rule_catalog
from tests.lint_architecture_support import HWREPO, IMPLEMENTATION_MAX_LINES, REPO_ROOT, line_count

pytestmark = [pytest.mark.architecture, pytest.mark.design_lint, pytest.mark.power_lint]

RULE_ID = "power.ic_power_input_coverage_unconfigured"
OWNER = (
    "kicad_tooling/hwrepo/design_lint_power_input_coverage_review.py#"
    "fitted_ic_power_input_coverage_configuration_candidates"
)
MODULES = (
    "design_lint_power_connectivity_coverage_context.py",
    "design_lint_power_connectivity_coverage_models.py",
    "design_lint_power_input_coverage_review.py",
    "design_lint_power_output_coverage_review.py",
)


def test_catalog_names_the_power_input_coverage_review_owner() -> None:
    rule = next(item for item in rule_catalog().rules if item.rule_id == RULE_ID)

    assert rule.theme == "power"
    assert rule.default_mode == "review"
    assert rule.implementation_owner == OWNER
    assert OWNER in rule.implementation_refs
    assert rule.required_native_fixtures == ("KICAD_RUN_NATIVE_COMPONENT_RATING_FIXTURES",)


def test_catalog_names_the_power_output_coverage_review_owner() -> None:
    rule = next(
        item
        for item in rule_catalog().rules
        if item.rule_id == "power.ic_power_output_coverage_unconfigured"
    )
    owner = (
        "kicad_tooling/hwrepo/design_lint_power_output_coverage_review.py#"
        "fitted_ic_power_output_coverage_configuration_candidates"
    )

    assert rule.theme == "power"
    assert rule.default_mode == "review"
    assert rule.implementation_owner == owner
    assert owner in rule.implementation_refs
    assert rule.required_native_fixtures == ("KICAD_RUN_NATIVE_COMPONENT_RATING_FIXTURES",)


def test_review_owner_and_support_modules_stay_below_500_lines() -> None:
    assert all(line_count(HWREPO / module) < IMPLEMENTATION_MAX_LINES for module in MODULES)
    assert line_count(REPO_ROOT / "tests/test_design_lint_power_input_coverage_review.py") < 500
    assert line_count(REPO_ROOT / "tests/test_design_lint_mcp_parity_power_input_coverage.py") < 500
    assert line_count(REPO_ROOT / "tests/test_design_lint_power_output_coverage_review.py") < 500
    assert (
        line_count(REPO_ROOT / "tests/test_design_lint_mcp_parity_power_output_coverage.py") < 500
    )


def test_power_candidate_dispatcher_imports_the_theme_owner() -> None:
    path = HWREPO / "design_lint_power_candidates.py"
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=path.name)
    imports = {
        node.module: {alias.name for alias in node.names}
        for node in tree.body
        if isinstance(node, ast.ImportFrom)
        and node.module
        in {
            "design_lint_power_input_coverage_review",
            "design_lint_power_output_coverage_review",
        }
    }

    assert (
        "fitted_ic_power_input_coverage_configuration_candidates"
        in imports["design_lint_power_input_coverage_review"]
    )
    assert (
        "fitted_ic_power_output_coverage_configuration_candidates"
        in imports["design_lint_power_output_coverage_review"]
    )


def test_configuration_context_hashes_the_electrical_source_and_netlist() -> None:
    path = HWREPO / "design_lint_power_connectivity_coverage_context.py"
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=path.name)
    imports = {
        alias.name
        for node in tree.body
        if isinstance(node, ast.ImportFrom) and node.module in {"evidence", "electrical"}
        for alias in node.names
    }
    source = path.read_text(encoding="utf-8")

    assert {"digest", "load_analysis"} <= imports
    assert "native_netlist_sha256" in source
    assert "before_sha256 != after_sha256" in source


def test_theme_owner_has_no_shared_model_registry_export() -> None:
    source = (HWREPO / "design_lint_power_inputs.py").read_text(encoding="utf-8")
    shared_models = (HWREPO / "models.py").read_text(encoding="utf-8")

    assert "PowerConnectivityCoverageConfiguration" in source
    assert "PowerConnectivityCoverageConfiguration" not in shared_models
