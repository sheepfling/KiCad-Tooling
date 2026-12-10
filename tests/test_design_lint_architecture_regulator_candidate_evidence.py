"""Guard regulator evidence ownership and the typed report projection."""

from __future__ import annotations

import ast
from typing import NotRequired, get_origin, get_type_hints

import pytest

from kicad_tooling.hwrepo.design_lint_regulator_candidate_evidence import (
    RegulatorFeedbackEvidenceFields,
)
from tests.lint_architecture_support import HWREPO, IMPLEMENTATION_MAX_LINES, line_count

pytestmark = [
    pytest.mark.architecture,
    pytest.mark.design_lint,
    pytest.mark.power_lint,
    pytest.mark.evidence_lint,
]


def test_regulator_projection_has_one_typed_owner() -> None:
    owner = HWREPO / "design_lint_regulator_candidate_evidence.py"
    adapter = HWREPO / "design_lint_regulator_candidates.py"
    models = HWREPO / "regulator_feedback_models.py"
    tree = ast.parse(owner.read_text(encoding="utf-8"), filename=owner.name)

    for path in (owner, adapter, models):
        assert line_count(path) < IMPLEMENTATION_MAX_LINES
    assert any(
        isinstance(node, ast.FunctionDef) and node.name == "project_regulator_feedback_evidence"
        for node in tree.body
    )
    assert any(
        isinstance(node, ast.ClassDef) and node.name == "RegulatorFeedbackCandidate"
        for node in tree.body
    )
    annotations = get_type_hints(RegulatorFeedbackEvidenceFields, include_extras=True)
    optional_keys = {
        key for key, annotation in annotations.items() if get_origin(annotation) is NotRequired
    }
    assert set(annotations) - optional_keys == {
        "profile",
        "regulator",
        "output_net",
        "reference_net",
        "feedback_net",
        "pin_nets",
        "nominal_resistance_ohms",
        "formula",
        "feedback_reference_range_v",
        "calculated_nominal_output_range_v",
        "target_output_range_v",
        "basis",
        "issues",
    }
    assert optional_keys == {
        "maximum_tolerance_percent",
        "tolerance_basis",
        "calculated_tolerance_output_range_v",
        "resistor_temperature_requirements",
        "temperature_coefficient_basis",
        "resistor_temperature_basis",
        "calculated_temperature_corner_output_range_v",
    }
