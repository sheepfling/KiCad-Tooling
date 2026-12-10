"""Authored voltage checks on aligned measured-run comparisons."""

from __future__ import annotations

from decimal import Decimal
from pathlib import Path

import pytest
from mcp import Client
from pydantic import ValidationError

from kicad_tooling.hwrepo.contracts import read_model, write_model
from kicad_tooling.hwrepo.evidence import digest
from kicad_tooling.hwrepo.mcp_server import create_server
from kicad_tooling.hwrepo.measured_comparison import compare_measured_series
from kicad_tooling.hwrepo.measured_comparison_models import MeasuredComparisonReport
from kicad_tooling.hwrepo.measured_series_models import MeasuredSeriesReport
from kicad_tooling.hwrepo.physical_voltage_models import (
    VoltageCapture,
    VoltageLimit,
    VoltageRequirement,
)
from tests.mcp_parity_support import McpParityHarness, parity_workspace, run_mcp_parity
from tests.measured_comparison_support import import_measured_pair

pytestmark = pytest.mark.template_checkout


def _voltage_contexts(
    root: Path,
    island: Path,
    baseline: Path,
    candidate: Path,
    *,
    maximum: str = "5.5",
    candidate_load: str = "100 mA",
) -> tuple[Path, Path, Path]:
    captures: list[Path] = []
    for name, receipt, load in (
        ("baseline", baseline, "100 mA"),
        ("candidate", candidate, candidate_load),
    ):
        measured = read_model(receipt, MeasuredSeriesReport)
        source = root / measured.source
        capture_path = island / f"docs/{name}-capture.json"
        write_model(
            capture_path,
            VoltageCapture(
                project_id="controller",
                test_id="sweep",
                source_csv=measured.source,
                source_sha256=measured.source_sha256,
                channel="v",
                unit="V",
                conditions={"load": load, "ambient": "25 C"},
                captured_at=f"2026-11-11T10:0{'0' if name == 'baseline' else '1'}:00Z",
                instrument=f"Synthetic {name} instrument",
                recorded_origin="bench",
            ),
        )
        assert source.is_file()
        captures.append(capture_path)
    requirement = island / "docs/voltage-requirement.json"
    write_model(
        requirement,
        VoltageRequirement(
            project_id="controller",
            test_id="sweep",
            channel="v",
            unit="V",
            conditions={"load": "100 mA", "ambient": "25 C"},
            limit=VoltageLimit(minimum_v=Decimal("0.5"), maximum_v=Decimal(maximum)),
            basis="Synthetic shared voltage envelope",
        ),
    )
    return captures[0], captures[1], requirement


def _compare(
    root: Path,
    baseline: Path,
    candidate: Path,
    captures: tuple[Path, Path, Path],
    output: str,
) -> MeasuredComparisonReport:
    baseline_capture, candidate_capture, requirement = captures
    return compare_measured_series(
        root,
        "controller",
        baseline,
        candidate,
        "v",
        "elapsed",
        Path("build/measured-comparison") / output,
        baseline_capture=baseline_capture,
        candidate_capture=candidate_capture,
        requirement=requirement,
    )


def test_voltage_envelope_is_applied_to_each_exact_saved_run(tmp_path: Path) -> None:
    root, island, _ = parity_workspace(tmp_path)
    baseline, candidate = import_measured_pair(root, island)
    captures = _voltage_contexts(root, island, baseline, candidate)
    report = _compare(root, baseline, candidate, captures, "limits")
    assert report.acceptance is not None
    assert report.acceptance.status == "FAIL"
    assert report.acceptance.scope_match == report.acceptance.conditions_match == "MATCH"
    assert report.acceptance.baseline.status == "PASS"
    assert report.acceptance.baseline.violation_count == 0
    assert report.acceptance.candidate.status == "FAIL"
    assert report.acceptance.candidate.violation_count == 1
    assert report.acceptance.candidate.first_violation is not None
    assert report.acceptance.candidate.first_violation.value_v == Decimal(6)
    output = Path(report.output_directory)
    assert read_model(output / "comparison.json", MeasuredComparisonReport) == report
    assert (output / "baseline-capture.json").read_bytes() == captures[0].read_bytes()
    assert (output / "candidate-capture.json").read_bytes() == captures[1].read_bytes()
    assert (output / "requirement.json").read_bytes() == captures[2].read_bytes()
    page = (output / "index.html").read_text(encoding="utf-8")
    assert 'class="authored-limit" data-limit-kind="minimum"' in page
    assert 'data-limit-value="0.5"' in page and 'data-limit-value="5.5"' in page
    assert "CONDITION_MISMATCH" not in page
    for name, checksum in report.artifacts_sha256.items():
        assert digest(output / name) == checksum


