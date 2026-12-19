"""Reject changing project configuration during a board-only inspection."""

from pathlib import Path
from unittest.mock import patch

import pytest

from kicad_tooling.hwrepo import design_lint_project_inspection as inspection
from kicad_tooling.hwrepo.discovery import load_config
from tests.board_only_lint_support import board_only_project

pytestmark = [pytest.mark.design_lint, pytest.mark.pcb_lint]


def test_board_only_rejects_changed_toolchain_configuration(tmp_path: Path) -> None:
    root, summary = board_only_project(tmp_path)
    original = load_config(root, "projects/controller/project.json")
    changed = original.model_copy(update={"image": "registry.invalid/changed@sha256:" + "b" * 64})
    with patch.object(inspection, "load_config", side_effect=(original, changed)):
        report = inspection.inspect_design_lint_summary(root, "controller", summary)
    assert report.status == "BLOCKED"
    assert "configuration changed" in report.issues[0]
