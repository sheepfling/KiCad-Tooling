"""Guard the exact-byte PCB source route for test-access evaluation."""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

from tests.lint_architecture_support import IMPLEMENTATION_MAX_LINES, REPO_ROOT, line_count

pytestmark = pytest.mark.architecture

OWNER = REPO_ROOT / "kicad_tooling/hwrepo/pcb_test_access_board.py"
CHECKER = REPO_ROOT / "kicad_tooling/hwrepo/test_access.py"
CAPTURE_CONSUMERS = (
    "hwrepo/electrical_pcb_retained_replay.py",
    "hwrepo/electrical_pcb_evaluation.py",
    "hwrepo/native_evidence.py",
)


def _imports(path: Path) -> set[tuple[str | None, str]]:
    tree = ast.parse(path.read_text(), filename=str(path))
    return {
        (node.module, item.name)
        for node in ast.walk(tree)
        if isinstance(node, ast.ImportFrom)
        for item in node.names
    }


def test_board_capture_has_a_focused_typed_owner() -> None:
    assert line_count(OWNER) < IMPLEMENTATION_MAX_LINES
    tree = ast.parse(OWNER.read_text(), filename=str(OWNER))
    definitions = {
        node.name
        for node in tree.body
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))
    }
    assert {
        "PcbTestAccessBoardCapture",
        "PcbTestAccessBoardSource",
        "PcbTestAccessBoardUnavailable",
        "PcbTestAccessFootprint",
        "PcbTestAccessPad",
        "capture_pcb_test_access_board",
        "parse_pcb_test_access_board",
    } <= definitions
    calls = {
        node.func.id
        for node in ast.walk(tree)
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
    }
    assert {"read_regular_bytes", "digest_bytes"} <= calls


def test_evaluation_consumes_the_typed_capture_without_reopening_board_path() -> None:
    checker_tree = ast.parse(CHECKER.read_text(), filename=str(CHECKER))
    assert any(
        module.endswith("pcb_test_access_board") and name == "PcbTestAccessBoardRead"
        for module, name in _imports(CHECKER)
        if module is not None
    )
    assert not any(
        isinstance(node, ast.Attribute) and node.attr in {"read_text", "read_bytes"}
        for node in ast.walk(checker_tree)
    )
    for relative in CAPTURE_CONSUMERS:
        path = REPO_ROOT / "kicad_tooling" / relative
        assert any(
            module is not None
            and module.endswith("pcb_test_access_board")
            and name == "capture_pcb_test_access_board"
            for module, name in _imports(path)
        )


def test_retained_replay_shares_board_capture_digest_with_all_consumers() -> None:
    coordinator = (
        REPO_ROOT / "kicad_tooling/hwrepo/electrical_evidence_contract_checks.py"
    ).read_text()
    replay_owner = (
        REPO_ROOT / "kicad_tooling/hwrepo/electrical_pcb_retained_replay.py"
    ).read_text()
    assert "board_sha256=board_capture.sha256" in replay_owner
    assert "snapshot.board_sha256 != board_capture.sha256" in replay_owner
    assert "board_capture=board_capture" in coordinator
    tree = ast.parse(
        coordinator,
        filename=str(REPO_ROOT / "kicad_tooling/hwrepo/electrical_evidence_contract_checks.py"),
    )
    function = next(
        node
        for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name == "retained_electrical_contract_checks"
    )
    call_order = [
        node.func.id
        for node in sorted(
            (
                item
                for item in ast.walk(function)
                if isinstance(item, ast.Call) and isinstance(item.func, ast.Name)
            ),
            key=lambda item: item.lineno,
        )
    ]
    assert (
        call_order.index("capture_current_board_source")
        < call_order.index("retained_grounding_checks")
        < call_order.index("replay_retained_pcb_evidence")
    )
