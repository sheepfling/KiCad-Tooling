"""Guard the width-island rule owner, source path, and reviewable modules."""

from __future__ import annotations

import ast
import json

import pytest

from tests.lint_architecture_support import HWREPO

RULE_ID = "pcb.track_width_island_review"
OWNER = "kicad_tooling/hwrepo/pcb_track_width_islands.py#short_track_width_island_measurements"
pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.catalog_lint,
    pytest.mark.pcb_lint,
    pytest.mark.architecture,
    pytest.mark.design_lint_rule(rule_id=RULE_ID),
]


def test_catalog_owner_is_the_pcb_predicate_and_is_reached_by_scan() -> None:
    catalog = json.loads((HWREPO / "design-lint-rules.json").read_text(encoding="utf-8"))
    rule = next(item for item in catalog["rules"] if item["rule_id"] == RULE_ID)
    owner_path, owner_function = rule["implementation_owner"].split("#", 1)
    owner_source = ast.parse((HWREPO.parent.parent / owner_path).read_text(encoding="utf-8"))
    owner_functions = {node.name for node in owner_source.body if isinstance(node, ast.FunctionDef)}
    owner_calls = {
        node.func.id
        for node in ast.walk(
            next(
                node
                for node in owner_source.body
                if isinstance(node, ast.FunctionDef) and node.name == owner_function
            )
        )
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
    }
    scan_source = ast.parse(
        (HWREPO / "design_lint_pcb_track_width_island_scan.py").read_text(encoding="utf-8")
    )
    scan_imports = {
        alias.name
        for node in scan_source.body
        if isinstance(node, ast.ImportFrom) and node.module == "pcb_track_width_islands"
        for alias in node.names
    }
    geometry = (HWREPO / "design_lint_pcb_geometry_scan.py").read_text(encoding="utf-8")
    coordinator = (HWREPO / "design_lint_pcb_geometry_review_candidates.py").read_text(
        encoding="utf-8"
    )

    assert rule["theme"] == "pcb"
    assert rule["default_mode"] == "off"
    assert rule["implementation_owner"] == OWNER
    assert rule["implementation_owner"] in rule["implementation_refs"]
    assert owner_function in owner_functions
    assert "_simple_track_components" in owner_calls
    assert "short_track_width_island_candidates" in scan_imports
    assert "track_width_island_scan_required" in geometry
    assert "track_width_island_candidates_for_scan" in coordinator
    assert rule["required_native_fixtures"] == ["KICAD_RUN_NATIVE_TRACK_WIDTH_ISLAND_FIXTURES"]


def test_width_island_code_and_regressions_remain_reviewable() -> None:
    module_paths = (
        "pcb_track_width_consistency_models.py",
        "pcb_track_width_islands.py",
        "design_lint_pcb_track_width_island_scan.py",
        "design_lint_pcb_geometry_review_candidates.py",
    )
    test_paths = (
        "tests/test_pcb_track_width_islands.py",
        "tests/test_pcb_track_width_islands_native_fixture_lane.py",
        "tests/test_design_lint_mcp_parity_pcb_track_width_island.py",
        "tests/test_design_lint_architecture_pcb_track_width_island.py",
        "tests/design_lint_fixtures/catalog_reachability_pcb_track_width_islands.py",
    )
    sizes = {
        path: len((HWREPO / path).read_text(encoding="utf-8").splitlines())
        if not path.startswith("tests/")
        else len((HWREPO.parent.parent / path).read_text(encoding="utf-8").splitlines())
        for path in (*module_paths, *test_paths)
    }

    assert all(size < 500 for size in sizes.values()), sizes
