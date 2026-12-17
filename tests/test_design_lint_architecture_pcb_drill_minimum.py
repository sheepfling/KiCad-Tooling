"""Keep plated-hole drill requirement ownership theme-local and bounded."""

from __future__ import annotations

import ast
import json

import pytest

from tests.lint_architecture_support import HWREPO, IMPLEMENTATION_MAX_LINES, line_count

pytestmark = [pytest.mark.design_lint, pytest.mark.pcb_lint, pytest.mark.architecture]

_OWNERS = (
    "design_lint_pcb_drill_minimum_evidence.py",
    "pcb_drill_minimum_models.py",
    "pcb_drill_minimum_review.py",
    "pcb_drc_project_settings.py",
)


def test_plated_hole_drill_minimum_owners_stay_below_review_limit() -> None:
    sizes = {name: line_count(HWREPO / name) for name in _OWNERS}

    assert all((HWREPO / name).is_file() for name in _OWNERS)
    oversized = {name: count for name, count in sizes.items() if count >= IMPLEMENTATION_MAX_LINES}
    assert not oversized, f"Keep drill requirement and settings owners below 500 lines: {oversized}"


def test_rule_model_and_predicate_import_from_their_theme_owner() -> None:
    policy_path = HWREPO / "design_lint_policy_models.py"
    review_path = HWREPO / "design_lint_pcb_drill_minimum_evidence.py"
    policy_tree = ast.parse(policy_path.read_text(encoding="utf-8"))
    review_tree = ast.parse(review_path.read_text(encoding="utf-8"))

    assert any(
        isinstance(node, ast.ImportFrom)
        and node.module == "pcb_drill_minimum_models"
        and any(alias.name == "PcbDrillMinimumMap" for alias in node.names)
        for node in ast.walk(policy_tree)
    )
    assert any(
        isinstance(node, ast.ImportFrom)
        and node.module == "pcb_drill_minimum_models"
        and any(alias.name == "PcbDrillMinimumMap" for alias in node.names)
        for node in ast.walk(review_tree)
    )


def test_catalog_points_to_the_plated_hole_drill_predicate_owner() -> None:
    document = json.loads((HWREPO / "design-lint-rules.json").read_text(encoding="utf-8"))
    rule = next(
        item
        for item in document["rules"]
        if item["rule_id"] == "pcb.plated_hole_drill_minimum_underconfigured"
    )
    owner = "kicad_tooling/hwrepo/pcb_drill_minimum_review.py#plated_hole_drill_minimum_candidates"

    assert rule["theme"] == "pcb"
    assert rule["implementation_owner"] == owner
    assert owner in rule["implementation_refs"]
    assert len(rule["required_native_fixtures"]) == 1
