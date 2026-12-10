"""Guard the typed source route for complete saved USB peer reports."""

from __future__ import annotations

import ast
import tomllib
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.design_lint_catalog import rule_catalog
from tests.design_lint_fixture_reachability import (
    fixture_module_path,
    implementation_source_path,
    rule_fixture_references,
)
from tests.lint_architecture_support import (
    HWREPO,
    IMPLEMENTATION_MAX_LINES,
    REPO_ROOT,
    line_count,
)

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.interface_lint,
    pytest.mark.evidence_lint,
    pytest.mark.architecture,
]

USB_PEER_REPLAY_MODULES = (
    "design_lint_usb_peer_group_candidates.py",
    "design_lint_usb_peer_report_replay.py",
    "design_lint_report_usb_peer_group_validation.py",
)
USB_PEER_REPLAY_SOURCE_ROWS = (
    "kicad_tooling/hwrepo/design_lint_usb_peer_report_replay.py",
    "kicad_tooling/hwrepo/design_lint_report_usb_peer_group_validation.py",
)
USB_PEER_REPLAY_TESTS = (
    "tests/test_design_lint_architecture_usb_peer_group_replay.py",
    "tests/test_design_lint_report_usb_peer_group_replay.py",
)
USB_PEER_GROUP_RULE_IDS = frozenset(
    {
        "bus.usb_peer_reference_review",
        "bus.usb_peer_data_pair_crossed",
        "bus.usb_generic_connector_phy_pair_review",
        "bus.usb_unmapped_multi_pin_topology",
    }
)


def _syntax_tree(path: Path) -> ast.Module:
    return ast.parse(path.read_text(encoding="utf-8"), filename=path.name)


def test_usb_peer_replay_modules_stay_small_and_route_to_the_group_owner() -> None:
    paths = tuple(HWREPO / name for name in USB_PEER_REPLAY_MODULES)
    sizes = {path.name: line_count(path) for path in paths}
    assert all(path.is_file() for path in paths)
    assert all(lines < IMPLEMENTATION_MAX_LINES for lines in sizes.values())

    replay_tree = _syntax_tree(HWREPO / "design_lint_usb_peer_report_replay.py")
    imported_modules = {
        alias.name
        for node in replay_tree.body
        if isinstance(node, ast.ImportFrom)
        for alias in node.names
    }
    assert "usb_peer_group_candidates" in imported_modules
    assert "scan_usb_peer_reference_reviews" in imported_modules

    replay_functions = {node.name for node in replay_tree.body if isinstance(node, ast.FunctionDef)}
    assert replay_functions == {"replay_usb_peer_report_inputs"}


def test_report_validator_joins_netlist_map_and_reviewed_connector_scope() -> None:
    path = HWREPO / "design_lint_report_usb_peer_group_validation.py"
    tree = _syntax_tree(path)
    attributes = {node.attr for node in ast.walk(tree) if isinstance(node, ast.Attribute)}
    names = {node.id for node in ast.walk(tree) if isinstance(node, ast.Name)}

    assert "protocol_source_scan" in attributes
    assert "observed_netlist" in attributes
    assert "usb_data_path_candidate_source_scan" in attributes
    assert "reviewed_connector_references" in attributes
    assert "replay_usb_peer_report_inputs" in names
    assert "usb_peer_reference_coverage_for_mode" in names
    assert "validate_report_candidate_projection" in names


def test_source_test_gate_declares_both_replay_owners_and_regressions() -> None:
    config = tomllib.loads((REPO_ROOT / "quality-gates.toml").read_text(encoding="utf-8"))
    relationships = config["checks"]["source_test_coverage"]["relationships"]
    for source in USB_PEER_REPLAY_SOURCE_ROWS:
        row = next(item for item in relationships if item["source"] == source)
        assert set(USB_PEER_REPLAY_TESTS) <= set(row["tests"])


def test_active_usb_peer_rule_owners_map_fixtures_and_saved_report_replay() -> None:
    catalog = rule_catalog(theme="interfaces", status="active")
    rules = tuple(rule for rule in catalog.rules if rule.rule_id in USB_PEER_GROUP_RULE_IDS)
    assert {rule.rule_id for rule in rules} == USB_PEER_GROUP_RULE_IDS

    expected_tests: dict[str, set[str]] = {}
    unresolved: list[str] = []
    for rule in rules:
        owner = implementation_source_path(rule.implementation_owner)
        expected_tests.setdefault(owner, set()).update(USB_PEER_REPLAY_TESTS)
        for reference in rule_fixture_references(rule):
            module = fixture_module_path(reference)
            if module is None:
                unresolved.append(reference)
            else:
                expected_tests[owner].add(module.relative_to(REPO_ROOT).as_posix())

    config = tomllib.loads((REPO_ROOT / "quality-gates.toml").read_text(encoding="utf-8"))
    relationships = config["checks"]["source_test_coverage"]["relationships"]
    mapped = {item["source"]: set(item["tests"]) for item in relationships}
    assert len(mapped) == len(relationships), "source/test map sources must be unique"
    missing = {
        owner: sorted(tests - mapped.get(owner, set()))
        for owner, tests in expected_tests.items()
        if tests - mapped.get(owner, set())
    }

    assert not unresolved, f"Active USB peer fixtures must resolve: {unresolved}"
    assert not missing, (
        "Each active USB peer predicate owner must map its catalogued fixtures and saved-report "
        f"route: {missing}"
    )
