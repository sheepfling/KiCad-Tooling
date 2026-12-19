"""Board-only DRC receipts must not claim schematic parity."""

import json
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.contracts import read_model, write_model
from kicad_tooling.hwrepo.design_lint_project_inspection import inspect_design_lint_summary
from kicad_tooling.hwrepo.evidence import digest
from kicad_tooling.hwrepo.native_project_validation_models import ValidationSummary
from tests.board_only_lint_support import board_only_project

pytestmark = [pytest.mark.design_lint, pytest.mark.pcb_lint]


def test_board_only_rejects_schematic_parity_command(tmp_path: Path) -> None:
    root, summary_path = board_only_project(tmp_path)
    command_path = summary_path.parent / "drc.command.json"
    command = json.loads(command_path.read_text())
    command["argv"].insert(3, "--schematic-parity")
    command_path.write_text(json.dumps(command))
    summary = read_model(summary_path, ValidationSummary)
    artifacts = dict(summary.artifacts_sha256)
    artifacts["drc.command.json"] = digest(command_path)
    write_model(summary_path, summary.model_copy(update={"artifacts_sha256": artifacts}))
    report = inspect_design_lint_summary(root, "controller", summary_path)
    assert report.status == "BLOCKED"
    assert "cannot claim schematic parity" in report.issues[0]
