"""Keep the mapped LED current rule in a focused component-owned service."""

from __future__ import annotations

import ast
from typing import get_type_hints

import pytest

from kicad_tooling.hwrepo import models as compatibility_models
from kicad_tooling.hwrepo.design_lint_catalog import rule_catalog
from kicad_tooling.hwrepo.design_lint_component_candidates import ComponentCandidateScanResult
from kicad_tooling.hwrepo.design_lint_led_current_candidate_evidence import (
    LedCurrentRangeReportFields,
)
from tests.lint_architecture_support import IMPLEMENTATION_MAX_LINES, REPO_ROOT, line_count

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.architecture,
    pytest.mark.evidence_lint,
]

RULE_ID = "component.mapped_led_current_range_mismatch"
OWNER = "kicad_tooling/hwrepo/led_current_range.py#evaluate_led_current_requirement"
EVIDENCE_OWNER = "kicad_tooling/hwrepo/design_lint_led_current_candidate_evidence.py"


def test_led_current_range_rule_has_a_theme_owned_predicate_and_shared_routes() -> None:
    rule = next(item for item in rule_catalog().rules if item.rule_id == RULE_ID)
    owner_path, owner_function = OWNER.split("#", maxsplit=1)
    owner_source = (REPO_ROOT / owner_path).read_text(encoding="utf-8")
    component_source = (
        REPO_ROOT / "kicad_tooling/hwrepo/design_lint_component_candidates.py"
    ).read_text(encoding="utf-8")
    coverage_source = (
        REPO_ROOT / "kicad_tooling/hwrepo/design_lint_mapped_topology_coverage.py"
    ).read_text(encoding="utf-8")
    candidate_source = (
        REPO_ROOT / "kicad_tooling/hwrepo/design_lint_led_current_candidates.py"
    ).read_text(encoding="utf-8")

    candidate_tree = ast.parse(candidate_source)
    refs = set(rule.implementation_refs)
    assert rule.theme == "components"
    assert rule.default_mode == "review"
    assert rule.implementation_owner == OWNER
    assert OWNER in rule.implementation_refs
    assert f"{EVIDENCE_OWNER}#project_led_current_range_evidence" in refs
    assert f"{EVIDENCE_OWNER}#led_current_range_candidate" in refs
    assert f"def {owner_function}(" in owner_source
    assert "from .design_lint_led_current_candidates import led_current_range_candidates" in (
        component_source
    )
    assert "component.mapped_led_current_range_mismatch" in coverage_source
    assert "LedCurrentRangeCandidate" in candidate_source
    assert not any(
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "Candidate"
        for node in ast.walk(candidate_tree)
    )
    assert not hasattr(compatibility_models, "LedCurrentRangeFindingEvidence")
    assert not hasattr(compatibility_models, "LedCurrentRangeCandidate")


def test_mapped_led_count_flows_from_component_result_to_coverage() -> None:
    component_source = (
        REPO_ROOT / "kicad_tooling/hwrepo/design_lint_component_candidates.py"
    ).read_text(encoding="utf-8")
    aggregation_path = REPO_ROOT / "kicad_tooling/hwrepo/design_lint_candidate_aggregation.py"
    aggregation_source = aggregation_path.read_text(encoding="utf-8")
    aggregation_tree = ast.parse(aggregation_source, filename=aggregation_path.as_posix())
    count_calls = [
        node
        for node in ast.walk(aggregation_tree)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "MappedTopologyFindingCounts"
    ]

    assert "def led_current_range_finding_count(self) -> int:" in component_source
    assert len(count_calls) == 1
    led_count = next(
        keyword.value
        for keyword in count_calls[0].keywords
        if keyword.arg == "led_current_range_mismatch"
    )
    assert ast.unparse(led_count) == "component_result.led_current_range_finding_count"
    count_property = ComponentCandidateScanResult.led_current_range_finding_count.fget
    assert count_property is not None
    assert get_type_hints(count_property)["return"] is int


def test_led_current_report_contract_names_every_required_string_tuple() -> None:
    expected_fields = {
        "map_id",
        "map_sha256",
        "netlist_sha256",
        "map_basis",
        "led_reference",
        "resistor_reference",
        "source_net",
        "return_net",
        "led_side_net",
        "source_voltage_v",
        "source_voltage_basis",
        "forward_voltage_v",
        "forward_voltage_basis",
        "target_current_ma",
        "target_current_basis",
        "resistor_nominal_ohms",
        "resistor_range_ohms",
        "resistor_tolerance",
        "calculated_current_ma",
        "pin_nets",
        "issues",
    }

    assert LedCurrentRangeReportFields.__required_keys__ == expected_fields
    assert get_type_hints(LedCurrentRangeReportFields) == {
        field: tuple[str, ...] for field in expected_fields
    }


def test_led_current_rule_and_regression_modules_stay_below_review_threshold() -> None:
    paths = (
        "kicad_tooling/hwrepo/led_current_models.py",
        "kicad_tooling/hwrepo/led_current_range.py",
        "kicad_tooling/hwrepo/design_lint_led_current_candidates.py",
        EVIDENCE_OWNER,
        "tests/design_lint_fixtures/led_current.py",
        "tests/test_led_current_range.py",
        "tests/test_led_current_native_fixture_lane.py",
        "tests/test_design_lint_mcp_parity_led_current.py",
    )
    oversized = {
        path: line_count(REPO_ROOT / path)
        for path in paths
        if line_count(REPO_ROOT / path) >= IMPLEMENTATION_MAX_LINES
    }

    assert not oversized