def test_comparison_model_rejects_inconsistent_acceptance_summary(tmp_path: Path) -> None:
    root, island, _ = parity_workspace(tmp_path)
    baseline, candidate = import_measured_pair(root, island)
    captures = _voltage_contexts(root, island, baseline, candidate)
    report = _compare(root, baseline, candidate, captures, "typed-acceptance")
    assert report.acceptance is not None

    false_pass = report.model_dump()
    false_pass["acceptance"]["status"] = "PASS"
    with pytest.raises(ValidationError, match="must match its per-run results"):
        MeasuredComparisonReport.model_validate(false_pass)

    missing_requirement = report.model_dump()
    missing_requirement["acceptance"]["requirement_state"] = "MISSING"
    with pytest.raises(ValidationError, match="MISSING requirement cannot carry a digest or model"):
        MeasuredComparisonReport.model_validate(missing_requirement)

    detached_run = report.model_dump()
    detached_run["acceptance"]["candidate"]["samples"] += 1
    with pytest.raises(ValidationError, match="sample count differs from its selected run"):
        MeasuredComparisonReport.model_validate(detached_run)

    wrong_capture_artifact = report.model_dump()
    wrong_capture_artifact["artifacts_sha256"]["candidate-capture.json"] = "0" * 64
    with pytest.raises(ValidationError, match="candidate capture digest differs from its artifact"):
        MeasuredComparisonReport.model_validate(wrong_capture_artifact)


def test_interpolation_does_not_change_exact_sample_acceptance(tmp_path: Path) -> None:
    root, island, _ = parity_workspace(tmp_path)
    baseline, candidate = import_measured_pair(
        root,
        island,
        baseline_csv="t,v\n0,1\n1,2\n2,3\n",
        candidate_csv="t,v\n10,2\n10.5,4\n12,6\n",
    )
    captures = _voltage_contexts(root, island, baseline, candidate, maximum="10")
    exact = _compare(root, baseline, candidate, captures, "exact-acceptance")
    interpolated = compare_measured_series(
        root,
        "controller",
        baseline,
        candidate,
        "v",
        "elapsed",
        Path("build/measured-comparison/interpolated-display"),
        baseline_capture=captures[0],
        candidate_capture=captures[1],
        requirement=captures[2],
        interpolation="linear",
        max_gap_s=Decimal(2),
    )

    assert exact.acceptance is not None and interpolated.acceptance is not None
    assert interpolated.interpolation is not None
    assert exact.acceptance == interpolated.acceptance
    assert interpolated.acceptance.baseline.samples == 3
    assert interpolated.acceptance.candidate.samples == 3


def test_condition_mismatch_blocks_limit_guides_and_acceptance(tmp_path: Path) -> None:
    root, island, _ = parity_workspace(tmp_path)
    baseline, candidate = import_measured_pair(root, island)
    captures = _voltage_contexts(root, island, baseline, candidate, candidate_load="200 mA")
    report = _compare(root, baseline, candidate, captures, "condition-mismatch")
    assert report.acceptance is not None
    assert report.acceptance.status == "REVIEW"
    assert report.acceptance.scope_match == "MATCH"
    assert report.acceptance.conditions_match == "MISMATCH"
    assert report.acceptance.baseline.status == "PASS"
    assert report.acceptance.candidate.status == "CONDITION_MISMATCH"
    page = (Path(report.output_directory) / "index.html").read_text(encoding="utf-8")
    assert "conditions mismatch" in page
    assert "CONDITION_MISMATCH" in page
    assert 'class="authored-limit"' not in page


