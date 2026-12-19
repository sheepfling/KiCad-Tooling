"""Board-only findings obey the same reviewed decisions as schematic projects."""

from pathlib import Path

import pytest

from kicad_tooling.hwrepo.contracts import read_model, write_model
from kicad_tooling.hwrepo.design_lint_finding_models import DesignLintIgnore, DesignLintRuleOverride
from kicad_tooling.hwrepo.design_lint_project_inspection import inspect_design_lint_summary
from kicad_tooling.hwrepo.models import ProjectTestContract
from tests.board_only_lint_support import board_only_project

pytestmark = [pytest.mark.design_lint, pytest.mark.pcb_lint]


def test_board_only_block_override_and_expired_ignore(tmp_path: Path) -> None:
    root, summary = board_only_project(tmp_path)
    initial = inspect_design_lint_summary(root, "controller", summary)
    finding = initial.findings[0]
    path = root / "projects/controller/tests/contract.json"
    contract = read_model(path, ProjectTestContract)
    assert contract.design_lint is not None
    policy = contract.design_lint.model_copy(
        update={
            "review_date": "2026-12-19",
            "rules": (
                DesignLintRuleOverride(
                    rule_id=finding.rule_id, mode="block", reason="Synthetic gate"
                ),
            ),
            "ignores": (
                DesignLintIgnore(
                    rule_id=finding.rule_id,
                    fingerprint=finding.fingerprint,
                    reason="Synthetic expired decision",
                    valid_through="2026-12-18",
                ),
            ),
        }
    )
    write_model(path, contract.model_copy(update={"design_lint": policy}))
    report = inspect_design_lint_summary(root, "controller", summary)
    assert report.status == "FAIL", report.issues
    assert report.findings[0].disposition == "OPEN"
    assert len(report.expired_ignores) == 1


def test_board_only_rejects_source_drift(tmp_path: Path) -> None:
    root, summary = board_only_project(tmp_path)
    board = root / "projects/controller/kicad/controller.kicad_pcb"
    board.write_text("changed synthetic board")
    report = inspect_design_lint_summary(root, "controller", summary)
    assert report.status == "BLOCKED"
    assert "hashes" in report.issues[0]
