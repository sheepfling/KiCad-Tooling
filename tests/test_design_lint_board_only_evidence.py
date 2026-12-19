"""Board-only report evidence must match its source inventory."""

from pathlib import Path

import pytest

from kicad_tooling.hwrepo.design_lint_project_inspection import inspect_design_lint_summary
from kicad_tooling.hwrepo.design_lint_report_models import DesignLintReport
from tests.board_only_lint_support import board_only_project

pytestmark = [pytest.mark.design_lint, pytest.mark.pcb_lint]


def test_board_only_report_retains_and_validates_receipt_identity(tmp_path: Path) -> None:
    root, summary = board_only_project(tmp_path)
    report = inspect_design_lint_summary(root, "controller", summary)
    assert report.schema_version == "14"
    evidence = report.board_only_evidence
    assert evidence is not None
    assert evidence.summary_path == summary.relative_to(root).as_posix()
    assert evidence.kicad_version == "10.0.5"
    payload = report.model_dump(mode="json")
    payload["board_only_evidence"]["board_sha256"] = "0" * 64
    with pytest.raises(ValueError, match="source inventory"):
        DesignLintReport.model_validate_json(__import__("json").dumps(payload))


def test_board_only_report_cannot_claim_netlist(tmp_path: Path) -> None:
    root, summary = board_only_project(tmp_path)
    report = inspect_design_lint_summary(root, "controller", summary)
    payload = report.model_dump(mode="python")
    payload["netlist_sha256"] = "0" * 64
    with pytest.raises(ValueError, match="schematic connectivity"):
        DesignLintReport.model_validate(payload)
