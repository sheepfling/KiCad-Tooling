"""Capture and revalidate the saved-run evidence used by comparisons."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
from typing import Literal

from .artifact_access import read_regular_bytes
from .contracts import read_model
from .measured_channel_evidence import inspect_measured_source_freshness
from .measured_comparison_html import display_indices, render_measured_comparison
from .measured_comparison_interpolation import (
    INTERPOLATION_PRECISION_DIGITS,
    interpolate_union_grid,
    interpolation_csv_bytes,
    render_difference_svg,
)
from .measured_comparison_models import (
    MeasuredAcceptanceComparison,
    MeasuredComparisonReport,
    MeasuredInterpolationReview,
    MeasuredRunIdentity,
    MeasuredVoltageRunReview,
)
from .measured_series import MAX_SOURCE_BYTES, parse_measured_samples
from .measured_series_models import MeasuredSeriesReport
from .measured_series_receipts import measured_artifact_issues, read_measured_receipt
from .physical_voltage import (
    VoltageInputs,
    evaluate_voltage_inputs,
    load_voltage_inputs,
)
from .physical_voltage_models import PhysicalVoltageReviewReport
from .source_state_models import freeze_path_digest_inventory


@dataclass(frozen=True, slots=True)
class MeasuredRun:
    """One validated saved measurement and its retained original CSV bytes."""

    path: Path
    report: MeasuredSeriesReport
    identity: MeasuredRunIdentity
    source_bytes: bytes
    times: tuple[Decimal, ...]
    values: tuple[Decimal, ...]


def read_measured_comparison_run(
    root: Path, project_id: str, selected: Path, channel: str
) -> MeasuredRun:
    """Admit a successful measured receipt and capture its exact selected channel."""
    receipt = read_measured_receipt(root, project_id, selected)
    path, report, report_sha = receipt.path, receipt.report, receipt.sha256
    if report.status != "PASS":
        raise ValueError("Selected measured receipt did not pass import")
    issues = measured_artifact_issues(path, report)
    if issues:
        raise ValueError("Selected measured receipt has changed artifacts: " + "; ".join(issues))
    matches = [item for item in report.channels if item.column == channel]
    if len(matches) != 1:
        raise ValueError(f"Selected channel is absent or ambiguous: {channel}")
    raw, _ = read_regular_bytes(path.parent / "source.csv", maximum=MAX_SOURCE_BYTES)
    times, groups = parse_measured_samples(
        raw, report.time_column, report.time_unit, report.channels
    )
    if len(times) != report.samples:
        raise ValueError("Measured receipt sample count differs from retained source")
    index = report.channels.index(matches[0])
    source_freshness = inspect_measured_source_freshness(
        root, project_id, report.source, report.source_sha256
    )
    identity = MeasuredRunIdentity(
        receipt=path.relative_to(root).as_posix(),
        receipt_sha256=report_sha,
        source=report.source,
        source_sha256=report.source_sha256,
        source_state=source_freshness.status,
        observed_source_sha256=source_freshness.observed_sha256,
        source_freshness=source_freshness,
        channel=channel,
        unit=matches[0].unit,
        samples=len(times),
        first_time_seconds=str(times[0]),
        last_time_seconds=str(times[-1]),
    )
    return MeasuredRun(path, report, identity, raw, times, groups[index])


def _voltage_run_review(review: PhysicalVoltageReviewReport) -> MeasuredVoltageRunReview:
    return MeasuredVoltageRunReview(
        status=review.status,
        capture_path=review.capture_path,
        capture_sha256=review.capture_sha256,
        capture=review.capture,
        source_current=review.source_current,
        source_freshness=review.source_freshness,
        source_sha256=review.source_sha256,
        samples=review.samples,
        measured_unit=review.measured_unit,
        observed_min=review.observed_min,
        observed_max=review.observed_max,
        violation_count=review.violation_count,
        first_violation=review.first_violation,
        issues=review.issues,
    )


def measured_voltage_acceptance(
    root: Path,
    directory: Path,
    baseline: VoltageInputs,
    candidate: VoltageInputs,
) -> MeasuredAcceptanceComparison:
    """Review two captured runs against their one shared voltage requirement."""
    first = evaluate_voltage_inputs(root, directory, baseline)
    second = evaluate_voltage_inputs(root, directory, candidate)
    if baseline.requirement_source != candidate.requirement_source:
        raise ValueError("Selected shared voltage requirement changed while loading both runs")
    requirement_source = baseline.requirement_source
    requirement_path = requirement_source.path
    if requirement_path is None:
        raise ValueError("Voltage comparison requires one selected project-owned requirement")
    requirement = requirement_source.model
    if requirement is None:
        scope_match = "UNASSESSED"
        conditions_match = "UNASSESSED"
    else:
        scope_match = (
            "MATCH"
            if all(
                capture.kind == requirement.kind == "voltage_envelope"
                and capture.test_id == requirement.test_id
                and capture.channel == requirement.channel
                for capture in (
                    baseline.capture_source.model,
                    candidate.capture_source.model,
                )
            )
            else "MISMATCH"
        )
        conditions_match = (
            "MATCH"
            if dict(baseline.capture_source.model.conditions)
            == dict(candidate.capture_source.model.conditions)
            == dict(requirement.conditions)
            else "MISMATCH"
        )
    statuses = (first.status, second.status)
    status = "PASS" if statuses == ("PASS", "PASS") else "FAIL" if "FAIL" in statuses else "REVIEW"
    return MeasuredAcceptanceComparison(
        status=status,
        requirement_path=requirement_path.relative_to(root).as_posix(),
        requirement_sha256=requirement_source.sha256,
        requirement_state=requirement_source.state,
        requirement=requirement,
        scope_match=scope_match,
        conditions_match=conditions_match,
        baseline=_voltage_run_review(first),
        candidate=_voltage_run_review(second),
    )


@dataclass(frozen=True, slots=True)
class MeasuredComparisonFreshnessEvidence:
    """Captured run, calculation, and optional voltage inputs held through publish."""

    root: Path
    project_id: str
    baseline_path: Path
    candidate_path: Path
    channel: str
    alignment: Literal["absolute", "elapsed"]
    interpolation_policy: Literal["linear"] | None
    max_gap_s: Decimal | None
    baseline: MeasuredRun
    candidate: MeasuredRun
    voltage_inputs: tuple[VoltageInputs, VoltageInputs] | None
    output_directory: Path
    staging_directory: Path

    def verify(self) -> None:
        """Recheck selected inputs and require an exact staged artifact inventory."""
        if (
            read_measured_comparison_run(
                self.root, self.project_id, self.baseline_path, self.channel
            )
            != self.baseline
            or read_measured_comparison_run(
                self.root, self.project_id, self.candidate_path, self.channel
            )
            != self.candidate
        ):
            raise ValueError("Selected measured evidence changed before comparison publication")
        report = read_model(self.staging_directory / "comparison.json", MeasuredComparisonReport)
        before_times = self._aligned_times(self.baseline)
        after_times = self._aligned_times(self.candidate)
        interpolation_result = None
        interpolation_review = None
        difference_svg = ""
        expected_artifacts: dict[str, bytes] = {
            "baseline-source.csv": self.baseline.source_bytes,
            "candidate-source.csv": self.candidate.source_bytes,
        }
        if self.interpolation_policy == "linear" and self.max_gap_s is not None:
            interpolation_result = interpolate_union_grid(
                before_times,
                self.baseline.values,
                after_times,
                self.candidate.values,
                self.max_gap_s,
            )
            csv_content = interpolation_csv_bytes(interpolation_result.points)
            csv_hash = hashlib.sha256(csv_content).hexdigest()
            expected_artifacts["aligned-difference.csv"] = csv_content
            difference_svg, plot_status, display_points = render_difference_svg(
                interpolation_result.points,
                min(before_times[0], after_times[0]),
                self.baseline.identity.unit,
            )
            interpolation_review = MeasuredInterpolationReview(
                method="linear",
                status=interpolation_result.status,
                plot_status=plot_status,
                max_gap_seconds=self.max_gap_s,
                precision_digits=INTERPOLATION_PRECISION_DIGITS,
                overlap_start_seconds=interpolation_result.overlap_start_s,
                overlap_stop_seconds=interpolation_result.overlap_stop_s,
                grid_points=len(interpolation_result.points),
                exact_points=interpolation_result.exact_points,
                interpolated_points=interpolation_result.interpolated_points,
                gap_excluded_points=interpolation_result.gap_excluded_points,
                display_points=display_points,
                csv_path="aligned-difference.csv",
                csv_sha256=csv_hash,
            )
        elif self.interpolation_policy is not None or self.max_gap_s is not None:
            raise ValueError("Captured interpolation policy and maximum gap do not agree")

        expected_acceptance = None
        if self.voltage_inputs is not None:
            baseline_voltage, candidate_voltage = self.voltage_inputs
            for receipt, inputs in (
                (self.baseline_path, baseline_voltage),
                (self.candidate_path, candidate_voltage),
            ):
                current = load_voltage_inputs(
                    self.root,
                    self.project_id,
                    receipt,
                    inputs.capture_source.path,
                    inputs.requirement_source.path,
                )
                if current != inputs:
                    raise ValueError("Voltage evidence changed before comparison publication")
            expected_acceptance = measured_voltage_acceptance(
                self.root, self.output_directory, baseline_voltage, candidate_voltage
            )
            for name, inputs in (
                ("baseline-capture.json", baseline_voltage),
                ("candidate-capture.json", candidate_voltage),
            ):
                content = inputs.capture_source.content
                if hashlib.sha256(content).hexdigest() != inputs.capture_source.sha256:
                    raise ValueError(
                        f"Selected voltage evidence changed before publication: {name}"
                    )
                expected_artifacts[name] = content
            requirement_source = baseline_voltage.requirement_source
            if requirement_source.sha256 is not None:
                if requirement_source.content is None:
                    raise ValueError("Selected voltage requirement is unavailable")
                content = requirement_source.content
                if hashlib.sha256(content).hexdigest() != requirement_source.sha256:
                    raise ValueError("Selected voltage requirement changed before publication")
                expected_artifacts["requirement.json"] = content

        expected_source_status = (
            "CURRENT"
            if self.baseline.identity.source_state
            == self.candidate.identity.source_state
            == "CURRENT"
            else "HISTORICAL"
        )
        expected_report = MeasuredComparisonReport(
            project_id=self.project_id,
            alignment=self.alignment,
            channel=self.channel,
            unit=self.baseline.identity.unit,
            baseline=self.baseline.identity,
            candidate=self.candidate.identity,
            source_status=expected_source_status,
            overlap=(
                "OVERLAP"
                if max(before_times[0], after_times[0]) < min(before_times[-1], after_times[-1])
                else "DISJOINT"
            ),
            display_points_baseline=len(display_indices(self.baseline.values)),
            display_points_candidate=len(display_indices(self.candidate.values)),
            output_directory=str(self.output_directory),
            artifacts_sha256={
                name: hashlib.sha256(content).hexdigest()
                for name, content in expected_artifacts.items()
            },
            acceptance=expected_acceptance,
            interpolation=interpolation_review,
        )
        expected_artifacts["index.html"] = render_measured_comparison(
            expected_report,
            before_times,
            self.baseline.values,
            display_indices(self.baseline.values),
            after_times,
            self.candidate.values,
            display_indices(self.candidate.values),
            difference_svg=difference_svg,
        ).encode("utf-8")
        expected_report = expected_report.model_copy(
            update={
                "artifacts_sha256": freeze_path_digest_inventory(
                    {
                        name: hashlib.sha256(content).hexdigest()
                        for name, content in expected_artifacts.items()
                    }
                )
            }
        )
        expected_names = set(expected_artifacts)
        if report != expected_report:
            raise ValueError("Staged comparison report no longer matches its captured inputs")
        if set(report.artifacts_sha256) != expected_names:
            raise ValueError("Staged comparison artifact inventory does not match its report")
        if {path.name for path in self.staging_directory.iterdir()} != expected_names | {
            "comparison.json"
        }:
            raise ValueError("Staged comparison contains missing or unreported files")
        for name, expected_content in expected_artifacts.items():
            relative = Path(name)
            if relative.is_absolute() or len(relative.parts) != 1 or relative.name != name:
                raise ValueError("Staged comparison report contains an invalid artifact path")
            actual = read_regular_bytes(self.staging_directory / relative).content
            if actual != expected_content:
                raise ValueError(f"Staged comparison artifact changed: {name}")

    def _aligned_times(self, run: MeasuredRun) -> tuple[Decimal, ...]:
        if self.alignment == "elapsed":
            return tuple(value - run.times[0] for value in run.times)
        return run.times
