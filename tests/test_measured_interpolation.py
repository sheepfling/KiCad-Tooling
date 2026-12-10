"""Explicit measured-grid interpolation mechanics; inputs are regression fixtures only."""

from __future__ import annotations

import csv
from decimal import Decimal
from pathlib import Path

import pytest
from mcp import Client

from kicad_tooling.hwrepo.contracts import read_model
from kicad_tooling.hwrepo.evidence import digest
from kicad_tooling.hwrepo.mcp_server import create_server
from kicad_tooling.hwrepo.measured_comparison import compare_measured_series
from kicad_tooling.hwrepo.measured_comparison_models import MeasuredComparisonReport
from tests.mcp_parity_support import McpParityHarness, parity_workspace, run_mcp_parity
from tests.measured_comparison_support import import_measured_pair

pytestmark = pytest.mark.template_checkout


def _runs(
    root: Path,
    island: Path,
    *,
    baseline_csv: str,
    candidate_csv: str,
) -> tuple[Path, Path]:
    return import_measured_pair(
        root,
        island,
        baseline_csv=baseline_csv,
        candidate_csv=candidate_csv,
    )


def test_linear_difference_uses_union_grid_and_retains_full_precision(tmp_path: Path) -> None:
    root, island, _ = parity_workspace(tmp_path)
    baseline, candidate = _runs(
        root,
        island,
        baseline_csv="t,v\n0,0\n1,10\n2,20\n",
        candidate_csv="t,v\n0,0\n0.5,10\n2,40\n",
    )
    report = compare_measured_series(
        root,
        "controller",
        baseline,
        candidate,
        "v",
        "elapsed",
        interpolation="linear",
        max_gap_s=Decimal(2),
    )

    interpolation = report.interpolation
    assert interpolation is not None
    assert interpolation.status == interpolation.plot_status == "READY"
    assert interpolation.grid_points == 4
    assert interpolation.exact_points == 2
    assert interpolation.interpolated_points == 2
    assert interpolation.gap_excluded_points == 0
    output = Path(report.output_directory)
    assert digest(output / interpolation.csv_path) == interpolation.csv_sha256
    assert report.artifacts_sha256[interpolation.csv_path] == interpolation.csv_sha256
    with (output / interpolation.csv_path).open(newline="", encoding="utf-8") as stream:
        rows = list(csv.DictReader(stream))
    assert [row["comparison_time_s"] for row in rows] == ["0", "0.5", "1", "2"]
    assert [Decimal(row["candidate_minus_baseline"]) for row in rows] == [
        Decimal(0),
        Decimal(5),
        Decimal(10),
        Decimal(20),
    ]
    assert rows[1]["baseline_method"] == "LINEAR"
    assert rows[1]["candidate_method"] == "EXACT"
    page = (output / "index.html").read_text(encoding="utf-8")
    assert "Descriptive interpolated difference" in page
    assert "does not extrapolate" in page
    assert "Candidate − baseline" in page
    assert read_model(output / "comparison.json", MeasuredComparisonReport) == report


def test_maximum_gap_excludes_points_and_breaks_the_difference_curve(tmp_path: Path) -> None:
    root, island, _ = parity_workspace(tmp_path)
    baseline, candidate = _runs(
        root,
        island,
        baseline_csv="t,v\n0,0\n1,10\n2,20\n",
        candidate_csv="t,v\n0,0\n0.5,5\n2,20\n",
    )
    report = compare_measured_series(
        root,
        "controller",
        baseline,
        candidate,
        "v",
        "elapsed",
        interpolation="linear",
        max_gap_s=Decimal("0.75"),
    )
    interpolation = report.interpolation
    assert interpolation is not None
    assert interpolation.status == "READY"
    assert interpolation.exact_points == 2
    assert interpolation.interpolated_points == 0
    assert interpolation.gap_excluded_points == 2
    output = Path(report.output_directory)
    with (output / interpolation.csv_path).open(encoding="utf-8") as stream:
        rows = list(csv.DictReader(stream))
    assert [row["status"] for row in rows] == [
        "COMPARABLE",
        "MAX_GAP_EXCEEDED",
        "MAX_GAP_EXCEEDED",
        "COMPARABLE",
    ]
    page = (output / "index.html").read_text(encoding="utf-8")
    assert "2 grid points are excluded" in page
    assert page.count("<circle cx=") == 2
    assert 'data-points="[[0.0,0.0],[2.0,0.0]]"' in page
    assert '<path d="M' not in page


def test_absolute_interpolation_is_confined_to_the_shared_time_interval(tmp_path: Path) -> None:
    root, island, _ = parity_workspace(tmp_path)
    baseline, candidate = _runs(
        root,
        island,
        baseline_csv="t,v\n0,0\n1,10\n2,20\n",
        candidate_csv="t,v\n1,5\n2,15\n3,25\n",
    )
    report = compare_measured_series(
        root,
        "controller",
        baseline,
        candidate,
        "v",
        "absolute",
        interpolation="linear",
        max_gap_s=Decimal(2),
    )
    interpolation = report.interpolation
    assert interpolation is not None
    assert interpolation.overlap_start_seconds == Decimal(1)
    assert interpolation.overlap_stop_seconds == Decimal(2)
    with (Path(report.output_directory) / interpolation.csv_path).open(encoding="utf-8") as stream:
        rows = list(csv.DictReader(stream))
    assert [row["comparison_time_s"] for row in rows] == ["1", "2"]
    assert all(row["status"] == "COMPARABLE" for row in rows)


def test_interpolation_requires_one_explicit_policy_and_positive_gap() -> None:
    arguments = (
        Path("/unused"),
        "controller",
        Path("baseline.json"),
        Path("candidate.json"),
        "v",
        "elapsed",
    )
    with pytest.raises(ValueError, match="must be selected together"):
        compare_measured_series(*arguments, max_gap_s=Decimal(1))
    with pytest.raises(ValueError, match="positive finite"):
        compare_measured_series(
            *arguments,
            interpolation="linear",
            max_gap_s=Decimal(0),
        )


class _MeasuredInterpolationParity(McpParityHarness):
    async def _case_test_cli_mcp_measured_interpolation_parity(self) -> None:
        baseline, candidate = _runs(
            self.root,
            self.island,
            baseline_csv="t,v\n0,0\n1,10\n2,20\n",
            candidate_csv="t,v\n0,0\n0.5,10\n2,40\n",
        )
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
            "--interpolation",
            "linear",
            "--max-gap-s",
            "2",
            "--output",
            "build/measured-comparison/cli-interpolation",
        )
        arguments = {
            "project_id": "controller",
            "baseline": baseline.relative_to(self.root).as_posix(),
            "candidate": candidate.relative_to(self.root).as_posix(),
            "channel": "v",
            "alignment": "elapsed",
            "interpolation": "linear",
            "max_gap_s": 2.0,
            "view_id": "mcp-interpolation",
        }
        async with Client(create_server(self.root, allow_exports=True), mode="legacy") as client:
            mcp = await self.call(
                client, "compare_measured_runs", MeasuredComparisonReport, arguments
            )
        self.receipt_equal(cli, mcp, "output_directory")
        self.assertEqual(cli.interpolation, mcp.interpolation)
        self.assertEqual(
            (Path(cli.output_directory) / "index.html").read_text(encoding="utf-8"),
            (Path(mcp.output_directory) / "index.html").read_text(encoding="utf-8"),
        )


@pytest.mark.parity_lint
def test_cli_mcp_measured_interpolation_parity() -> None:
    run_mcp_parity(
        _MeasuredInterpolationParity,
        "_case_test_cli_mcp_measured_interpolation_parity",
    )
