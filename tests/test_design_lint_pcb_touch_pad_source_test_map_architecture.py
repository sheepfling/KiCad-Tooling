"""Connect touch-pad clearance to catalog fixtures and native request capture."""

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

_RULE_ID = "pcb.touch_pad_reference_clearance"
_OWNER = "kicad_tooling/hwrepo/pcb_touch_pad_clearance.py#touch_pad_clearance_violations"
_OWNER_SOURCE = "kicad_tooling/hwrepo/pcb_touch_pad_clearance.py"
_ROUTE_GUARD = "tests/test_design_lint_pcb_touch_pad_source_test_map_architecture.py"
_PROBE_TEMPLATE = "kicad_tooling/hwrepo/native_pcb_probe_touch_clearance.py.in"
_CAPTURE_SOURCE = "kicad_tooling/hwrepo/pcb_return_path_capture.py"
_SOURCES = {
    _OWNER_SOURCE: {
        "tests/test_design_lint_architecture_pcb_touch_pad_candidate_evidence.py",
        "tests/test_design_lint_determinism_pcb_touch_pad_clearance.py",
        "tests/test_pcb_touch_pad_clearance.py",
        "tests/test_pcb_touch_pad_clearance_mcp_parity.py",
        "tests/test_pcb_touch_pad_clearance_native.py",
    },
    "kicad_tooling/hwrepo/design_lint_pcb_layout_coverage.py": {
        "tests/test_pcb_keepout_geometry_scan.py",
        "tests/test_pcb_touch_pad_clearance.py",
        "tests/test_pcb_touch_pad_clearance_mcp_parity.py",
        "tests/test_pcb_touch_pad_clearance_native.py",
    },
    "kicad_tooling/hwrepo/design_lint_pcb_geometry_capture.py": {
        "tests/test_pcb_touch_pad_clearance_native.py",
    },
    "kicad_tooling/hwrepo/design_lint_pcb_requirement_candidates.py": {
        "tests/test_design_lint_report_touch_pad_clearance.py",
        "tests/test_pcb_touch_pad_clearance.py",
        "tests/test_pcb_touch_pad_clearance_mcp_parity.py",
        "tests/test_pcb_touch_pad_clearance_native.py",
    },
    "kicad_tooling/hwrepo/design_lint_pcb_geometry_scan.py": {
        "tests/test_pcb_keepout_geometry_scan.py",
        "tests/test_pcb_touch_pad_clearance_native.py",
    },
    _CAPTURE_SOURCE: {
        "tests/test_pcb_native_container_probe.py",
        "tests/test_pcb_touch_pad_clearance_native.py",
    },
    "kicad_tooling/hwrepo/design_lint_candidate_aggregation.py": {
        "tests/test_pcb_touch_pad_clearance.py",
        "tests/test_pcb_touch_pad_clearance_mcp_parity.py",
    },
    "kicad_tooling/hwrepo/design_lint_pcb_touch_pad_clearance_candidate_evidence.py": {
        "tests/test_design_lint_architecture_pcb_touch_pad_candidate_evidence.py",
        "tests/test_design_lint_report_touch_pad_clearance.py",
        "tests/test_pcb_touch_pad_clearance.py",
    },
    "kicad_tooling/hwrepo/pcb_touch_pad_clearance_models.py": {
        "tests/test_design_lint_report_touch_pad_clearance.py",
        "tests/test_pcb_touch_pad_clearance.py",
        "tests/test_pcb_touch_pad_clearance_native.py",
    },
    "kicad_tooling/hwrepo/design_lint_report_touch_pad_clearance_validation.py": {
        "tests/test_design_lint_architecture_report_validation.py",
        "tests/test_design_lint_report_touch_pad_clearance.py",
    },
}
_POLICY_SOURCES = ("kicad_tooling/hwrepo/design_lint_catalog.py",)


def test_active_touch_pad_owner_maps_fixtures_and_native_request_routes() -> None:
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
    assert reference_sources - {_PROBE_TEMPLATE} <= _SOURCES.keys(), (
        "Every Python implementation reference needs an explicit source-test route: "
        f"{sorted(reference_sources - {_PROBE_TEMPLATE} - _SOURCES.keys())}"
    )
    assert (REPO_ROOT / _PROBE_TEMPLATE).is_file()
    assert _CAPTURE_SOURCE in _SOURCES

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

    assert not unresolved, f"Catalogued touch-pad fixtures must resolve: {unresolved}"
    assert len(mapped) == len(rows), "Source/test map source paths must be unique"
    assert not missing, f"Touch-pad source/test routes are incomplete: {missing}"
