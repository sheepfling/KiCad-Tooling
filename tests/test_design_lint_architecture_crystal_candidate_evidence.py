"""Guard crystal finding ownership and its typed report projection."""

from __future__ import annotations

import ast

import pytest

from kicad_tooling.hwrepo.design_lint_crystal_candidate_evidence import (
    CrystalNetworkEvidenceFields,
)
from tests.lint_architecture_support import HWREPO, IMPLEMENTATION_MAX_LINES, line_count

pytestmark = [
    pytest.mark.architecture,
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.evidence_lint,
]


def test_crystal_projection_has_one_typed_owner() -> None:
    owner = HWREPO / "design_lint_crystal_candidate_evidence.py"
    adapter = HWREPO / "design_lint_crystal_candidates.py"
    tree = ast.parse(owner.read_text(encoding="utf-8"), filename=owner.name)

    assert line_count(owner) < IMPLEMENTATION_MAX_LINES
    assert line_count(adapter) < IMPLEMENTATION_MAX_LINES
    assert any(
        isinstance(node, ast.FunctionDef) and node.name == "project_crystal_network_evidence"
        for node in tree.body
    )
    assert any(
        isinstance(node, ast.ClassDef) and node.name == "CrystalNetworkCandidate"
        for node in tree.body
    )
    assert tuple(CrystalNetworkEvidenceFields.__annotations__) == (
        "oscillator",
        "resonator",
        "load_capacitors",
        "potential_extra_load_capacitors",
        "potential_extra_load_capacitor_pin_nets",
        "pin_nets",
        "capacitance_pf",
        "formula",
        "calculated_nominal_load_pf",
        "target_nominal_load_pf",
        "stray_capacitance_assumption_pf",
        "basis",
        "issues",
    )
