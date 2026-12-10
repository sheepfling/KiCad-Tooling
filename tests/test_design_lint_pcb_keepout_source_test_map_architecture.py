"""Connect keepout intent evidence to catalog fixtures and source-test routes."""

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

_RULE_ID = "pcb.keepout_intent_coverage"
_OWNER = "kicad_tooling/hwrepo/pcb_keepouts.py#pcb_keepout_entries"
_OWNER_SOURCE = "kicad_tooling/hwrepo/pcb_keepouts.py"
_ROUTE_GUARD = "tests/test_design_lint_pcb_keepout_source_test_map_architecture.py"
_PROBE_TEMPLATE = "kicad_tooling/hwrepo/native_pcb_probe_geometry.py.in"
_NATIVE_CAPTURE_SOURCE = "kicad_tooling/hwrepo/pcb_return_path_capture.py"

_SOURCE_TESTS = {
    "kicad_tooling/hwrepo/pcb_keepouts.py": {
        "tests/test_pcb_keepouts.py",
        "tests/test_pcb_keepouts_mcp_parity.py",
    },
    "kicad_tooling/hwrepo/design_lint.py": {
        "tests/test_pcb_keepouts.py",
        "tests/test_pcb_keepouts_mcp_parity.py",
        "tests/test_pcb_keepout_geometry_scan.py",
        "tests/test_pcb_geometry_netlist_binding.py",
    },
    "kicad_tooling/hwrepo/design_lint_candidate_aggregation.py": {
        "tests/test_pcb_keepouts.py",
        "tests/test_pcb_keepout_geometry_scan.py",
        "tests/test_pcb_requirement_candidate_evidence.py",
    },
    "kicad_tooling/hwrepo/design_lint_pcb_geometry_scan.py": {
        "tests/test_pcb_keepout_geometry_scan.py",
    },
    "kicad_tooling/hwrepo/design_lint_pcb_layout_coverage.py": {
        "tests/test_pcb_keepout_geometry_scan.py",
    },
    "kicad_tooling/hwrepo/design_lint_pcb_keepout_candidate_evidence.py": {
        "tests/test_pcb_keepout_geometry_scan.py",
        "tests/test_pcb_requirement_candidate_evidence.py",
    },
    "kicad_tooling/hwrepo/design_lint_pcb_requirement_candidates.py": {
        "tests/test_pcb_keepout_geometry_scan.py",
        "tests/test_pcb_requirement_candidate_evidence.py",
    },
    "kicad_tooling/hwrepo/design_lint_pcb_coverage_common.py": {
        "tests/test_pcb_keepout_geometry_scan.py",
    },
    "kicad_tooling/hwrepo/pcb_geometry_receipts.py": {
        "tests/test_pcb_keepout_geometry_scan.py",
    },
    "kicad_tooling/hwrepo/pcb_connectivity_observations.py": {
        "tests/test_pcb_keepouts.py",
        "tests/test_pcb_keepout_geometry_scan.py",
        "tests/test_pcb_keepouts_native.py",
    },
    "kicad_tooling/hwrepo/pcb_connectivity_snapshot.py": {
        "tests/test_pcb_keepouts.py",
        "tests/test_pcb_keepout_geometry_scan.py",
        "tests/test_pcb_keepouts_native.py",
    },
    "kicad_tooling/hwrepo/pcb_keepout_models.py": {
        "tests/test_pcb_keepouts.py",
        "tests/test_pcb_keepout_geometry_scan.py",
        "tests/test_pcb_keepouts_native.py",
    },
    "kicad_tooling/hwrepo/pcb_return_path_capture.py": {
        "tests/test_pcb_keepouts_native.py",
    },
    "kicad_tooling/hwrepo/pcb_snapshot_schema.py": {
        "tests/test_pcb_keepouts.py",
    },
}
_POLICY_SOURCES = ("kicad_tooling/hwrepo/design_lint_catalog.py",)


def test_active_keepout_owner_maps_catalogued_fixtures_and_scan_routes() -> None:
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
    assert _PROBE_TEMPLATE in reference_sources
    for source in reference_sources:
        path = REPO_ROOT / source
        assert path.is_file(), f"Catalog implementation reference must resolve: {source}"
        if source.endswith(".py"):
            assert source in _SOURCE_TESTS, (
                f"Python implementation reference lacks test routes: {source}"
            )
            expected[source].add(_ROUTE_GUARD)

    # The coverage runner instruments Python modules; this embedded probe template
    # is exercised through the mapped native capture service instead.
    for source, test_modules in _SOURCE_TESTS.items():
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

    assert not unresolved, f"Catalogued keepout fixtures must resolve: {unresolved}"
    assert len(mapped) == len(rows), "Source/test map source paths must be unique"
    assert not missing, f"PCB keepout source/test routes are incomplete: {missing}"
