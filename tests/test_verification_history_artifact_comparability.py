"""Release artifact changes need two readable manifest inputs."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from mcp import Client

from kicad_tooling.hwrepo.contracts import read_model
from kicad_tooling.hwrepo.mcp_server import create_server
from kicad_tooling.hwrepo.verification_history import compare_verification_history
from kicad_tooling.hwrepo.verification_history_html import render_verification_history
from kicad_tooling.hwrepo.verification_history_models import VerificationHistoryReport
from tests.mcp_parity_support import McpParityHarness, parity_workspace, run_mcp_parity
from tests.verification_history_support import verification_history_fixtures

pytestmark = pytest.mark.template_checkout


@pytest.mark.parametrize("baseline_selection", ("unselected", "missing"))
def test_one_sided_release_manifest_does_not_create_artifact_deltas(
    tmp_path: Path,
    baseline_selection: str,
) -> None:
    root, _, _ = parity_workspace(tmp_path)
    baseline, candidate, _, selected_release = verification_history_fixtures(root)
    baseline_release = (
        None if baseline_selection == "unselected" else root / "releases/missing.json"
    )

    report = compare_verification_history(
        root,
        "controller",
        baseline,
        candidate,
        baseline_release=baseline_release,
        candidate_release=selected_release,
        output=Path(f"build/verification-history/artifact-{baseline_selection}"),
    )

    assert report.artifact_changes == ()
    assert report.artifact_comparison_available is False
    approval_change = report.release_approval_change
    assert approval_change is not None
    assert approval_change.comparison_available is False
    assert approval_change.status_change is None
    assert approval_change.approval_change is None
    assert approval_change.before_status == report.baseline_release.status
    assert approval_change.after_status == report.candidate_release.status
    assert approval_change.before_approval == report.baseline_release.approval
    assert approval_change.after_approval == report.candidate_release.approval
    saved_report = Path(report.output_directory) / "history.json"
    assert (
        json.loads(saved_report.read_text(encoding="utf-8"))["artifact_comparison_available"]
        is False
    )
    serialized = json.loads(saved_report.read_text(encoding="utf-8"))
    assert serialized["release_approval_change"]["comparison_available"] is False
    assert "status_change" not in serialized["release_approval_change"]
    assert "approval_change" not in serialized["release_approval_change"]
    assert read_model(saved_report, VerificationHistoryReport) == report
    page = Path(report.output_directory) / "index.html"
    html = page.read_text(encoding="utf-8")
    assert "Artifact comparison unavailable" in html
    assert "Approval comparison unavailable" in html
    assert "<td>UNAVAILABLE</td>" in html

    legacy_payload = json.loads(saved_report.read_text(encoding="utf-8"))
    legacy_payload["schema_version"] = "4"
    legacy_payload["release_approval_change"].pop("comparison_available")
    legacy_report = VerificationHistoryReport.model_validate_json(json.dumps(legacy_payload))
    legacy_html = render_verification_history(root, legacy_report)
    assert "Approval comparison unavailable" in legacy_html
    assert "<td>UNAVAILABLE</td>" in legacy_html


def test_readable_manifest_pair_has_explicit_artifact_comparison(tmp_path: Path) -> None:
    root, _, _ = parity_workspace(tmp_path)
    baseline, candidate, baseline_release, candidate_release = verification_history_fixtures(root)

    report = compare_verification_history(
        root,
        "controller",
        baseline,
        candidate,
        baseline_release=baseline_release,
        candidate_release=candidate_release,
        output=Path("build/verification-history/artifact-pair"),
    )

    assert report.schema_version == "6"
    assert report.artifact_comparison_available is True
    assert report.release_approval_change is not None
    assert report.release_approval_change.comparison_available is True
    assert report.release_approval_change.status_change == "UNCHANGED"
    assert report.release_approval_change.approval_change == "ADDED"
    assert tuple(item.id for item in report.artifact_changes) == ("drawing",)

    schema_five_payload = json.loads(report.model_dump_json())
    schema_five_payload["schema_version"] = "5"
    schema_five_report = VerificationHistoryReport.model_validate_json(
        json.dumps(schema_five_payload)
    )
    assert schema_five_report.schema_version == "5"

    legacy_payload = json.loads(report.model_dump_json())
    legacy_payload["schema_version"] = "3"
    legacy_payload.pop("artifact_comparison_available")
    legacy_report = VerificationHistoryReport.model_validate_json(json.dumps(legacy_payload))
    assert legacy_report.artifact_comparison_available is None
    assert legacy_report.artifact_changes == report.artifact_changes

    schema_four_payload = json.loads(report.model_dump_json())
    schema_four_payload["schema_version"] = "4"
    schema_four_payload["release_approval_change"].pop("comparison_available")
    schema_four_report = VerificationHistoryReport.model_validate_json(
        json.dumps(schema_four_payload)
    )
    assert schema_four_report.release_approval_change is not None
    assert schema_four_report.release_approval_change.comparison_available is None


class _ArtifactComparabilityParity(McpParityHarness):
    async def _case_test_cli_mcp_one_sided_artifact_comparison_parity(self) -> None:
        baseline, candidate, _, selected_release = verification_history_fixtures(self.root)
        baseline_path = baseline.relative_to(self.root).as_posix()
        candidate_path = candidate.relative_to(self.root).as_posix()
        release_path = selected_release.relative_to(self.root).as_posix()
        cli = await self.cli(
            "kicad_tooling.verification_history",
            VerificationHistoryReport,
            "--project",
            "controller",
            "--baseline",
            baseline_path,
            "--candidate",
            candidate_path,
            "--candidate-release",
            release_path,
            "--output",
            "build/verification-history/cli-one-sided-artifacts",
        )
        arguments = {
            "project_id": "controller",
            "view_id": "mcp-one-sided-artifacts",
            "baseline": baseline_path,
            "candidate": candidate_path,
            "candidate_release": release_path,
        }
        async with Client(create_server(self.root, allow_exports=True), mode="legacy") as client:
            mcp = await self.call(
                client,
                "export_verification_history",
                VerificationHistoryReport,
                arguments,
            )

        self.receipt_equal(cli, mcp, "output_directory")
        self.assertFalse(cli.artifact_comparison_available)
        self.assertEqual(cli.artifact_changes, ())
        self.assertEqual(cli.artifact_comparison_available, mcp.artifact_comparison_available)


@pytest.mark.parity_lint
def test_cli_mcp_one_sided_artifact_comparison_parity() -> None:
    run_mcp_parity(
        _ArtifactComparabilityParity,
        "_case_test_cli_mcp_one_sided_artifact_comparison_parity",
    )
