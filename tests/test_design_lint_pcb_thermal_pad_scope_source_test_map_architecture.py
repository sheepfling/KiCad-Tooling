"""Connect exposed-pad scope review to catalog fixtures and source-test routes."""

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

_RULE_ID = "pcb.explicit_thermal_pad_scope_unreviewed"
_OWNER = (
    "kicad_tooling/hwrepo/design_lint_pcb_thermal_pad_scope.py#"
    "explicit_thermal_pad_scope_candidates"
)
_OWNER_SOURCE = "kicad_tooling/hwrepo/design_lint_pcb_thermal_pad_scope.py"
_ROUTE_GUARD = "tests/test_design_lint_pcb_thermal_pad_scope_source_test_map_architecture.py"
_SOURCES = {
    _OWNER_SOURCE: {
        "tests/test_design_lint_report_pcb_thermal_pad_scope_replay.py",
        "tests/test_pcb_thermal_pad_scope.py",
        "tests/test_pcb_drc_exclusion_report_source_route.py",
        "tests/test_pcb_thermal_pad_scope_mcp_parity.py",
        "tests/test_pcb_thermal_pad_scope_native.py",
    },
    "kicad_tooling/hwrepo/design_lint_pcb_thermal_pad_scope_evidence.py": {
        "tests/test_design_lint_architecture_thermal_pad_scope.py",
        "tests/test_pcb_thermal_pad_scope.py",
        "tests/test_pcb_thermal_pad_scope_native.py",
    },
    "kicad_tooling/hwrepo/design_lint_pcb_thermal_pad_scope_report_sources.py": {
        "tests/test_design_lint_report_pcb_thermal_pad_scope_replay.py",
        "tests/test_pcb_drc_exclusion_report_source_route.py",
        "tests/test_pcb_thermal_pad_scope_mcp_parity.py",
    },
    "kicad_tooling/hwrepo/pcb_thermal_pad_scope_report_source_models.py": {
        "tests/test_design_lint_report_pcb_thermal_pad_scope_replay.py",
        "tests/test_pcb_drc_exclusion_report_source_route.py",
        "tests/test_pcb_thermal_pad_scope_mcp_parity.py",
    },
    "kicad_tooling/hwrepo/design_lint_report_pcb_thermal_pad_scope_validation.py": {
        "tests/test_design_lint_architecture_report_evidence_owners.py",
        "tests/test_design_lint_report_pcb_thermal_pad_scope_replay.py",
        "tests/test_pcb_drc_exclusion_report_source_route.py",
        "tests/test_pcb_thermal_pad_scope_mcp_parity.py",
    },
    "kicad_tooling/hwrepo/design_lint_report_source_replay_model.py": {
        "tests/test_design_lint_architecture_report_evidence_owners.py",
        "tests/test_pcb_drc_exclusion_report_source_route.py",
        "tests/test_pcb_thermal_pad_scope_mcp_parity.py",
    },
    "kicad_tooling/hwrepo/design_lint_evaluation_types.py": {
        "tests/test_pcb_drc_exclusion_report_source_route.py",
        "tests/test_pcb_thermal_pad_scope_mcp_parity.py",
    },
    "kicad_tooling/hwrepo/design_lint_evaluation_report_inputs.py": {
        "tests/test_pcb_drc_exclusion_report_source_route.py",
        "tests/test_pcb_thermal_pad_scope_mcp_parity.py",
    },
    "kicad_tooling/hwrepo/design_lint_evaluation_report.py": {
        "tests/test_pcb_drc_exclusion_report_source_route.py",
        "tests/test_pcb_thermal_pad_scope_mcp_parity.py",
    },
    "kicad_tooling/hwrepo/design_lint_report_models.py": {
        "tests/test_pcb_drc_exclusion_report_source_route.py",
        "tests/test_pcb_thermal_pad_scope_mcp_parity.py",
    },
    "kicad_tooling/hwrepo/design_lint_report_status_validation.py": {
        "tests/test_pcb_drc_exclusion_report_source_route.py",
        "tests/test_pcb_thermal_pad_scope_mcp_parity.py",
    },
    "kicad_tooling/hwrepo/design_lint_pcb_geometry_coverage_policy.py": {
        "tests/test_pcb_thermal_pad_scope.py",
        "tests/test_pcb_thermal_pad_scope_mcp_parity.py",
    },
    "kicad_tooling/hwrepo/design_lint_candidate_aggregation.py": {
        "tests/test_pcb_thermal_pad_scope.py",
        "tests/test_pcb_thermal_pad_scope_mcp_parity.py",
    },
    "kicad_tooling/hwrepo/design_lint_evaluation_preparation.py": {
        "tests/test_pcb_thermal_pad_scope.py",
        "tests/test_pcb_thermal_pad_scope_mcp_parity.py",
    },
    "kicad_tooling/hwrepo/native_report_parsing.py": {
        "tests/test_pcb_thermal_pad_scope_native.py",
    },
    "kicad_tooling/hwrepo/pcb_thermal_via_models.py": {
        "tests/test_design_lint_architecture_thermal_pad_scope.py",
        "tests/test_design_lint_report_pcb_thermal_pad_scope_replay.py",
        "tests/test_pcb_thermal_pad_scope.py",
        "tests/test_pcb_thermal_pad_scope_native.py",
        "tests/test_pcb_thermal_vias.py",
    },
}
_POLICY_SOURCES = ("kicad_tooling/hwrepo/design_lint_catalog.py",)


def test_active_thermal_pad_owner_maps_fixtures_and_source_routes() -> None:
    rules = tuple(rule for rule in rule_catalog(theme="pcb", status="active").rules)
    rule = next((item for item in rules if item.rule_id == _RULE_ID), None)
    assert rule is not None
    assert rule.implementation_owner == _OWNER
    assert implementation_source_path(rule.implementation_owner) == _OWNER_SOURCE

    expected: dict[str, set[str]] = defaultdict(set)
    unresolved: list[str] = []
    for reference in rule_fixture_references(rule):
        fixture = fixture_module_path(reference)
        if fixture is None:
            unresolved.append(reference)
        else:
            expected[_OWNER_SOURCE].add(fixture.relative_to(REPO_ROOT).as_posix())
    expected[_OWNER_SOURCE].add(_ROUTE_GUARD)

    reference_sources = {reference.split("#", 1)[0] for reference in rule.implementation_refs}
    assert _OWNER_SOURCE in reference_sources
    assert reference_sources <= _SOURCES.keys(), (
        "Every Python implementation reference needs an explicit source-test route: "
        f"{sorted(reference_sources - _SOURCES.keys())}"
    )
    for source, test_modules in _SOURCES.items():
        assert (REPO_ROOT / source).is_file(), f"Implementation source must exist: {source}"
        expected[source].update(test_modules)
        expected[source].add(_ROUTE_GUARD)
    for source in _POLICY_SOURCES:
        expected[source].add(_ROUTE_GUARD)

    policy = tomllib.loads((REPO_ROOT / "quality-gates.toml").read_text(encoding="utf-8"))
    rows = policy["checks"]["source_test_coverage"]["relationships"]
    mapped = {row["source"]: set(row["tests"]) for row in rows}
    missing = {
        source: sorted(test_modules - mapped.get(source, set()))
        for source, test_modules in expected.items()
        if test_modules - mapped.get(source, set())
    }

    assert not unresolved, f"Catalogued thermal-pad fixtures must resolve: {unresolved}"
    assert len(mapped) == len(rows), "Source/test map source paths must be unique"
    assert not missing, f"Thermal-pad source/test routes are incomplete: {missing}"
