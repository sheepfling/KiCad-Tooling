"""Text output retains board-only receipt and toolchain evidence."""

from pathlib import Path

import pytest

from kicad_tooling.hwrepo.design_lint_project_inspection import inspect_design_lint_summary
from kicad_tooling.hwrepo.design_lint_reconciliation import reconcile_design_lint_reports
from kicad_tooling.hwrepo.design_lint_reconciliation_text import reconciliation_text
from kicad_tooling.hwrepo.design_lint_text_report import text_report
from tests.board_only_lint_support import board_only_project

pytestmark = [pytest.mark.design_lint, pytest.mark.pcb_lint]


def test_board_only_text_shows_native_identity(tmp_path: Path) -> None:
    root, summary = board_only_project(tmp_path)
    report = inspect_design_lint_summary(root, "controller", summary)
    evidence = report.board_only_evidence
    assert evidence is not None
    rendered = text_report(report)
    assert evidence.drc_sha256 in rendered
    assert evidence.summary_sha256 in rendered
    assert evidence.kicad_version in rendered
    comparison = reconciliation_text(reconcile_design_lint_reports(report, report))
    assert "Baseline board-only DRC" in comparison
    assert "Current board-only DRC" in comparison
