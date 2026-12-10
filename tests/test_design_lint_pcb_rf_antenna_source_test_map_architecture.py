"""Connect RF antenna coverage to catalog fixtures and native geometry routes."""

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

_RULE_ID = "pcb.rf_module_antenna_keepout_coverage"
_OWNER = "kicad_tooling/hwrepo/pcb_rf_antenna.py#pcb_rf_module_antenna_entries"
_OWNER_SOURCE = "kicad_tooling/hwrepo/pcb_rf_antenna.py"
_ROUTE_GUARD = "tests/test_design_lint_pcb_rf_antenna_source_test_map_architecture.py"
_PROBE_TEMPLATE = "kicad_tooling/hwrepo/native_pcb_probe_geometry.py.in"
_CAPTURE_SOURCE = "kicad_tooling/hwrepo/pcb_return_path_capture.py"
_SOURCES = {
    _OWNER_SOURCE: {
        "tests/test_design_lint_determinism_pcb_antenna.py",
        "tests/test_pcb_keepouts_native.py",
        "tests/test_pcb_rf_antenna.py",
        "tests/test_pcb_rf_antenna_mcp_parity.py",
    },
    "kicad_tooling/hwrepo/design_lint_candidate_aggregation.py": {
        "tests/test_pcb_rf_antenna.py",
        "tests/test_pcb_rf_antenna_mcp_parity.py",
    },
    "kicad_tooling/hwrepo/design_lint_report_pcb_rf_antenna_validation.py": {
        "tests/test_design_lint_architecture_report_evidence_owners.py",
        "tests/test_design_lint_report_pcb_rf_antenna_replay.py",
    },
    "kicad_tooling/hwrepo/design_lint_pcb_geometry_scan.py": {
        "tests/test_pcb_keepout_geometry_scan.py",
        "tests/test_pcb_keepouts_native.py",
    },
    _CAPTURE_SOURCE: {
        "tests/test_pcb_keepouts_native.py",
    },
    "kicad_tooling/hwrepo/design_lint_pcb_rf_antenna_candidate_evidence.py": {
        "tests/test_design_lint_report_pcb_rf_antenna_replay.py",
        "tests/test_pcb_rf_antenna.py",
    },
    "kicad_tooling/hwrepo/pcb_rf_antenna_models.py": {
        "tests/test_design_lint_report_pcb_rf_antenna_replay.py",
        "tests/test_pcb_rf_antenna.py",
    },
}
_POLICY_SOURCES = ("kicad_tooling/hwrepo/design_lint_catalog.py",)


def test_active_rf_antenna_owner_maps_fixtures_and_native_geometry_routes() -> None:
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
    template_path = REPO_ROOT / _PROBE_TEMPLATE
    assert template_path.is_file(), "The native probe template must remain packaged."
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

    assert not unresolved, f"Catalogued RF antenna fixtures must resolve: {unresolved}"
    assert len(mapped) == len(rows), "Source/test map source paths must be unique"
    assert not missing, f"RF antenna source/test routes are incomplete: {missing}"
