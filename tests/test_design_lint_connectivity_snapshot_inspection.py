"""The source-bound snapshot path fails closed without a native netlist digest."""

from __future__ import annotations

from pathlib import Path

import pytest

from kicad_tooling.hwrepo import design_lint_project_inspection
from kicad_tooling.hwrepo.contract_coach import inspect_summary
from kicad_tooling.hwrepo.contract_coach_models import ContractCoachReport
from kicad_tooling.hwrepo.design_lint_report_models import DesignLintReport
from tests.contract_coach_support import ContractCoachWorkspace

pytestmark = [pytest.mark.design_lint, pytest.mark.evidence_lint, pytest.mark.slow]


def test_ready_inspection_without_netlist_digest_blocks_snapshot_capture(
    coach_workspace: ContractCoachWorkspace,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    coach = inspect_summary(
        coach_workspace.root,
        coach_workspace.project_id,
        coach_workspace.native / "summary.json",
    )
    assert coach.status == "READY_FOR_REVIEW"
    assert coach.observed is not None

    def coach_without_netlist_digest(
        _root: Path, _project_id: str, _native_summary: Path
    ) -> ContractCoachReport:
        return coach.model_copy(update={"netlist_sha256": None})

    monkeypatch.setattr(
        design_lint_project_inspection,
        "inspect_contract_summary",
        coach_without_netlist_digest,
    )

    def unexpected_evaluation(*_args: object, **_kwargs: object) -> DesignLintReport:
        raise AssertionError("A missing netlist digest must block before lint evaluation")

    monkeypatch.setattr(design_lint_project_inspection, "evaluate_request", unexpected_evaluation)
    report = design_lint_project_inspection.inspect_design_lint_summary(
        coach_workspace.root,
        coach_workspace.project_id,
        coach_workspace.native / "summary.json",
    )

    assert report.status == "BLOCKED"
    assert report.connectivity_snapshot is None
    assert any("netlist hash is unavailable" in issue for issue in report.issues)
    assert report.project_manifest_sha256 is not None
    assert report.policy_path is not None
    assert report.policy_sha256 is not None
