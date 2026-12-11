"""Guard ownership and review limits for the PCB via body heuristic."""

from __future__ import annotations

import ast
from pathlib import Path
from typing import get_args, get_type_hints

import pytest

from kicad_tooling.hwrepo.design_lint import rule_catalog
from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from kicad_tooling.hwrepo.pcb_connectivity_snapshot import PcbConnectivitySnapshot
from kicad_tooling.hwrepo.pcb_via_under_body_models import (
    PcbFootprintOutlineObservation,
    PcbViaUnderBodyConfig,
)
from tests.lint_architecture_support import HWREPO, IMPLEMENTATION_MAX_LINES, TESTS, line_count

pytestmark = [pytest.mark.architecture, pytest.mark.design_lint, pytest.mark.pcb_lint]

_OWNER = "kicad_tooling/hwrepo/pcb_via_under_body.py#pcb_via_under_body_candidates"
_EVIDENCE_MODULE = "kicad_tooling/hwrepo/design_lint_pcb_via_under_body_candidate_evidence.py"
_GEOMETRY_MODULE = "kicad_tooling/hwrepo/pcb_via_under_body_geometry.py"


def test_rule_and_implementation_models_have_one_pcb_owner() -> None:
    rule = next(item for item in rule_catalog().rules if item.rule_id == "pcb.via_under_body")
    assert rule.implementation_owner == _OWNER
    assert _OWNER in rule.implementation_refs
    assert rule.theme == "pcb"

    policy_type = get_type_hints(DesignLintPolicy)["pcb_via_under_body"]
    snapshot_type = get_type_hints(PcbConnectivitySnapshot)["footprint_outlines"]
    assert PcbViaUnderBodyConfig in get_args(policy_type)
    assert snapshot_type == tuple[PcbFootprintOutlineObservation, ...]

    owner = HWREPO / "pcb_via_under_body.py"
    scan_owner = HWREPO / "design_lint_pcb_via_under_body_scan.py"
    model_owner = HWREPO / "pcb_via_under_body_models.py"
    evidence_owner = HWREPO / "design_lint_pcb_via_under_body_candidate_evidence.py"
    geometry_owner = HWREPO / "pcb_via_under_body_geometry.py"
    evidence_refs = {
        f"{_EVIDENCE_MODULE}#PcbViaUnderBodyCandidate",
        f"{_EVIDENCE_MODULE}#PcbViaUnderBodySourceScan",
        f"{_EVIDENCE_MODULE}#PcbViaUnderBodyUnavailableEvidence",
        f"{_EVIDENCE_MODULE}#PcbViaUnderBodyMissingOutlineEvidence",
        f"{_EVIDENCE_MODULE}#PcbViaUnderBodyOverlapEvidence",
        f"{_EVIDENCE_MODULE}#project_pcb_via_under_body_candidate_evidence",
        f"{_EVIDENCE_MODULE}#matches_pcb_via_under_body_scope",
        f"{_EVIDENCE_MODULE}#selected_pcb_via_under_body_outline",
        f"{_GEOMETRY_MODULE}#circle_intersects_ring",
    }

    assert evidence_refs <= set(rule.implementation_refs)
    assert line_count(owner) < IMPLEMENTATION_MAX_LINES
    assert line_count(scan_owner) < IMPLEMENTATION_MAX_LINES
    assert line_count(model_owner) < IMPLEMENTATION_MAX_LINES
    assert line_count(evidence_owner) < IMPLEMENTATION_MAX_LINES
    assert line_count(geometry_owner) < IMPLEMENTATION_MAX_LINES
    assert line_count(Path(__file__)) < IMPLEMENTATION_MAX_LINES
    assert line_count(TESTS / "test_pcb_via_under_body.py") < IMPLEMENTATION_MAX_LINES
    assert line_count(TESTS / "test_pcb_via_under_body_native.py") < IMPLEMENTATION_MAX_LINES


def test_rule_predicate_delegates_typed_evidence_and_geometry_owners() -> None:
    path = HWREPO / "pcb_via_under_body.py"
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=path.name)
    candidates = next(
        node
        for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name == "pcb_via_under_body_candidates"
    )
    unavailable = next(
        node
        for node in tree.body
        if isinstance(node, ast.FunctionDef)
        and node.name == "pcb_via_under_body_unavailable_candidate"
    )

    for function in (candidates, unavailable):
        calls = [node for node in ast.walk(function) if isinstance(node, ast.Call)]
        assert any(
            isinstance(node.func, ast.Attribute) and node.func.attr == "from_source_evidence"
            for node in calls
        )
        assert not any(
            isinstance(node.func, ast.Name) and node.func.id == "Candidate" for node in calls
        )
        assert not any(
            isinstance(node, ast.keyword) and node.arg == "evidence" for node in ast.walk(function)
        )

    assert any(
        isinstance(node, ast.ImportFrom) and node.module == "pcb_via_under_body_geometry"
        for node in tree.body
    )

    evidence_tree = ast.parse(
        (HWREPO / "design_lint_pcb_via_under_body_candidate_evidence.py").read_text(
            encoding="utf-8"
        )
    )
    assert any(
        isinstance(node, ast.ImportFrom) and node.module == "pcb_via_under_body_geometry"
        for node in evidence_tree.body
    )
