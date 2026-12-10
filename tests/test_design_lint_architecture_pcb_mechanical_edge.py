"""Protect the mechanical-edge policy models' PCB theme ownership."""

from __future__ import annotations

import ast
from pathlib import Path
from typing import get_type_hints

import pytest

from kicad_tooling.hwrepo.design_lint_catalog import rule_catalog
from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from kicad_tooling.hwrepo.pcb_mechanical_edge_candidate_evidence import (
    PcbMechanicalEdgeCandidateSource,
    PcbMechanicalEdgeClearanceCandidate,
    project_pcb_mechanical_edge_clearance_evidence,
)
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
RULE_ID = "pcb.mechanical_edge_clearance_rule_coverage"
EVIDENCE_OWNER = (
    "kicad_tooling/hwrepo/pcb_mechanical_edge_candidate_evidence.py#"
    "project_pcb_mechanical_edge_clearance_evidence"
)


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


def test_mechanical_edge_finding_retains_typed_pcb_source_evidence() -> None:
    rule = next(item for item in rule_catalog().rules if item.rule_id == RULE_ID)
    source = ROOT / "kicad_tooling/hwrepo/pcb_mechanical_edge_candidate_evidence.py"
    assert EVIDENCE_OWNER in rule.implementation_refs
    assert get_type_hints(PcbMechanicalEdgeClearanceCandidate)["source_evidence"] is (
        PcbMechanicalEdgeCandidateSource
    )
    assert project_pcb_mechanical_edge_clearance_evidence.__module__ == (
        "kicad_tooling.hwrepo.pcb_mechanical_edge_candidate_evidence"
    )
    assert len(source.read_text(encoding="utf-8").splitlines()) < 500
    assert (
        len((ROOT / "tests/test_pcb_mechanical_edge_clearance.py").read_text().splitlines()) < 500
    )
