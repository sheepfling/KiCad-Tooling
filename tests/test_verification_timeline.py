"""Ordered release timelines preserve explicit evidence and missing states."""

from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path

import pytest
from mcp import Client
from pydantic import JsonValue, ValidationError

import kicad_tooling.hwrepo.verification_timeline as verification_timeline_service
from kicad_tooling.git import run_git_text
from kicad_tooling.hwrepo.contracts import read_model, write_model
from kicad_tooling.hwrepo.evidence import digest
from kicad_tooling.hwrepo.mcp_server import create_server
from kicad_tooling.hwrepo.models import ValidationSummary
from kicad_tooling.hwrepo.review_overview_models import ReviewOverviewReport
from kicad_tooling.hwrepo.verification_history_models import HistoryReadiness
from kicad_tooling.hwrepo.verification_timeline import (
    build_verification_timeline,
    readiness_change,
    source_ancestry,
)
from kicad_tooling.hwrepo.verification_timeline_models import (
    TimelinePointSelection,
    VerificationTimelineReport,
)
from tests.mcp_parity_support import McpParityHarness, parity_workspace, run_mcp_parity
from tests.support import initialize_git
from tests.verification_history_support import (
    add_verification,
    saved_snapshot,
    verification_history_fixtures,
)

pytestmark = pytest.mark.template_checkout
MANIFEST = "examples/projects/controller/project.json"


def _commit(root: Path, message: str) -> str:
    env = os.environ.copy()
    env.update(
        {
            "GIT_AUTHOR_NAME": "Timeline Test",
            "GIT_AUTHOR_EMAIL": "timeline@example.invalid",
            "GIT_COMMITTER_NAME": "Timeline Test",
            "GIT_COMMITTER_EMAIL": "timeline@example.invalid",
        }
    )
    subprocess.run(("git", "-C", str(root), "add", "--all"), check=True, env=env)
    subprocess.run(("git", "-C", str(root), "commit", "-qm", message), check=True, env=env)
    return run_git_text(root, "rev-parse", "HEAD").stdout.strip()


def _bind_commit(root: Path, overview_path: Path, commit: str) -> None:
    overview = read_model(overview_path, ReviewOverviewReport)
    native_item = next(item for item in overview.items if item.kind == "native")
    assert native_item.selected_path is not None
    summary_path = root / native_item.selected_path
    summary = read_model(summary_path, ValidationSummary)
    write_model(summary_path, summary.model_copy(update={"checked_commit": commit}))
    items = tuple(
        item.model_copy(update={"source_commit": commit, "report_sha256": digest(summary_path)})
        if item.kind == "native"
        else item
        for item in overview.items
    )
    write_model(overview_path, overview.model_copy(update={"items": items}))


