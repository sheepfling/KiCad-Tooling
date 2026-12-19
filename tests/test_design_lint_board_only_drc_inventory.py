"""Reject contradictory board-only DRC inventories and failed check evidence."""

import json
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.contracts import read_model, write_model
from kicad_tooling.hwrepo.design_lint_project_inspection import inspect_design_lint_summary
from kicad_tooling.hwrepo.evidence import digest
from kicad_tooling.hwrepo.native_project_validation_models import ValidationSummary
from tests.board_only_lint_support import board_only_project

pytestmark = [pytest.mark.design_lint, pytest.mark.pcb_lint]


def test_board_only_rejects_parity_findings(tmp_path: Path) -> None:
    root, summary_path = board_only_project(tmp_path)
    drc_path = summary_path.parent / "drc.json"
    payload = json.loads(drc_path.read_text())
    payload["schematic_parity"] = [{"type": "missing_footprint", "severity": "error"}]
    drc_path.write_text(json.dumps(payload))
    summary = read_model(summary_path, ValidationSummary)
    artifacts = dict(summary.artifacts_sha256)
    artifacts["drc.json"] = digest(drc_path)
    write_model(summary_path, summary.model_copy(update={"artifacts_sha256": artifacts}))
    report = inspect_design_lint_summary(root, "controller", summary_path)
    assert report.status == "BLOCKED"
    assert "schematic parity findings" in report.issues[0]


def test_board_only_rejects_drc_check_error(tmp_path: Path) -> None:
    root, summary_path = board_only_project(tmp_path)
    summary = read_model(summary_path, ValidationSummary)
    checks = dict(summary.checks)
    checks["drc"] = checks["drc"].model_copy(update={"error": "Synthetic interrupted check"})
    write_model(summary_path, summary.model_copy(update={"checks": checks}))
    report = inspect_design_lint_summary(root, "controller", summary_path)
    assert report.status == "BLOCKED"
    assert "completed PCB DRC" in report.issues[0]
