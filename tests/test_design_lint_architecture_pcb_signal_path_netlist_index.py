"""Guard source-net lookup ownership in PCB signal-path DRC coverage."""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

from tests.lint_architecture_support import HWREPO, IMPLEMENTATION_MAX_LINES, line_count

pytestmark = [pytest.mark.architecture, pytest.mark.design_lint, pytest.mark.pcb_lint]


def test_signal_path_coverage_uses_the_canonical_unique_casefold_index() -> None:
    path = HWREPO / "pcb_drc_rule_coverage.py"
    behavior_suite = Path(__file__).resolve().with_name("test_pcb_signal_path_coverage.py")
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=path.name)
    assert line_count(path) < IMPLEMENTATION_MAX_LINES
    assert line_count(Path(__file__)) < IMPLEMENTATION_MAX_LINES
    assert line_count(behavior_suite) < IMPLEMENTATION_MAX_LINES
    assert any(
        isinstance(node, ast.ImportFrom)
        and node.level == 1
        and node.module == "casefold_mapping_lookup"
        and any(alias.name == "casefolded_unique_index" for alias in node.names)
        for node in tree.body
    )

    function = next(
        node
        for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name == "compare_native_signal_path_rules"
    )
    calls = [
        node
        for node in ast.walk(function)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "casefolded_unique_index"
    ]
    assert len(calls) == 1
    assert len(calls[0].args) == 1
    assert isinstance(calls[0].args[0], ast.Attribute)
    assert isinstance(calls[0].args[0].value, ast.Name)
    assert calls[0].args[0].value.id == "observed"
    assert calls[0].args[0].attr == "nets"

    direct_net_items = [
        node
        for node in ast.walk(function)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr == "items"
        and isinstance(node.func.value, ast.Attribute)
        and isinstance(node.func.value.value, ast.Name)
        and node.func.value.value.id == "observed"
        and node.func.value.attr == "nets"
    ]
    assert direct_net_items == []
