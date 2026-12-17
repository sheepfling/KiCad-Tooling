"""Guard the focused PCB physical_clearance-rule owners."""

import ast

import pytest

from tests.lint_architecture_support import HWREPO, IMPLEMENTATION_MAX_LINES, line_count

pytestmark = [pytest.mark.design_lint, pytest.mark.pcb_lint, pytest.mark.architecture]


def test_physical_clearance_rule_owners_and_imports() -> None:
    for name in (
        "pcb_physical_clearance_rule_models.py",
        "pcb_physical_clearance_rule_review.py",
        "design_lint_pcb_physical_clearance_evidence.py",
    ):
        assert line_count(HWREPO / name) < IMPLEMENTATION_MAX_LINES
    for name in ("design_lint_policy_models.py", "design_lint_pcb_physical_clearance_evidence.py"):
        tree = ast.parse((HWREPO / name).read_text(encoding="utf-8"))
        assert any(
            isinstance(node, ast.ImportFrom)
            and node.module == "pcb_physical_clearance_rule_models"
            and any(alias.name == "PcbPhysicalClearanceRuleMap" for alias in node.names)
            for node in ast.walk(tree)
        )
