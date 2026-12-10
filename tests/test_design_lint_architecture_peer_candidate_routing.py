"""Keep peer identity typing intact across candidate result boundaries."""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

HWREPO = Path(__file__).parents[1] / "kicad_tooling" / "hwrepo"

pytestmark = [pytest.mark.design_lint, pytest.mark.interface_lint, pytest.mark.architecture]


def _class_node(path: Path, name: str) -> ast.ClassDef:
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=path.name)
    return next(node for node in tree.body if isinstance(node, ast.ClassDef) and node.name == name)


def _function_node(class_node: ast.ClassDef, name: str) -> ast.FunctionDef:
    return next(
        node for node in class_node.body if isinstance(node, ast.FunctionDef) and node.name == name
    )


def test_peer_key_derivation_accepts_only_the_typed_peer_subset() -> None:
    path = HWREPO / "peer_reference_candidate_keys.py"
    result = _class_node(path, "PeerReferenceCandidateKeys")
    builder = _function_node(result, "from_candidates")

    assert ast.unparse(builder.args.args[1].annotation) == "Sequence[PeerReferenceCandidate]"
    assert not any(
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "isinstance"
        and len(node.args) == 2
        and isinstance(node.args[0], ast.Name)
        and node.args[0].id == "item"
        and isinstance(node.args[1], ast.Name)
        and node.args[1].id == "PeerReferenceCandidate"
        for node in ast.walk(builder)
    )


def test_theme_and_aggregate_results_retain_the_typed_peer_subset() -> None:
    boundaries = (
        ("peer_reference_candidate_keys.py", "PeerReferenceCandidateBatch"),
        ("design_lint_bus_candidates.py", "BusCandidateResult"),
        ("design_lint_pcb_candidates.py", "PcbCandidateGroupResult"),
        ("design_lint_candidate_results.py", "DesignLintCandidateScanResult"),
    )
    for filename, class_name in boundaries:
        class_node = _class_node(HWREPO / filename, class_name)
        fields = {
            node.target.id
            for node in class_node.body
            if isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name)
        }
        assert "peer_reference_candidates" in fields, class_name

    typed_scans = (
        ("design_lint_i2c_bus_candidates.py", "scan_i2c_protocol_bus_candidates"),
        ("design_lint_spi_bus_candidates.py", "scan_spi_protocol_bus_candidates"),
        ("design_lint_can_candidates.py", "scan_can_candidates"),
        ("design_lint_rs485_candidates.py", "scan_rs485_candidates"),
    )
    for filename, function_name in typed_scans:
        tree = ast.parse((HWREPO / filename).read_text(encoding="utf-8"), filename=filename)
        function = next(
            node
            for node in tree.body
            if isinstance(node, ast.FunctionDef) and node.name == function_name
        )
        assert ast.unparse(function.returns) == "PeerReferenceCandidateBatch"
