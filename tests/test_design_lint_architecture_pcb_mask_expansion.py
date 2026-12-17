"""Guard the focused PCB mask-expansion owners."""

import ast

import pytest

from tests.lint_architecture_support import HWREPO, IMPLEMENTATION_MAX_LINES, line_count

pytestmark = [pytest.mark.design_lint, pytest.mark.pcb_lint, pytest.mark.architecture]


def test_mask_expansion_owners_and_imports() -> None:
    for name in (
        "pcb_mask_expansion_models.py",
        "pcb_mask_expansion_source.py",
        "pcb_mask_expansion_review.py",
        "design_lint_pcb_mask_expansion_evidence.py",
    ):
        assert line_count(HWREPO / name) < IMPLEMENTATION_MAX_LINES
    for name in ("design_lint_policy_models.py", "design_lint_pcb_mask_expansion_evidence.py"):
        tree = ast.parse((HWREPO / name).read_text(encoding="utf-8"))
        assert any(
            isinstance(node, ast.ImportFrom)
            and node.module == "pcb_mask_expansion_models"
            and any(alias.name == "PcbMaskExpansionMap" for alias in node.names)
            for node in ast.walk(tree)
        )