def test_missing_requirement_keeps_acceptance_in_review(tmp_path: Path) -> None:
    root, island, _ = parity_workspace(tmp_path)
    baseline, candidate = import_measured_pair(root, island)
    captures = _voltage_contexts(root, island, baseline, candidate)
    captures[2].unlink()

    report = _compare(root, baseline, candidate, captures, "missing-requirement")

    assert report.acceptance is not None
    assert report.acceptance.status == "REVIEW"
    assert report.acceptance.requirement_state == "MISSING"
    assert report.acceptance.requirement is None
    assert report.acceptance.requirement_sha256 is None
    assert report.acceptance.scope_match == "UNASSESSED"
    assert report.acceptance.conditions_match == "UNASSESSED"
    assert report.acceptance.baseline.status == report.acceptance.candidate.status == "NO_LIMIT"
    assert "requirement.json" not in report.artifacts_sha256


def test_changed_source_is_stale_and_partial_inputs_are_rejected(tmp_path: Path) -> None:
    root, island, _ = parity_workspace(tmp_path)
    baseline, candidate = import_measured_pair(root, island)
    captures = _voltage_contexts(root, island, baseline, candidate, maximum="10")
    measured = read_model(baseline, MeasuredSeriesReport)
    (root / measured.source).write_text("t,v\n0,9\n1,9\n2,9\n", encoding="utf-8")
    stale = _compare(root, baseline, candidate, captures, "stale")
    assert stale.acceptance is not None
    assert stale.acceptance.status == "REVIEW"
    assert stale.acceptance.baseline.status == "STALE"
    assert stale.acceptance.candidate.status == "PASS"
    with pytest.raises(ValueError, match="must be selected together"):
        compare_measured_series(
            root,
            "controller",
            baseline,
            candidate,
            "v",
            "elapsed",
            baseline_capture=captures[0],
        )


class _MeasuredAcceptanceParity(McpParityHarness):
    async def _case_test_cli_mcp_voltage_acceptance_comparison_parity(self) -> None:
        baseline, candidate = import_measured_pair(self.root, self.island)
        captures = _voltage_contexts(self.root, self.island, baseline, candidate, maximum="10")
        baseline_capture, candidate_capture, requirement = captures
        cli = await self.cli(
            "kicad_tooling.measured_comparison",
            MeasuredComparisonReport,
            "--project",
            "controller",
            "--baseline",
            str(baseline),
            "--candidate",
            str(candidate),
            "--channel",
            "v",
            "--alignment",
            "elapsed",
            "--baseline-capture",
            str(baseline_capture),
            "--candidate-capture",
            str(candidate_capture),
            "--requirement",
            str(requirement),
            "--output",
            "build/measured-comparison/cli-voltage",
        )
        arguments = {
            "project_id": "controller",
            "baseline": baseline.relative_to(self.root).as_posix(),
            "candidate": candidate.relative_to(self.root).as_posix(),
            "channel": "v",
            "alignment": "elapsed",
            "baseline_capture": baseline_capture.relative_to(self.root).as_posix(),
            "candidate_capture": candidate_capture.relative_to(self.root).as_posix(),
            "requirement": requirement.relative_to(self.root).as_posix(),
            "view_id": "mcp-voltage",
        }
        async with Client(create_server(self.root, allow_exports=True), mode="legacy") as client:
            mcp = await self.call(
                client, "compare_measured_runs", MeasuredComparisonReport, arguments
            )
        self.receipt_equal(cli, mcp, "output_directory")
        self.assertEqual(cli.acceptance, mcp.acceptance)
        self.assertEqual(
            (Path(cli.output_directory) / "index.html").read_bytes(),
            (Path(mcp.output_directory) / "index.html").read_bytes(),
        )


@pytest.mark.parity_lint
def test_cli_mcp_voltage_acceptance_comparison_parity() -> None:
    run_mcp_parity(
        _MeasuredAcceptanceParity,
        "_case_test_cli_mcp_voltage_acceptance_comparison_parity",
    )
