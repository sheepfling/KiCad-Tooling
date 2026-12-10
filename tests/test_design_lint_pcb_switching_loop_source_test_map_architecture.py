"""Connect switching-loop predicates to catalog fixtures and report replay."""

from __future__ import annotations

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

_RULE_ID = "pcb.switching_loop_geometry"
_REPORT_REPLAY = "tests/test_design_lint_report_pcb_switching_loop_replay.py"
_EVIDENCE_OWNER = "tests/test_design_lint_architecture_report_evidence_owners.py"
_ROUTE_GUARD = "tests/test_design_lint_pcb_switching_loop_source_test_map_architecture.py"

_ROUTE_TESTS = {
    "kicad_tooling/hwrepo/design_lint_pcb_requirement_candidates.py": {
        "tests/test_pcb_switching_loop_geometry.py",
        "tests/test_pcb_switching_loop_routes.py",
        _REPORT_REPLAY,
    },
    "kicad_tooling/hwrepo/design_lint_pcb_switching_loop_candidate_evidence.py": {
        "tests/test_pcb_switching_loop_geometry.py",
        "tests/test_pcb_switching_loop_routes.py",
        _REPORT_REPLAY,
    },
    "kicad_tooling/hwrepo/pcb_switching_loop_models.py": {
        "tests/test_pcb_switching_loop_geometry.py",
        "tests/test_pcb_switching_loop_routes.py",
        _REPORT_REPLAY,
    },
    "kicad_tooling/hwrepo/design_lint_report_pcb_coverage_evidence.py": {
        _EVIDENCE_OWNER,
        _REPORT_REPLAY,
    },
    "kicad_tooling/hwrepo/design_lint_report_pcb_switching_loop_validation.py": {
        _EVIDENCE_OWNER,
        _REPORT_REPLAY,
    },
    "kicad_tooling/hwrepo/design_lint_report_evidence_validation.py": {
        _EVIDENCE_OWNER,
        _REPORT_REPLAY,
    },
    "kicad_tooling/hwrepo/design_lint_report_candidate_validation.py": {_REPORT_REPLAY},
    "kicad_tooling/hwrepo/design_lint_report_status_validation.py": {
        _EVIDENCE_OWNER,
        _REPORT_REPLAY,
    },
    "kicad_tooling/hwrepo/design_lint_report_models.py": {
        _EVIDENCE_OWNER,
        _REPORT_REPLAY,
    },
    "kicad_tooling/hwrepo/design_lint_report_validation_model.py": {
        _EVIDENCE_OWNER,
        _REPORT_REPLAY,
    },
}


def test_switching_loop_rule_and_report_route_are_declared_in_source_test_map() -> None:
    rules = tuple(rule for rule in rule_catalog(theme="pcb", status="active").rules)
    rule = next((item for item in rules if item.rule_id == _RULE_ID), None)
    assert rule is not None

    owner = implementation_source_path(rule.implementation_owner)
    expected: dict[str, set[str]] = defaultdict(set)
    unresolved: list[str] = []
    for reference in rule_fixture_references(rule):
        fixture = fixture_module_path(reference)
        if fixture is None:
            unresolved.append(reference)
        else:
            expected[owner].add(fixture.relative_to(REPO_ROOT).as_posix())
    expected[owner].update({_REPORT_REPLAY, _ROUTE_GUARD})

    for source, test_modules in _ROUTE_TESTS.items():
        expected[source].update(test_modules)
        expected[source].add(_ROUTE_GUARD)

    for source in ("kicad_tooling/hwrepo/design_lint_catalog.py",):
        expected[source].add(_ROUTE_GUARD)

    config = tomllib.loads((REPO_ROOT / "quality-gates.toml").read_text(encoding="utf-8"))
    rows = config["checks"]["source_test_coverage"]["relationships"]
    mapped = {row["source"]: set(row["tests"]) for row in rows}
    missing = {
        source: sorted(test_modules - mapped.get(source, set()))
        for source, test_modules in expected.items()
        if test_modules - mapped.get(source, set())
    }

    assert not unresolved, f"Catalogued switching-loop fixtures must resolve: {unresolved}"
    assert len(mapped) == len(rows), "Source/test map source paths must be unique"
    assert not missing, f"Switching-loop routes are missing source/test edges: {missing}"
