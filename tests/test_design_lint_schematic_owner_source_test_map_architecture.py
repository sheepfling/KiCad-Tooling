"""Keep active schematic rule owners connected to their fault and replay tests."""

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

pytestmark = [pytest.mark.design_lint, pytest.mark.schematic_lint, pytest.mark.architecture]

_REPORT_REPLAY = "tests/test_design_lint_report_schematic_geometry_source.py"


def test_active_schematic_owners_map_fixtures_and_saved_report_replay() -> None:
    catalog = rule_catalog(theme="schematic", status="active")
    expected_tests: dict[str, set[str]] = defaultdict(set)
    unresolved: list[str] = []

    for rule in catalog.rules:
        owner = implementation_source_path(rule.implementation_owner)
        expected_tests[owner].add(_REPORT_REPLAY)
        for reference in rule_fixture_references(rule):
            module = fixture_module_path(reference)
            if module is None:
                unresolved.append(reference)
            else:
                expected_tests[owner].add(module.relative_to(REPO_ROOT).as_posix())

    policy = tomllib.loads((REPO_ROOT / "quality-gates.toml").read_text(encoding="utf-8"))
    rows = policy["checks"]["source_test_coverage"]["relationships"]
    mapped = {row["source"]: set(row["tests"]) for row in rows}
    missing = {
        owner: sorted(tests - mapped.get(owner, set()))
        for owner, tests in expected_tests.items()
        if tests - mapped.get(owner, set())
    }

    assert not unresolved, f"Active schematic fixtures must resolve: {unresolved}"
    assert expected_tests, "The active schematic rule catalog should declare owners and tests"
    assert not missing, (
        "Every active schematic predicate owner must map its catalogued fault, "
        "valid-control, and metamorphic suites plus saved-report replay: "
        f"{missing}"
    )
