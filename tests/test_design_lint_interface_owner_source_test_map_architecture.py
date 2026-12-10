"""Keep active interface rule owners and catalog fixtures in Alphus's route map."""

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
    pytest.mark.interface_lint,
    pytest.mark.architecture,
]


def test_active_interface_owners_map_catalogued_fixtures_to_direct_test_routes() -> None:
    catalog = rule_catalog(theme="interfaces", status="active")
    expected_tests: dict[str, set[str]] = defaultdict(set)
    unresolved: list[str] = []
    for rule in catalog.rules:
        owner = implementation_source_path(rule.implementation_owner)
        for reference in rule_fixture_references(rule):
            module = fixture_module_path(reference)
            if module is None:
                unresolved.append(reference)
            else:
                expected_tests[owner].add(module.relative_to(REPO_ROOT).as_posix())

    policy = tomllib.loads((REPO_ROOT / "quality-gates.toml").read_text(encoding="utf-8"))
    rows = policy["checks"]["source_test_coverage"]["relationships"]
    mapped = {row["source"]: set(row["tests"]) for row in rows}
    assert len(mapped) == len(rows), "source/test map sources must be unique"
    missing: dict[str, list[str]] = {}
    for owner, tests in expected_tests.items():
        missing_tests = tests - mapped.get(owner, set())
        if missing_tests:
            missing[owner] = sorted(missing_tests)

    assert not unresolved, f"Active interface fixtures must resolve: {unresolved}"
    assert not missing, (
        "Every active interface predicate owner must map its catalogued fixtures "
        f"and this guard: {missing}"
    )
