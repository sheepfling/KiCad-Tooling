"""Keep the DRC exclusion owner, fixtures, and report route connected."""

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

_OWNER_SOURCE = "kicad_tooling/hwrepo/pcb_drc_exclusion_review.py"
_ROUTE_TEST = "tests/test_pcb_drc_exclusion_report_source_route.py"
_ROUTE_GUARD = "tests/test_design_lint_pcb_drc_exclusion_source_test_map_architecture.py"
_ROUTE_SOURCES = (
    "kicad_tooling/hwrepo/design_lint_catalog.py",
    "kicad_tooling/hwrepo/pcb_drc_project_settings.py",
    "kicad_tooling/hwrepo/pcb_drc_exclusion_report_source_capture.py",
    "kicad_tooling/hwrepo/pcb_drc_exclusion_report_source_models.py",
    "kicad_tooling/hwrepo/pcb_drc_exclusion_report_source_service.py",
    "kicad_tooling/hwrepo/design_lint_report_pcb_drc_exclusion_validation.py",
    "kicad_tooling/hwrepo/design_lint_report_pcb_drc_exclusion_models.py",
    "kicad_tooling/hwrepo/design_lint_report_status_validation.py",
    "kicad_tooling/hwrepo/design_lint_evaluation_types.py",
    "kicad_tooling/hwrepo/design_lint_evaluation_preparation.py",
    "kicad_tooling/hwrepo/design_lint_evaluation_report_inputs.py",
    "kicad_tooling/hwrepo/design_lint_evaluation_report.py",
    "kicad_tooling/hwrepo/design_lint_evaluator.py",
    "kicad_tooling/hwrepo/design_lint_report_models.py",
    "kicad_tooling/hwrepo/design_lint_project_inspection.py",
    _OWNER_SOURCE,
)


def test_active_exclusion_owner_and_catalogued_fixtures_have_direct_test_routes() -> None:
    owners = tuple(
        rule
        for rule in rule_catalog(theme="pcb", status="active").rules
        if implementation_source_path(rule.implementation_owner) == _OWNER_SOURCE
    )
    expected: dict[str, set[str]] = defaultdict(set)
    unresolved: list[str] = []

    for rule in owners:
        for reference in rule_fixture_references(rule):
            fixture = fixture_module_path(reference)
            if fixture is None:
                unresolved.append(reference)
            else:
                expected[_OWNER_SOURCE].add(fixture.relative_to(REPO_ROOT).as_posix())

    assert owners, "The active PCB catalog must preserve the DRC exclusion owner"
    expected[_OWNER_SOURCE].update({_ROUTE_TEST, _ROUTE_GUARD})
    for source in _ROUTE_SOURCES:
        expected[source].add(_ROUTE_GUARD)
        expected[source].add(_ROUTE_TEST)

    policy = tomllib.loads((REPO_ROOT / "quality-gates.toml").read_text(encoding="utf-8"))
    rows = policy["checks"]["source_test_coverage"]["relationships"]
    mapped = {row["source"]: set(row["tests"]) for row in rows}
    missing = {
        source: sorted(tests - mapped.get(source, set()))
        for source, tests in expected.items()
        if tests - mapped.get(source, set())
    }

    assert not unresolved, f"Catalogued DRC exclusion fixtures must resolve: {unresolved}"
    assert len(mapped) == len(rows), "Source/test map source paths must be unique"
    assert not missing, f"DRC exclusion source/test routes are incomplete: {missing}"


def test_project_inspection_routes_one_retained_scan_to_evaluation_and_freshness() -> None:
    path = REPO_ROOT / "kicad_tooling/hwrepo/design_lint_project_inspection.py"
    module = ast.parse(path.read_text(encoding="utf-8"))
    calls = {
        node.func.id
        for node in ast.walk(module)
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
    }
    source = path.read_text(encoding="utf-8")

    assert "capture_pcb_drc_exclusion_report_source_review" in calls
    assert "pcb_drc_exclusion_report_source_scan=pcb_drc_exclusion_report_source_scan" in source
    assert "pcb_drc_exclusion_source_review.candidates" in source
    assert "pcb_drc_exclusion_source_review.issue" in source
    assert "digest(repo_path(root, pcb_drc_exclusion_report_source_scan.project_path))" in source
