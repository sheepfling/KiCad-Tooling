"""Guard typed evidence ownership for connector and return-domain candidates."""

from __future__ import annotations

import ast

import pytest

from kicad_tooling.hwrepo.design_lint_catalog import rule_catalog
from tests.design_lint_rule_selector_support import collect_rule_nodes
from tests.lint_architecture_support import HWREPO, IMPLEMENTATION_MAX_LINES, line_count

pytestmark = [
    pytest.mark.architecture,
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.return_path_lint,
    pytest.mark.evidence_lint,
]

_SOURCE_LOOPS = {
    "connectors_without_connected_return",
    "return_net_groups",
    "return_label_groups_without_pin_roles",
}


def test_return_domain_projector_has_a_small_theme_owner() -> None:
    owner = HWREPO / "design_lint_return_candidate_evidence.py"
    adapter = HWREPO / "design_lint_return_domain_candidates.py"
    regression = HWREPO.parent.parent / "tests" / "test_return_candidate_evidence.py"
    owner_tree = ast.parse(owner.read_text(encoding="utf-8"), filename=owner.name)

    assert line_count(owner) < IMPLEMENTATION_MAX_LINES
    assert line_count(adapter) < IMPLEMENTATION_MAX_LINES
    assert line_count(regression) < IMPLEMENTATION_MAX_LINES
    assert any(
        isinstance(node, ast.FunctionDef) and node.name == "project_return_candidate_evidence"
        for node in owner_tree.body
    )
    assert any(
        isinstance(node, ast.ClassDef) and node.name == "ReturnDomainCandidate"
        for node in owner_tree.body
    )


def test_each_return_scan_loop_uses_its_typed_source_variant() -> None:
    path = HWREPO / "design_lint_return_domain_candidates.py"
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=path.name)
    adapter = next(
        node
        for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name == "return_domain_candidates"
    )
    loops = {
        node.iter.func.id: node
        for node in ast.walk(adapter)
        if isinstance(node, ast.For)
        and isinstance(node.iter, ast.Call)
        and isinstance(node.iter.func, ast.Name)
    }

    assert _SOURCE_LOOPS <= loops.keys()
    for source_name in _SOURCE_LOOPS:
        loop = loops[source_name]
        assert any(
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr == "from_source_evidence"
            for node in ast.walk(loop)
        ), source_name
        assert not any(
            isinstance(node, ast.keyword) and node.arg == "evidence" for node in ast.walk(loop)
        ), source_name


def test_positive_rail_predicate_uses_the_return_source_projector() -> None:
    path = HWREPO / "connector_return_supply.py"
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=path.name)
    calls = tuple(node for node in ast.walk(tree) if isinstance(node, ast.Call))
    rule = next(
        item
        for item in rule_catalog().rules
        if item.rule_id == "connector.return_pin_on_positive_rail"
    )

    assert not any(
        isinstance(node.func, ast.Name)
        and node.func.id == "Candidate"
        and any(keyword.arg == "evidence" for keyword in node.keywords)
        for node in calls
    )
    assert any(
        ast.unparse(node.func) == "ReturnDomainCandidate.from_source_evidence" for node in calls
    )
    assert {
        "kicad_tooling/hwrepo/design_lint_return_candidate_evidence.py#ConnectorPositiveRailEvidence",
        "kicad_tooling/hwrepo/design_lint_return_candidate_evidence.py#ReturnDomainCandidate",
        "kicad_tooling/hwrepo/design_lint_return_candidate_evidence.py#project_return_candidate_evidence",
    } <= set(rule.implementation_refs)


def test_missing_connector_return_rule_owns_source_replay_evidence() -> None:
    rule = next(
        item for item in rule_catalog().rules if item.rule_id == "connector.no_connected_return"
    )

    assert {
        "kicad_tooling/hwrepo/design_lint_return_candidate_evidence.py#ConnectorNoReturnEvidence",
        "kicad_tooling/hwrepo/design_lint_return_candidate_evidence.py#connector_return_named_net_candidates",
        "kicad_tooling/hwrepo/design_lint_return_candidate_evidence.py#project_return_candidate_evidence",
    } <= set(rule.implementation_refs)
    assert (
        "tests.test_return_candidate_evidence.test_connector_no_return_evidence_rejects_a_group_from_another_netlist"
        in rule.fault_fixtures
    )
    assert (
        "tests.test_return_candidate_evidence.test_return_projection_preserves_the_typed_source_and_report_fields"
        in rule.valid_control_fixtures
    )
    assert (
        "tests.test_design_lint_mcp_parity_connector_returns.test_connector_without_return_cli_mcp_parity"
        in rule.fault_fixtures
    )
    assert {
        "tests.test_connector_no_connected_return_native_fixture_lane.test_no_connected_return_fixture_lane_exports_only_fault_and_control",
        "tests.test_connector_no_connected_return_native_fixture_lane.test_native_no_connected_return_fault_and_control_are_focused_and_repeatable",
    } <= set(rule.fault_fixtures)
    assert {
        "tests.test_connector_no_connected_return_native_fixture_lane.test_no_connected_return_fixture_lane_exports_only_fault_and_control",
        "tests.test_connector_no_connected_return_native_fixture_lane.test_native_no_connected_return_fault_and_control_are_focused_and_repeatable",
    } <= set(rule.valid_control_fixtures)
    assert "KICAD_RUN_NATIVE_CONNECTOR_FIXTURES" in rule.required_native_fixtures


def test_cross_interface_return_rule_owns_a_bounded_connector_predicate() -> None:
    owner = HWREPO / "connector_return_domain_variants.py"
    tree = ast.parse(owner.read_text(encoding="utf-8"), filename=owner.name)
    rule = next(
        item
        for item in rule_catalog().rules
        if item.rule_id == "connector.return_domains_across_interfaces"
    )
    expected_owner = (
        "kicad_tooling/hwrepo/connector_return_domain_variants.py#connector_return_domain_variants"
    )

    assert line_count(owner) < IMPLEMENTATION_MAX_LINES
    assert rule.theme == "returns"
    assert rule.default_mode == "review"
    assert rule.implementation_owner == expected_owner
    assert expected_owner in rule.implementation_refs
    assert any(
        isinstance(node, ast.FunctionDef) and node.name == "connector_return_domain_variants"
        for node in tree.body
    )
    assert (
        "tests.test_connector_return_domains_across_interfaces.test_one_connector_split_across_return_nets_is_not_cross_interface_evidence"
        in rule.valid_control_fixtures
    )


def test_cross_interface_return_selector_includes_fault_parity_and_native_cases() -> None:
    result = collect_rule_nodes("connector.return_domains_across_interfaces")

    assert result.returncode == 0, result.stdout + result.stderr
    for expected in (
        "tests/test_connector_return_domains_across_interfaces.py::test_split_unindexed_connector_returns_are_reviewed_by_default",
        "tests/test_verify_cross_interface_return_domains.py::test_cross_interface_return_policy_is_respected_at_both_gates",
        "tests/test_design_lint_mcp_parity_cross_interface_return_domains.py::test_cross_interface_return_review_matches_cli_and_mcp",
        "tests/test_verify_cross_interface_return_domains.py::test_split_cross_interface_returns_are_reviewed_by_default_at_both_gates",
        "tests/test_verify_cross_interface_return_domains.py::test_common_cross_interface_return_control_is_quiet_at_both_gates",
        "tests/test_connector_return_domains_native_fixture_lane.py::test_native_cross_interface_return_fault_and_common_control_are_repeatable",
    ):
        assert expected in result.stdout
    assert "tests/test_power_paths.py::" not in result.stdout
