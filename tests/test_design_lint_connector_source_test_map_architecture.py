"""Keep active connector rule owners and catalog fixtures in Alphus's map."""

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
    pytest.mark.connector_lint,
    pytest.mark.architecture,
]


def test_active_connector_rule_owners_and_catalog_fixtures_are_mapped() -> None:
    catalog = rule_catalog(theme="connectors", status="active")
    policy_path = REPO_ROOT / "quality-gates.toml"
    policy = tomllib.loads(policy_path.read_text(encoding="utf-8"))
    relationships = policy["checks"]["source_test_coverage"]["relationships"]
    mapped = {item["source"]: set(item["tests"]) for item in relationships}
    assert len(mapped) == len(relationships), "source/test map sources must be unique"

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

    missing: dict[str, list[str]] = {}
    for owner, tests in expected_tests.items():
        missing_tests = tests - mapped.get(owner, set())
        if missing_tests:
            missing[owner] = sorted(missing_tests)

    assert not unresolved, f"Active connector rule fixtures must resolve: {unresolved}"
    assert expected_tests, "The active connector catalog should declare owners and tests"
    assert not missing, (
        "Every active connector owner must map its catalogued fault, control, "
        "and metamorphic suites: "
        f"{missing}"
    )
