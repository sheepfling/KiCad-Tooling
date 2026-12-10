"""Connect PCB inventory predicates to fixtures and schema-44 replay."""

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

_OWNER_RULES = {
    "pcb.schematic_component_inventory": "kicad_tooling/hwrepo/pcb_component_inventory.py",
    "pcb.schematic_pcb_dnp_mismatch": "kicad_tooling/hwrepo/pcb_component_population.py",
    "pcb.schematic_pcb_value_mismatch": "kicad_tooling/hwrepo/pcb_component_values.py",
    "pcb.schematic_pcb_pad_net_mismatch": "kicad_tooling/hwrepo/pcb_pad_net_comparison.py",
    "pcb.board_only_footprint": "kicad_tooling/hwrepo/pcb_board_only_footprints.py",
    "pcb.required_fitted_reference": "kicad_tooling/hwrepo/pcb_required_fitted_reference_checks.py",
}
_REPORT_REPLAY = "tests/test_design_lint_report_pcb_inventory_replay.py"
_ROUTE_GUARD = "tests/test_design_lint_pcb_inventory_source_test_map_architecture.py"
_ROUTE_GUARD_SOURCES = (
    "kicad_tooling/hwrepo/design_lint_catalog.py",
    "kicad_tooling/hwrepo/design_lint_pcb_inventory_candidates.py",
    "kicad_tooling/hwrepo/design_lint_report_pcb_inventory_validation.py",
)


def test_active_pcb_inventory_owners_map_catalogued_fixtures_and_replay() -> None:
    rules = tuple(rule for rule in rule_catalog(theme="pcb", status="active").rules)
    cohort = {rule.rule_id: rule for rule in rules if rule.rule_id in _OWNER_RULES}
    assert set(cohort) == set(_OWNER_RULES)

    expected: dict[str, set[str]] = defaultdict(set)
    unresolved: list[str] = []
    for rule_id, rule in cohort.items():
        owner = implementation_source_path(rule.implementation_owner)
        assert owner == _OWNER_RULES[rule_id]
        for reference in rule_fixture_references(rule):
            fixture = fixture_module_path(reference)
            if fixture is None:
                unresolved.append(reference)
            else:
                expected[owner].add(fixture.relative_to(REPO_ROOT).as_posix())
        expected[owner].update({_REPORT_REPLAY, _ROUTE_GUARD})

    for source in _ROUTE_GUARD_SOURCES:
        expected[source].add(_ROUTE_GUARD)
        if source in {
            "kicad_tooling/hwrepo/design_lint_pcb_inventory_candidates.py",
            "kicad_tooling/hwrepo/design_lint_report_pcb_inventory_validation.py",
        }:
            expected[source].add(_REPORT_REPLAY)

    policy = tomllib.loads((REPO_ROOT / "quality-gates.toml").read_text(encoding="utf-8"))
    rows = policy["checks"]["source_test_coverage"]["relationships"]
    mapped = {row["source"]: set(row["tests"]) for row in rows}
    missing = {
        source: sorted(tests - mapped.get(source, set()))
        for source, tests in expected.items()
        if tests - mapped.get(source, set())
    }

    assert not unresolved, f"Catalogued PCB inventory fixtures must resolve: {unresolved}"
    assert len(mapped) == len(rows), "Source/test map source paths must be unique"
    assert not missing, f"PCB inventory source/test routes are incomplete: {missing}"