def test_three_point_timeline_preserves_order_and_missing_stage_states(tmp_path: Path) -> None:
    root, _, _ = parity_workspace(tmp_path)
    baseline, candidate, _, candidate_release = verification_history_fixtures(root)
    candidate_view = read_model(candidate, ReviewOverviewReport)
    middle = saved_snapshot(
        root,
        "middle",
        dict(candidate_view.current_source_hashes),
        later=True,
    )
    baseline_verification = add_verification(root, baseline, status="FAIL", with_native=True)
    add_verification(root, middle, status="PASS", with_native=False)
    candidate_verification = add_verification(root, candidate, status="PASS", with_native=False)
    baseline_verification.write_text(
        baseline_verification.read_text(encoding="utf-8") + " ", encoding="utf-8"
    )
    candidate_verification.unlink()

    report = build_verification_timeline(
        root,
        "controller",
        (
            TimelinePointSelection(label="before", overview=baseline.relative_to(root).as_posix()),
            TimelinePointSelection(
                label="middle",
                overview=middle.relative_to(root).as_posix(),
                release=candidate_release.relative_to(root).as_posix(),
            ),
            TimelinePointSelection(
                label="after",
                overview=candidate.relative_to(root).as_posix(),
                release=candidate_release.relative_to(root).as_posix(),
            ),
        ),
        output=Path("build/verification-timeline/three-point"),
    )

    assert [point.label for point in report.points] == ["before", "middle", "after"]
    assert report.schema_version == "4"
    assert [(item.before, item.after) for item in report.transitions] == [
        ("before", "middle"),
        ("middle", "after"),
    ]
    schema_two_payload = json.loads(report.model_dump_json())
    schema_two_payload["schema_version"] = "2"
    for transition in schema_two_payload["transitions"]:
        transition.pop("artifact_comparison_available")
    assert (
        VerificationTimelineReport.model_validate_json(
            json.dumps(schema_two_payload)
        ).schema_version
        == "2"
    )
    schema_three_payload = json.loads(report.model_dump_json())
    schema_three_payload["schema_version"] = "3"
    for transition in schema_three_payload["transitions"]:
        transition.pop("artifact_comparison_available")
    assert (
        VerificationTimelineReport.model_validate_json(
            json.dumps(schema_three_payload)
        ).schema_version
        == "3"
    )
    assert [item.source_ancestry for item in report.transitions] == ["UNKNOWN", "SAME"]
    first, second = report.transitions
    assert first.artifact_comparison_available is False
    assert second.artifact_comparison_available is True
    assert len(second.artifact_changes) == 1
    assert second.artifact_changes[0].change == "UNCHANGED"
    assert (
        next(item for item in first.stage_changes if item.name == "verification").before == "STALE"
    )
    assert next(item for item in first.stage_changes if item.name == "verification").after == "PASS"
    assert (
        next(item for item in second.stage_changes if item.name == "verification").after
        == "MISSING"
    )
    assert next(item for item in second.stage_changes if item.name == "native").after == "MISSING"
    assert any(item.change == "CHANGED_FINGERPRINT" for item in first.finding_changes)
    assert not report.build_authorized
    output = Path(report.output_directory)
    source_index = dict(report.artifacts_sha256)
    validated = VerificationTimelineReport.model_validate(
        {
            **report.model_dump(exclude={"points", "transitions"}),
            "points": report.points,
            "transitions": report.transitions,
            "artifacts_sha256": source_index,
        }
    )
    source_index["later-change.txt"] = "3" * 64
    assert "later-change.txt" not in validated.artifacts_sha256
    assert not isinstance(validated.artifacts_sha256, dict)
    assert validated.model_dump(mode="json")["artifacts_sha256"] == dict(validated.artifacts_sha256)
    assert read_model(output / "timeline.json", VerificationTimelineReport) == report
    forged_evidence = json.loads(report.model_dump_json())
    evidence_change = forged_evidence["transitions"][0]["evidence_changes"][0]
    evidence_change["change"] = (
        "UNCHANGED" if evidence_change["change"] != "UNCHANGED" else "CHANGED"
    )
    with pytest.raises(ValidationError, match="Evidence change labels must match"):
        VerificationTimelineReport.model_validate_json(json.dumps(forged_evidence))
    forged_stage = json.loads(report.model_dump_json())
    stage_change = forged_stage["transitions"][0]["stage_changes"][0]
    stage_change["change"] = "UNCHANGED" if stage_change["change"] != "UNCHANGED" else "CHANGED"
    with pytest.raises(ValidationError, match="Stage change labels must match"):
        VerificationTimelineReport.model_validate_json(json.dumps(forged_stage))
    forged = json.loads(report.model_dump_json())
    readiness = forged["transitions"][0]["readiness_change"]
    readiness["change"] = "CHANGED" if readiness["change"] == "UNCHANGED" else "UNCHANGED"
    with pytest.raises(ValidationError, match="Timeline readiness change must match"):
        VerificationTimelineReport.model_validate_json(json.dumps(forged))
    forged_artifact_availability = json.loads(report.model_dump_json())
    forged_artifact_availability["transitions"][0]["artifact_comparison_available"] = True
    with pytest.raises(ValidationError, match="artifact comparison availability"):
        VerificationTimelineReport.model_validate_json(json.dumps(forged_artifact_availability))
    misaligned = json.loads(report.model_dump_json())
    misaligned["transitions"][0]["after"] = "after"
    with pytest.raises(ValidationError, match="transitions must connect adjacent points"):
        VerificationTimelineReport.model_validate_json(json.dumps(misaligned))
    missing_transition = json.loads(report.model_dump_json())
    missing_transition["transitions"] = missing_transition["transitions"][:-1]
    with pytest.raises(ValidationError, match="transitions must connect adjacent points"):
        VerificationTimelineReport.model_validate_json(json.dumps(missing_transition))
    duplicate_labels = json.loads(report.model_dump_json())
    duplicate_labels["points"][1]["label"] = "before"
    with pytest.raises(ValidationError, match="point labels must be unique"):
        VerificationTimelineReport.model_validate_json(json.dumps(duplicate_labels))
    too_few_points = json.loads(report.model_dump_json())
    too_few_points["points"] = too_few_points["points"][:1]
    too_few_points["transitions"] = []
    with pytest.raises(ValidationError, match="between 2 and 32 points"):
        VerificationTimelineReport.model_validate_json(json.dumps(too_few_points))
    too_many_points = json.loads(report.model_dump_json())
    point_template = too_many_points["points"][0]
    too_many_points["points"] = [
        {**point_template, "label": f"point-{index}"} for index in range(33)
    ]
    with pytest.raises(ValidationError, match="between 2 and 32 points"):
        VerificationTimelineReport.model_validate_json(json.dumps(too_many_points))
    legacy = dict(forged)
    legacy["schema_version"] = "1"
    for transition in legacy["transitions"]:
        transition.pop("artifact_comparison_available")
    assert VerificationTimelineReport.model_validate_json(json.dumps(legacy)).schema_version == "1"
    html = (output / "index.html").read_text(encoding="utf-8")
    assert "Points appear in the order explicitly supplied" in html
    assert "Git could not prove ancestry" in html
    assert (
        "Artifact comparison unavailable until both selected release manifests are readable."
        in html
    )
    assert "Artifact comparison is available from both selected release manifests." in html


