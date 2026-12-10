"""Connect custom PCB DRC rule owners to catalogued fixtures."""

from __future__ import annotations

import ast
import tomllib
from collections import defaultdict

import pytest

from kicad_tooling.hwrepo.design_lint_catalog import rule_catalog
from tests.design_lint_fixture_reachability import (
    fixture_module_path,
    implementation_source_path,
    rule_fixture_references,
)
from tests.lint_architecture_support import REPO_ROOT

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.pcb_lint,
    pytest.mark.evidence_lint,
    pytest.mark.architecture,
]

_OWNER_RULES = {
    "pcb.differential_pair_rule_coverage": (
        "kicad_tooling/hwrepo/pcb_drc_rule_coverage.py#compare_native_rules"
    ),
    "pcb.signal_path_rule_coverage": (
        "kicad_tooling/hwrepo/pcb_drc_rule_coverage.py#compare_native_signal_path_rules"
    ),
    "pcb.mechanical_edge_clearance_rule_coverage": (
        "kicad_tooling/hwrepo/pcb_mechanical_edge_clearance.py#mechanical_edge_rule_coverage_issue"
    ),
}
_ROUTE_GUARD = "tests/test_design_lint_pcb_drc_rule_coverage_source_test_map_architecture.py"
_REPORT_REPLAY = "tests/test_design_lint_report_pcb_drc_rule_coverage_replay.py"
_ROUTE_TESTS = {
    "kicad_tooling/hwrepo/design_lint.py": {
        "tests/test_pcb_drc_coverage.py",
        "tests/test_pcb_signal_path_coverage.py",
    },
    "kicad_tooling/hwrepo/design_lint_pcb_geometry_scan.py": {
        "tests/test_pcb_signal_path_coverage.py",
        "tests/test_pcb_signal_path_native.py",
    },
    "kicad_tooling/hwrepo/design_lint_pcb_requirement_candidates.py": {
        "tests/test_pcb_drc_coverage.py",
        "tests/test_pcb_signal_path_coverage.py",
        _REPORT_REPLAY,
    },
    "kicad_tooling/hwrepo/pcb_drc_rule_parser.py": {
        "tests/test_pcb_drc_clearance_clamp.py",
        "tests/test_pcb_drc_coverage.py",
        "tests/test_pcb_drc_layer_scope.py",
        "tests/test_pcb_drc_precedence.py",
        "tests/test_pcb_drc_text_variables.py",
        "tests/test_pcb_mechanical_edge_clearance.py",
        "tests/test_pcb_mechanical_edge_clearance_native.py",
        "tests/test_pcb_mechanical_edge_precedence.py",
        "tests/test_pcb_signal_path_coverage.py",
        "tests/test_pcb_signal_path_edge_clearance.py",
        "tests/test_pcb_signal_path_native.py",
        "tests/test_pcb_dru_rule_report_source_route.py",
    },
    "kicad_tooling/hwrepo/pcb_mechanical_edge_clearance.py": {
        "tests/test_design_lint_determinism_pcb_mechanical_edge.py",
        "tests/test_pcb_drc_clearance_clamp.py",
        "tests/test_pcb_drc_text_variables.py",
        "tests/test_pcb_mechanical_edge_clearance.py",
        "tests/test_pcb_mechanical_edge_clearance_native.py",
        "tests/test_pcb_mechanical_edge_precedence.py",
    },
    "kicad_tooling/hwrepo/pcb_mechanical_edge_candidate_evidence.py": {
        "tests/test_design_lint_architecture_pcb_mechanical_edge.py",
        "tests/test_pcb_mechanical_edge_clearance.py",
    },
    "kicad_tooling/hwrepo/pcb_mechanical_edge_models.py": {
        "tests/test_design_lint_architecture_pcb_mechanical_edge.py",
        "tests/test_pcb_mechanical_edge_clearance.py",
    },
    "kicad_tooling/hwrepo/design_lint_pcb_differential_pair_coverage_evidence.py": {
        "tests/test_design_lint_architecture_pcb_differential_pair_candidate_evidence.py",
        "tests/test_pcb_drc_coverage.py",
        _REPORT_REPLAY,
    },
    "kicad_tooling/hwrepo/design_lint_pcb_signal_path_coverage_evidence.py": {
        "tests/test_design_lint_architecture_pcb_signal_path_candidate_evidence.py",
        "tests/test_pcb_signal_path_coverage.py",
        _REPORT_REPLAY,
    },
    "kicad_tooling/hwrepo/design_lint_report_pcb_drc_rule_coverage_evidence.py": {
        _REPORT_REPLAY,
        "tests/test_design_lint_architecture_report_evidence_owners.py",
    },
    "kicad_tooling/hwrepo/design_lint_report_pcb_drc_rule_coverage_validation.py": {
        _REPORT_REPLAY,
        "tests/test_design_lint_architecture_report_evidence_owners.py",
    },
    "kicad_tooling/hwrepo/design_lint_report_evidence_validation.py": {
        _REPORT_REPLAY,
        "tests/test_design_lint_architecture_report_evidence_owners.py",
        "tests/test_design_lint_report_validation_routes.py",
    },
    "kicad_tooling/hwrepo/design_lint_report_validation_model.py": {
        _REPORT_REPLAY,
        "tests/test_design_lint_architecture_report_evidence_owners.py",
    },
    "kicad_tooling/hwrepo/design_lint_report_models.py": {
        _REPORT_REPLAY,
        "tests/test_design_lint_architecture_report_evidence_owners.py",
    },
    "kicad_tooling/hwrepo/design_lint_report_candidate_validation.py": {
        _REPORT_REPLAY,
    },
    "kicad_tooling/hwrepo/design_lint_project_inspection.py": {
        _ROUTE_GUARD,
        "tests/test_pcb_mechanical_edge_clearance.py",
    },
}
_POLICY_SOURCES = ("kicad_tooling/hwrepo/design_lint_catalog.py",)


