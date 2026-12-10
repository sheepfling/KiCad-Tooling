"""Keep active component rule owners and catalog fixtures in Alphus's route map."""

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

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.architecture]


def test_active_component_owners_map_catalogued_fixtures_to_direct_test_routes() -> None:
    catalog = rule_catalog(theme="components", status="active")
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
    missing = {
        owner: sorted(tests - mapped.get(owner, set()))
        for owner, tests in expected_tests.items()
        if tests - mapped.get(owner, set())
    }

    assert not unresolved, f"Active component fixtures must resolve: {unresolved}"
    assert expected_tests, "The active component rule catalog should declare owners and tests"
    assert not missing, (
        "Every active component predicate owner must map its catalogued fault, "
        f"valid-control, and metamorphic suites: {missing}"
    )


def test_source_map_guard_suites_route_to_catalog_and_policy_sources() -> None:
    guard_paths = {
        path.relative_to(REPO_ROOT).as_posix()
        for path in (REPO_ROOT / "tests").glob("test_design_lint_*source_test_map_architecture.py")
    }
    policy = tomllib.loads((REPO_ROOT / "quality-gates.toml").read_text(encoding="utf-8"))
    rows = policy["checks"]["source_test_coverage"]["relationships"]
    mapped = {row["source"]: set(row["tests"]) for row in rows}
    expected_sources = ("kicad_tooling/hwrepo/design_lint_catalog.py",)
    missing = {
        source: sorted(guard_paths - mapped.get(source, set()))
        for source in expected_sources
        if guard_paths - mapped.get(source, set())
    }

    assert guard_paths, "Design-lint source-map architecture guards should be discoverable"
    assert not missing, (
        "Architecture guards exercise the policy/catalog sources, not each predicate owner: "
        f"{missing}"
    )
