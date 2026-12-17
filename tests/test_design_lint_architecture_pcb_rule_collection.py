"""Keep PCB candidate collection separate from project inspection."""

import ast

import pytest

from tests.lint_architecture_support import HWREPO, IMPLEMENTATION_MAX_LINES, line_count

pytestmark = [pytest.mark.design_lint, pytest.mark.pcb_lint, pytest.mark.architecture]


def test_pcb_collection_owns_rule_dispatch() -> None:
    collection = HWREPO / "design_lint_pcb_rule_collection.py"
    inspection = HWREPO / "design_lint_project_inspection.py"
    assert line_count(collection) < IMPLEMENTATION_MAX_LINES
    tree = ast.parse(collection.read_text(encoding="utf-8"))
    owners = {
        node.module
        for node in ast.walk(tree)
        if isinstance(node, ast.ImportFrom) and node.module is not None
    }
    assert {
        "pcb_creepage_rule_review",
        "pcb_physical_clearance_rule_review",
        "pcb_physical_hole_rule_review",
    } <= owners
    source = inspection.read_text(encoding="utf-8")
    assert "collect_pcb_rule_candidates(" in source
    assert "from .pcb_creepage_rule_review import" not in source
