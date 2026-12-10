"""Keep active return-rule owners connected to fixtures and saved-report replay."""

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

pytestmark = [pytest.mark.design_lint, pytest.mark.return_path_lint, pytest.mark.architecture]

_REPORT_REPLAY_BY_RULE = {
    "component.repeated_return_pin_function": (
        "tests/test_design_lint_report_return_domain_sources.py",
    ),
    "component.unconnected_return_pin": ("tests/test_design_lint_report_return_domain_sources.py",),
    "connector.no_connected_return": ("tests/test_design_lint_report_return_domain_sources.py",),
    "connector.return_pin_on_positive_rail": (
        "tests/test_design_lint_report_return_domain_sources.py",
    ),
    "connector.unconnected_return_pin": ("tests/test_design_lint_report_return_domain_sources.py",),
    "net.numbered_returns": ("tests/test_design_lint_report_return_domain_sources.py",),
    "net.return_labels_without_pin_roles": (
        "tests/test_design_lint_report_return_domain_sources.py",
    ),
    "connector.return_distribution": (
        "tests/test_design_lint_component_coverage_finding_consistency.py",
    ),
}
_ROUTE_GUARD_SOURCES = ("kicad_tooling/hwrepo/design_lint_catalog.py",)


def test_active_return_owners_map_catalogued_fixtures_and_report_routes() -> None:
    catalog = rule_catalog(theme="returns", status="active")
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
        expected_tests[owner].update(_REPORT_REPLAY_BY_RULE.get(rule.rule_id, ()))

    for source in _ROUTE_GUARD_SOURCES:
        expected_tests[source].add(
            "tests/test_design_lint_return_owner_source_test_map_architecture.py"
        )

    policy = tomllib.loads((REPO_ROOT / "quality-gates.toml").read_text(encoding="utf-8"))
    rows = policy["checks"]["source_test_coverage"]["relationships"]
    mapped = {row["source"]: set(row["tests"]) for row in rows}
    missing = {
        owner: sorted(tests - mapped.get(owner, set()))
        for owner, tests in expected_tests.items()
        if tests - mapped.get(owner, set())
    }

    assert not unresolved, f"Active return fixtures must resolve: {unresolved}"
    assert expected_tests, "The active return-rule catalog should declare owners and tests"
    assert len(mapped) == len(rows), "Source/test map source paths must be unique"
    assert not missing, (
        "Every active return predicate owner must map its catalogued fixtures, "
        "saved-report replay, and route guard: "
        f"{missing}"
    )
