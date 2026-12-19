"""Valid board settings and reviewed exceptions for the board-only lane."""

from pathlib import Path

import pytest

from kicad_tooling.hwrepo.contracts import read_model, write_model
from kicad_tooling.hwrepo.design_lint_finding_models import DesignLintIgnore
from kicad_tooling.hwrepo.design_lint_project_inspection import inspect_design_lint_summary
from kicad_tooling.hwrepo.evidence import digest
from kicad_tooling.hwrepo.models import ProjectTestContract, ValidationSummary
from kicad_tooling.hwrepo.project_source_hashes import hash_project_sources
from tests.board_only_lint_support import board_only_project

pytestmark = [pytest.mark.design_lint, pytest.mark.pcb_lint]


def test_board_only_accepts_satisfied_clearance(tmp_path: Path) -> None:
    root, summary_path = board_only_project(tmp_path)
    project = root / "projects/controller/kicad/controller.kicad_pro"
    project.write_text('{"board":{"design_settings":{"rules":{"min_clearance":0.3}}}}')
    summary = read_model(summary_path, ValidationSummary)
    hashes = hash_project_sources(root, ("projects/controller/kicad",))
    checks = dict(summary.checks)
    for key in ("source_scope", "source_unchanged"):
        checks[key] = checks[key].model_copy(update={"source_hashes": hashes})
    write_model(summary_path, summary.model_copy(update={"checks": checks}))
    report = inspect_design_lint_summary(root, "controller", summary_path)
    assert report.status == "PASS", report.issues
    assert not report.findings
    assert report.source_hashes[project.relative_to(root).as_posix()] == digest(project)


def test_board_only_retains_exact_ignored_finding(tmp_path: Path) -> None:
    root, summary_path = board_only_project(tmp_path)
    initial = inspect_design_lint_summary(root, "controller", summary_path)
    finding = initial.findings[0]
    path = root / "projects/controller/tests/contract.json"
    contract = read_model(path, ProjectTestContract)
    assert contract.design_lint is not None
    policy = contract.design_lint.model_copy(
        update={
            "ignores": (
                DesignLintIgnore(
                    rule_id=finding.rule_id,
                    fingerprint=finding.fingerprint,
                    reason="Synthetic reviewed exception",
                ),
            ),
        }
    )
    write_model(path, contract.model_copy(update={"design_lint": policy}))
    report = inspect_design_lint_summary(root, "controller", summary_path)
    assert report.status == "PASS", report.issues
    assert report.findings[0].disposition == "IGNORED"