def test_late_overview_change_removes_staged_timeline(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root, _, _ = parity_workspace(tmp_path)
    baseline, candidate, _, _ = verification_history_fixtures(root)
    output = Path("build/verification-timeline/late-overview-change")
    original_write = verification_timeline_service.write_model

    def write_then_change(path: Path, report: VerificationTimelineReport) -> None:
        original_write(path, report)
        if path.name == "timeline.json":
            baseline.write_text(baseline.read_text(encoding="utf-8") + " ", encoding="utf-8")

    monkeypatch.setattr(verification_timeline_service, "write_model", write_then_change)
    with pytest.raises(ValueError, match="Selected overview or evidence changed"):
        build_verification_timeline(
            root,
            "controller",
            (
                TimelinePointSelection(
                    label="baseline", overview=baseline.relative_to(root).as_posix()
                ),
                TimelinePointSelection(
                    label="candidate", overview=candidate.relative_to(root).as_posix()
                ),
            ),
            output=output,
        )

    reserved = root / output
    assert not reserved.exists()
    assert not tuple(reserved.parent.glob(f".{reserved.name}.*"))


def test_staged_timeline_page_change_removes_receipt(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root, _, _ = parity_workspace(tmp_path)
    baseline, candidate, _, _ = verification_history_fixtures(root)
    output = Path("build/verification-timeline/late-page-change")
    original_write = verification_timeline_service.write_model

    def write_then_change_page(path: Path, report: VerificationTimelineReport) -> None:
        original_write(path, report)
        if path.name == "timeline.json":
            (path.parent / "index.html").write_text("tampered", encoding="utf-8")

    monkeypatch.setattr(verification_timeline_service, "write_model", write_then_change_page)
    with pytest.raises(ValueError, match="Staged timeline page changed"):
        build_verification_timeline(
            root,
            "controller",
            (
                TimelinePointSelection(
                    label="baseline", overview=baseline.relative_to(root).as_posix()
                ),
                TimelinePointSelection(
                    label="candidate", overview=candidate.relative_to(root).as_posix()
                ),
            ),
            output=output,
        )

    reserved = root / output
    assert not reserved.exists()
    assert not tuple(reserved.parent.glob(f".{reserved.name}.*"))


def test_source_ancestry_is_reported_only_when_git_proves_it(tmp_path: Path) -> None:
    root = tmp_path / "repository"
    root.mkdir()
    initialize_git(root)
    (root / "README.md").write_text("base\n", encoding="utf-8")
    first = _commit(root, "base")
    (root / "README.md").write_text("next\n", encoding="utf-8")
    second = _commit(root, "next")

    assert source_ancestry(root, first, second) == "ANCESTOR"
    assert source_ancestry(root, second, first) == "NOT_ANCESTOR"
    assert source_ancestry(root, "a" * 40, "b" * 40) == "UNKNOWN"
    assert source_ancestry(root, first, first) == "SAME"


def test_timeline_uses_real_commits_from_selected_native_receipts(tmp_path: Path) -> None:
    root, _, _ = parity_workspace(tmp_path)
    first = _commit(root, "initial source")
    (root / "README.md").write_text("later source\n", encoding="utf-8")
    second = _commit(root, "later source")

    from kicad_tooling.hwrepo.discovery import load_config
    from kicad_tooling.hwrepo.project_source_hashes import hash_project_sources

    source = hash_project_sources(root, load_config(root, MANIFEST).source_roots)
    before = saved_snapshot(root, "ancestry-before", dict(source), later=False)
    after = saved_snapshot(root, "ancestry-after", dict(source), later=True)
    _bind_commit(root, before, first)
    _bind_commit(root, after, second)
    report = build_verification_timeline(
        root,
        "controller",
        (
            TimelinePointSelection(label="first", overview=before.relative_to(root).as_posix()),
            TimelinePointSelection(label="second", overview=after.relative_to(root).as_posix()),
        ),
    )

    assert report.transitions[0].source_ancestry == "ANCESTOR"


def test_readiness_issue_deltas_require_two_current_receipts() -> None:
    before = HistoryReadiness(
        receipt="build/readiness/before.json",
        status="FAIL",
        integrity="CURRENT",
        source_stable=True,
        artifact_enumeration_complete=True,
        evidence_references_match=True,
        report_artifact_digests_match=True,
        issue_codes=("MISSING_ARTIFACT",),
    )
    after = HistoryReadiness(
        receipt="build/readiness/after.json",
        status="PASS",
        integrity="CURRENT",
        source_stable=True,
        artifact_enumeration_complete=True,
        evidence_references_match=True,
        report_artifact_digests_match=True,
        issue_codes=(),
    )
    current = readiness_change(before, after)
    assert current.comparison_available
    assert current.removed_issue_codes == ("MISSING_ARTIFACT",)

    stale = readiness_change(before, after.model_copy(update={"integrity": "STALE"}))
    assert not stale.comparison_available
    assert not stale.added_issue_codes and not stale.removed_issue_codes


def test_readiness_change_tracks_each_captured_comparability_check() -> None:
    before = HistoryReadiness(status="PASS", integrity="CURRENT")
    after = before.model_copy(update={"report_artifact_digests_match": True})

    comparison = readiness_change(before, after)

    assert comparison.change == "CHANGED"
    assert not comparison.comparison_available


class _TimelineParity(McpParityHarness):
    async def _case_test_cli_mcp_verification_timeline_parity(self) -> None:
        baseline, candidate, old_release, new_release = verification_history_fixtures(self.root)
        old = baseline.relative_to(self.root).as_posix()
        new = candidate.relative_to(self.root).as_posix()
        old_manifest = old_release.relative_to(self.root).as_posix()
        new_manifest = new_release.relative_to(self.root).as_posix()
        cli = await self.cli(
            "kicad_tooling.verification_timeline",
            VerificationTimelineReport,
            "--project",
            "controller",
            "--point",
            f"baseline={old}",
            "--release",
            f"baseline={old_manifest}",
            "--point",
            f"candidate={new}",
            "--release",
            f"candidate={new_manifest}",
            "--output",
            "build/verification-timeline/cli",
        )
        arguments: dict[str, JsonValue] = {
            "project_id": "controller",
            "view_id": "mcp",
            "points": [
                {"label": "baseline", "overview": old, "release": old_manifest},
                {"label": "candidate", "overview": new, "release": new_manifest},
            ],
        }
        async with Client(create_server(self.root), mode="legacy") as client:
            self.assertTrue(
                (await client.call_tool("export_verification_timeline", arguments)).is_error
            )
        async with Client(create_server(self.root, allow_exports=True), mode="legacy") as client:
            mcp = await self.call(
                client, "export_verification_timeline", VerificationTimelineReport, arguments
            )
        self.receipt_equal(cli, mcp, "output_directory")
        self.assertEqual(
            (Path(cli.output_directory) / "index.html").read_bytes(),
            (Path(mcp.output_directory) / "index.html").read_bytes(),
        )


@pytest.mark.parity_lint
def test_cli_mcp_verification_timeline_parity() -> None:
    run_mcp_parity(_TimelineParity, "_case_test_cli_mcp_verification_timeline_parity")