def test_active_pcb_drc_coverage_owners_map_fixtures_and_report_routes() -> None:
    rules = tuple(rule for rule in rule_catalog(theme="pcb", status="active").rules)
    cohort = {rule.rule_id: rule for rule in rules if rule.rule_id in _OWNER_RULES}
    assert set(cohort) == set(_OWNER_RULES)

    expected: dict[str, set[str]] = defaultdict(set)
    unresolved: list[str] = []
    for rule_id, rule in cohort.items():
        owner_reference = _OWNER_RULES[rule_id]
        assert rule.implementation_owner == owner_reference
        owner = implementation_source_path(rule.implementation_owner)
        for reference in rule_fixture_references(rule):
            fixture = fixture_module_path(reference)
            if fixture is None:
                unresolved.append(reference)
            else:
                expected[owner].add(fixture.relative_to(REPO_ROOT).as_posix())
        expected[owner].add(_ROUTE_GUARD)

    for source, test_modules in _ROUTE_TESTS.items():
        expected[source].update(test_modules)
        expected[source].add(_ROUTE_GUARD)
    for source in _POLICY_SOURCES:
        expected[source].add(_ROUTE_GUARD)

    policy = tomllib.loads((REPO_ROOT / "quality-gates.toml").read_text(encoding="utf-8"))
    rows = policy["checks"]["source_test_coverage"]["relationships"]
    mapped = {row["source"]: set(row["tests"]) for row in rows}
    missing = {
        source: sorted(test_modules - mapped.get(source, set()))
        for source, test_modules in expected.items()
        if test_modules - mapped.get(source, set())
    }

    assert not unresolved, f"Catalogued PCB DRC fixtures must resolve: {unresolved}"
    assert len(mapped) == len(rows), "Source/test map source paths must be unique"
    assert not missing, f"PCB DRC rule routes are missing source/test edges: {missing}"


def test_project_inspection_dispatches_mechanical_edge_candidates() -> None:
    source_path = REPO_ROOT / "kicad_tooling/hwrepo/design_lint_project_inspection.py"
    tree = ast.parse(source_path.read_text(encoding="utf-8"), filename=str(source_path))
    request_function = next(
        node
        for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name == "inspect_design_lint_request"
    )
    candidate_assignment = any(
        isinstance(node, ast.Assign)
        and any(
            isinstance(target, ast.Name) and target.id == "mechanical_edge_rule_candidates"
            for target in node.targets
        )
        and any(
            isinstance(call, ast.Call)
            and isinstance(call.func, ast.Name)
            and call.func.id == "mechanical_edge_rule_coverage_candidates"
            for call in ast.walk(node.value)
        )
        for node in ast.walk(request_function)
    )
    aggregation_assignment = any(
        isinstance(node, ast.Assign)
        and any(
            isinstance(target, ast.Name) and target.id == "pcb_dru_rule_candidates"
            for target in node.targets
        )
        and any(
            isinstance(item, ast.Name) and item.id == "mechanical_edge_rule_candidates"
            for item in ast.walk(node.value)
        )
        for node in ast.walk(request_function)
    )

    assert candidate_assignment, "Project inspection must run the mechanical-edge owner."
    assert aggregation_assignment, "Mechanical-edge results must reach the DRC evaluator input."
