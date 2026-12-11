"""Protect the mechanical-edge policy models' PCB theme ownership."""

from __future__ import annotations

import ast
import json
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from kicad_tooling.hwrepo.pcb_mechanical_edge_models import (
    PcbMechanicalEdgeClearanceMap,
)

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.catalog_lint,
    pytest.mark.pcb_lint,
    pytest.mark.architecture,
]

ROOT = Path(__file__).resolve().parents[1]
OWNER = ROOT / "kicad_tooling/hwrepo/pcb_mechanical_edge_models.py"
ROUTE = ROOT / "kicad_tooling/hwrepo/pcb_mechanical_edge_clearance.py"
RULES = ROOT / "kicad_tooling/hwrepo/design-lint-rules.json"


def test_mechanical_edge_models_remain_in_their_theme_owner() -> None:
    source = OWNER.read_text(encoding="utf-8")
    tree = ast.parse(source, filename=str(OWNER))
    model_names = {node.name for node in tree.body if isinstance(node, ast.ClassDef)}

    assert len(source.splitlines()) < 500
    assert model_names == {
        "PcbMechanicalEdgeClearanceMap",
        "PcbMechanicalEdgeClearanceRequirement",
    }
    assert DesignLintPolicy.model_fields["pcb_mechanical_edge_clearance_map"].annotation in {
        PcbMechanicalEdgeClearanceMap | None,
    }


def test_policy_imports_mechanical_edge_models_from_the_pcb_owner() -> None:
    source = (ROOT / "kicad_tooling/hwrepo/design_lint_policy_models.py").read_text(
        encoding="utf-8"
    )
    tree = ast.parse(source)
    imports = {
        node.module: tuple(alias.name for alias in node.names)
        for node in tree.body
        if isinstance(node, ast.ImportFrom) and node.module is not None
    }

    assert imports["pcb_mechanical_edge_models"] == ("PcbMechanicalEdgeClearanceMap",)
    assert "PcbMechanicalEdgeClearanceMap" not in imports.get("models", ())


def test_mechanical_edge_candidates_use_the_typed_source_bound_drc_route() -> None:
    source = ROUTE.read_text(encoding="utf-8")
    tree = ast.parse(source, filename=str(ROUTE))
    functions = {node.name: node for node in tree.body if isinstance(node, ast.FunctionDef)}
    candidates = functions["mechanical_edge_rule_coverage_candidates"]

    assert len(source.splitlines()) < 500
    assert any(
        isinstance(node, ast.Name) and node.id == "PcbMechanicalEdgeClearanceFindingEvidence"
        for node in ast.walk(candidates)
    )
    assert any(
        isinstance(node, ast.Attribute) and node.attr == "from_source_evidence"
        for node in ast.walk(candidates)
    )
    assert not any(
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "Candidate"
        for node in ast.walk(candidates)
    )
    assert not any(
        isinstance(node, ast.keyword) and node.arg == "evidence" for node in ast.walk(candidates)
    )

    catalog = json.loads(RULES.read_text(encoding="utf-8"))
    rule = next(
        item
        for item in catalog["rules"]
        if item["rule_id"] == "pcb.mechanical_edge_clearance_rule_coverage"
    )
    assert rule["implementation_owner"] == (
        "kicad_tooling/hwrepo/pcb_mechanical_edge_clearance.py#mechanical_edge_rule_coverage_issue"
    )
    assert {
        "kicad_tooling/hwrepo/design_lint_pcb_dru_rule_candidate_evidence.py#PcbMechanicalEdgeClearanceFindingEvidence",
        "kicad_tooling/hwrepo/design_lint_pcb_dru_rule_candidate_evidence.py#PcbMechanicalEdgeClearanceCandidate",
        "kicad_tooling/hwrepo/design_lint_pcb_dru_rule_candidate_evidence.py#project_pcb_mechanical_edge_clearance_evidence",
    } <= set(rule["implementation_refs"])
