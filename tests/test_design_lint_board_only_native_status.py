"""Native DRC failures remain visible independently of lint disposition."""

import json
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.contracts import read_model, write_model
from kicad_tooling.hwrepo.design_lint_project_inspection import inspect_design_lint_summary
from kicad_tooling.hwrepo.evidence import digest
from kicad_tooling.hwrepo.native_project_validation_models import ValidationSummary
from tests.board_only_lint_support import board_only_project

pytestmark = [pytest.mark.design_lint, pytest.mark.pcb_lint]


def test_board_only_retains_native_drc_failure(tmp_path: Path) -> None:
    root, summary_path = board_only_project(tmp_path)
    drc_path = summary_path.parent / "drc.json"
    payload = json.loads(drc_path.read_text())
    payload["violations"] = [{"type": "clearance", "severity": "error"}]
    drc_path.write_text(json.dumps(payload))
    command_path = summary_path.parent / "drc.command.json"
    command = json.loads(command_path.read_text())
    command["returncode"] = 5
    command_path.write_text(json.dumps(command))
    summary = read_model(summary_path, ValidationSummary)
    checks = dict(summary.checks)
    checks["drc"] = checks["drc"].model_copy(
        update={"status": "FAIL", "returncode": 5, "findings": 1}
    )
    write_model(
        summary_path,
        summary.model_copy(
            update={
                "status": "FAIL",
                "checks": checks,
                "artifacts_sha256": {
                    "drc.json": digest(drc_path),
                    "drc.command.json": digest(command_path),
                },
            }
        ),
    )
    report = inspect_design_lint_summary(root, "controller", summary_path)
    assert report.status == "REVIEW", report.issues
    assert report.native_status == "FAIL"
    assert report.board_only_evidence is not None
    assert report.board_only_evidence.native_drc_status == "FAIL"
