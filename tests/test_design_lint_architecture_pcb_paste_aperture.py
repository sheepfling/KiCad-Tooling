"""Guard the focused PCB paste-aperture owners."""

import ast

import pytest

from tests.lint_architecture_support import HWREPO, IMPLEMENTATION_MAX_LINES, line_count

pytestmark = [pytest.mark.design_lint, pytest.mark.pcb_lint, pytest.mark.architecture]


def test_paste_aperture_owners_and_imports() -> None:
    for name in (
        "pcb_paste_aperture_models.py",
        "pcb_paste_aperture_source.py",
        "pcb_paste_aperture_geometry.py",
        "pcb_paste_aperture_review.py",
        "design_lint_pcb_paste_aperture_evidence.py",
    ):
        assert line_count(HWREPO / name) < IMPLEMENTATION_MAX_LINES
    for name in ("design_lint_policy_models.py", "design_lint_pcb_paste_aperture_evidence.py"):
        tree = ast.parse((HWREPO / name).read_text(encoding="utf-8"))
        assert any(
            isinstance(node, ast.ImportFrom)
            and node.module == "pcb_paste_aperture_models"
            and any(alias.name == "PcbPasteApertureMap" for alias in node.names)
            for node in ast.walk(tree)
        )
