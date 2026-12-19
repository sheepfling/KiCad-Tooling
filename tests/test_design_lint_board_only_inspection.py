"""Public board-only inspection uses native DRC receipts without a netlist."""

from pathlib import Path

import pytest

from kicad_tooling.hwrepo.design_lint_board_only_policy import unsupported_board_only_policy
from kicad_tooling.hwrepo.design_lint_project_inspection import inspect_design_lint_summary
from kicad_tooling.hwrepo.models import DesignLintPolicy
from tests.board_only_lint_support import board_only_project

pytestmark = [pytest.mark.design_lint, pytest.mark.pcb_lint]


def test_board_only_reports_clearance_without_schematic_evidence(tmp_path: Path) -> None:
    root, summary = board_only_project(tmp_path)
    report = inspect_design_lint_summary(root, "controller", summary)
    assert report.status == "REVIEW", report.issues
    assert report.netlist_sha256 is None
    assert report.connectivity_snapshot is None
    assert any(f.rule_id == "pcb.clearance_minimum_underconfigured" for f in report.findings)
    assert report.policy_sha256 is not None


def test_board_only_rejects_changed_drc_receipt(tmp_path: Path) -> None:
    root, summary = board_only_project(tmp_path)
    (summary.parent / "drc.json").write_text("{}")
    report = inspect_design_lint_summary(root, "controller", summary)
    assert report.status == "BLOCKED"
    assert "DRC report" in report.issues[0]


def test_board_only_rejects_unhandled_policy_maps() -> None:
    from kicad_tooling.hwrepo.pcb_track_width_models import (
        PcbTrackWidthMap,
        PcbTrackWidthRequirement,
    )

    assert unsupported_board_only_policy(DesignLintPolicy()) == ()
    policy = DesignLintPolicy(
        pcb_track_width_map=PcbTrackWidthMap(
            basis="Synthetic",
            requirements=(
                PcbTrackWidthRequirement(
                    id="rail", basis="Synthetic", net="VCC", minimum_width_um=200
                ),
            ),
        )
    )
    assert unsupported_board_only_policy(policy) == ("pcb_track_width_map",)
