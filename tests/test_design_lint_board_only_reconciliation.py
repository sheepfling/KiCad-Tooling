"""Compare board-only report evidence without schematic snapshots."""

from pathlib import Path

import pytest

from kicad_tooling.hwrepo.design_lint_project_inspection import inspect_design_lint_summary
from kicad_tooling.hwrepo.design_lint_reconciliation import reconcile_design_lint_reports
from kicad_tooling.hwrepo.design_lint_reconciliation_models import DesignLintReconciliationReport
from kicad_tooling.hwrepo.design_lint_report_models import DesignLintReport
from tests.board_only_lint_support import board_only_project

pytestmark = [pytest.mark.design_lint, pytest.mark.pcb_lint]


def test_board_only_reconciles_with_retained_receipts(tmp_path: Path) -> None:
    root, summary = board_only_project(tmp_path)
    report = inspect_design_lint_summary(root, "controller", summary)
    result = reconcile_design_lint_reports(report, report)
    assert result.status == "REVIEW"  # An open finding remains open.
    assert result.schema_version == "6"
    assert result.baseline_board_only_evidence == report.board_only_evidence
    assert result.transitions[0].kind == "PERSISTING"
    assert len(result.context_changes) == 2
    assert all(
        "open finding" in s or "Current lint report is REVIEW" in s for s in result.context_changes
    )
    assert DesignLintReconciliationReport.model_validate_json(result.model_dump_json()) == result


def test_board_only_reconciliation_rejects_toolchain_change(tmp_path: Path) -> None:
    root, summary = board_only_project(tmp_path)
    report = inspect_design_lint_summary(root, "controller", summary)
    payload = report.model_dump(mode="python")
    payload["board_only_evidence"]["kicad_version"] = "10.0.0"
    changed = DesignLintReport.model_validate(payload)
    result = reconcile_design_lint_reports(report, changed)
    assert result.status == "BLOCKED"
    assert "different exact KiCad versions" in (result.issue or "")
    assert not result.transitions


def test_board_only_reconciliation_rejects_mixed_evidence(tmp_path: Path) -> None:
    root, summary = board_only_project(tmp_path)
    report = inspect_design_lint_summary(root, "controller", summary)
    payload = report.model_dump(mode="python")
    payload["board_only_evidence"] = None
    payload["netlist_sha256"] = "a" * 64
    schematic = DesignLintReport.model_validate(payload)
    result = reconcile_design_lint_reports(report, schematic)
    assert result.status == "BLOCKED"
    assert "different evidence lanes" in (result.issue or "")


def test_board_only_reconciliation_detects_changed_receipt(tmp_path: Path) -> None:
    root, summary = board_only_project(tmp_path)
    report = inspect_design_lint_summary(root, "controller", summary)
    payload = report.model_dump(mode="python")
    payload["board_only_evidence"]["summary_sha256"] = "b" * 64
    changed = DesignLintReport.model_validate(payload)
    result = reconcile_design_lint_reports(report, changed)
    assert result.status == "REVIEW"
    assert "Board-only native evidence changed" in result.context_changes
    assert result.current_board_only_evidence == changed.board_only_evidence
