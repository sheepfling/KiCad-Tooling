"""Keep connector-supply coverage in a small power-owned rule module."""

from __future__ import annotations

import ast

import pytest

from kicad_tooling.hwrepo.design_lint import rule_catalog
from tests.lint_architecture_support import HWREPO, IMPLEMENTATION_MAX_LINES, REPO_ROOT, line_count

pytestmark = [
    pytest.mark.architecture,
    pytest.mark.design_lint,
    pytest.mark.interface_lint,
    pytest.mark.power_lint,
]

RULE_ID = "power.connector_supply_coverage_unconfigured"
OWNER = (
    "kicad_tooling/hwrepo/design_lint_power_connector_supply_coverage_review.py#"
    "connector_supply_coverage_configuration_candidates"
)
MODULES = (
    "design_lint_power_connector_supply_coverage_review.py",
    "design_lint_power_connectivity_coverage_models.py",
    "design_lint_power_connectivity_coverage_context.py",
    "design_lint_power_candidates.py",
    "design_lint_candidate_aggregation.py",
)


def test_catalog_names_the_source_matched_connector_supply_owner() -> None:
    rule = next(item for item in rule_catalog().rules if item.rule_id == RULE_ID)

    assert rule.theme == "power"
    assert rule.default_mode == "review"
    assert rule.implementation_owner == OWNER
    assert OWNER in rule.implementation_refs
    assert rule.required_native_fixtures == ("KICAD_RUN_NATIVE_CONNECTOR_FIXTURES",)


def test_rule_and_focused_regressions_stay_below_500_lines() -> None:
    assert all(line_count(HWREPO / module) < IMPLEMENTATION_MAX_LINES for module in MODULES)
    assert (
        line_count(REPO_ROOT / "tests/test_design_lint_connector_supply_coverage_review.py")
        < IMPLEMENTATION_MAX_LINES
    )
    assert (
        line_count(REPO_ROOT / "tests/test_design_lint_mcp_parity_connector_supply_coverage.py")
        < IMPLEMENTATION_MAX_LINES
    )


def test_power_dispatcher_imports_the_connector_supply_predicate_from_its_owner() -> None:
    path = HWREPO / "design_lint_power_candidates.py"
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=path.name)
    imports = {
        alias.name
        for node in tree.body
        if isinstance(node, ast.ImportFrom)
        and node.module == "design_lint_power_connector_supply_coverage_review"
        for alias in node.names
    }

    assert "connector_supply_coverage_configuration_candidates" in imports


def test_rule_reads_only_current_source_matched_connector_pin_evidence() -> None:
    source = (HWREPO / "design_lint_power_connector_supply_coverage_review.py").read_text(
        encoding="utf-8"
    )

    assert "source_matched_connector_pin_evidence" in source
    assert "interface_catalog_sha256" in source
    assert "native_netlist_sha256" in source
    assert "power_connectivity_configured" in source
