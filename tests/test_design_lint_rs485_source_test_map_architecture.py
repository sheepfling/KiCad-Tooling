"""Keep active RS-485 rule owners and catalog fixtures in Alphus's map."""

from __future__ import annotations

import tomllib
from collections import defaultdict
from pathlib import Path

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


def test_active_rs485_rule_owners_and_catalog_fixtures_are_mapped() -> None:
    catalog = rule_catalog(theme="interfaces", status="active")
    policy_path = REPO_ROOT / "quality-gates.toml"
    policy = tomllib.loads(policy_path.read_text(encoding="utf-8"))
    relationships = policy["checks"]["source_test_coverage"]["relationships"]
    mapped = {item["source"]: set(item["tests"]) for item in relationships}
    assert len(mapped) == len(relationships), "source/test map sources must be unique"

    expected_tests: dict[str, set[str]] = defaultdict(set)
    unresolved: list[str] = []
    for rule in catalog.rules:
        owner = implementation_source_path(rule.implementation_owner)
        if not Path(owner).name.startswith("rs485_"):
            continue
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

    assert not unresolved, f"Active RS-485 rule fixtures must resolve: {unresolved}"
    assert expected_tests, "The active RS-485 rule catalog should declare owners and tests"
    assert not missing, (
        "Every active RS-485 owner must map its catalogued fault, control, and "
        f"metamorphic suites: {missing}"
    )
