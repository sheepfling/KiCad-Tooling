"""Keep custom PCB DRC rule owners connected to their catalogued fixtures."""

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

_OWNER_SOURCE = "kicad_tooling/hwrepo/pcb_dru_rule_review.py"
_ROUTE_GUARD_PATH = "tests/test_design_lint_pcb_dru_rule_source_test_map_architecture.py"
_ROUTE_GUARD_SOURCES = (
    "kicad_tooling/hwrepo/design_lint_catalog.py",
    "kicad_tooling/hwrepo/pcb_dru_rule_report_source_capture.py",
    "kicad_tooling/hwrepo/pcb_dru_rule_report_source_models.py",
    "kicad_tooling/hwrepo/design_lint_report_pcb_dru_rule_source_validation.py",
    "kicad_tooling/hwrepo/pcb_dru_rule_report_source_service.py",
    _OWNER_SOURCE,
)


def test_active_custom_drc_rule_owner_maps_catalogued_fixtures() -> None:
    catalog = rule_catalog(theme="pcb", status="active")
    owner_rules = tuple(
        rule
        for rule in catalog.rules
        if implementation_source_path(rule.implementation_owner) == _OWNER_SOURCE
    )
    expected_tests: dict[str, set[str]] = defaultdict(set)
    unresolved: list[str] = []

    for rule in owner_rules:
        for reference in rule_fixture_references(rule):
            module = fixture_module_path(reference)
            if module is None:
                unresolved.append(reference)
            else:
                expected_tests[_OWNER_SOURCE].add(module.relative_to(REPO_ROOT).as_posix())

    assert owner_rules, "The active PCB catalog should retain the custom DRC rule owner"
    expected_tests[_OWNER_SOURCE].add(_ROUTE_GUARD_PATH)
    expected_tests[_OWNER_SOURCE].add("tests/test_pcb_dru_rule_report_source_route.py")
    for source in (
        "kicad_tooling/hwrepo/pcb_dru_rule_report_source_capture.py",
        "kicad_tooling/hwrepo/pcb_dru_rule_report_source_models.py",
    ):
        expected_tests[source].add("tests/test_pcb_dru_rule_report_source_capture.py")
    for source in _ROUTE_GUARD_SOURCES:
        expected_tests[source].add(_ROUTE_GUARD_PATH)
    for source in (
        "kicad_tooling/hwrepo/pcb_dru_rule_report_source_capture.py",
        "kicad_tooling/hwrepo/pcb_dru_rule_report_source_models.py",
        "kicad_tooling/hwrepo/design_lint_report_pcb_dru_rule_source_validation.py",
        "kicad_tooling/hwrepo/pcb_dru_rule_report_source_service.py",
    ):
        expected_tests[source].add("tests/test_pcb_dru_rule_report_source_route.py")

    policy = tomllib.loads((REPO_ROOT / "quality-gates.toml").read_text(encoding="utf-8"))
    rows = policy["checks"]["source_test_coverage"]["relationships"]
    mapped = {row["source"]: set(row["tests"]) for row in rows}
    missing = {
        source: sorted(tests - mapped.get(source, set()))
        for source, tests in expected_tests.items()
        if tests - mapped.get(source, set())
    }

    assert not unresolved, f"Active custom DRC rule fixtures must resolve: {unresolved}"
    assert len(mapped) == len(rows), "Source/test map source paths must be unique"
    assert not missing, f"Custom DRC rule fixture routes are incomplete: {missing}"
