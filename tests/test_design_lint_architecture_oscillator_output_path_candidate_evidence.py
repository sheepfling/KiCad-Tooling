"""Guard the source owner and catalog route for oscillator candidates."""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.design_lint_catalog import rule_catalog
from tests.lint_architecture_support import IMPLEMENTATION_MAX_LINES, line_count

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.evidence_lint,
    pytest.mark.architecture,
]

_OWNER = "kicad_tooling/hwrepo/design_lint_component_oscillator_output_path_candidate_evidence.py"
_RULE_ID = "oscillator.output_load_path_mismatch"


def test_oscillator_rule_keeps_predicate_owner_and_references_typed_evidence() -> None:
    rule = next(item for item in rule_catalog().rules if item.rule_id == _RULE_ID)

    assert rule.implementation_owner == (
        "kicad_tooling/hwrepo/oscillator_output_paths.py#oscillator_output_path_mismatches"
    )
    assert {
        f"{_OWNER}#OscillatorOutputPathScanEvidence",
        f"{_OWNER}#OscillatorOutputPathCandidateEvidence",
        f"{_OWNER}#OscillatorOutputPathCandidate",
        f"{_OWNER}#project_oscillator_output_path_evidence",
    } <= set(rule.implementation_refs)


def test_candidate_adapter_routes_through_the_typed_scan_owner() -> None:
    adapter = (
        Path(__file__).parents[1] / "kicad_tooling/hwrepo/oscillator_output_path_candidates.py"
    )
    source = ast.parse(adapter.read_text(encoding="utf-8"), filename=adapter.name)

    assert any(
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "OscillatorOutputPathScanEvidence"
        for node in ast.walk(source)
    )
    assert not any(
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "Candidate"
        for node in ast.walk(source)
    )


def test_source_evidence_owner_stays_within_component_review_limit() -> None:
    owner = (
        Path(__file__).parents[1]
        / "kicad_tooling/hwrepo/design_lint_component_oscillator_output_path_candidate_evidence.py"
    )
    assert owner.is_file()
    assert line_count(owner) < IMPLEMENTATION_MAX_LINES
