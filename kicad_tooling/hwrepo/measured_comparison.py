"""Compare two saved measured traces with explicit time alignment and units."""

from __future__ import annotations

from decimal import Decimal, localcontext
from pathlib import Path
from typing import Literal
from uuid import uuid4

from .contracts import write_model
from .evidence import digest
from .measured_comparison_evidence import (
    MeasuredComparisonFreshnessEvidence,
    measured_voltage_acceptance,
    read_measured_comparison_run,
)
from .measured_comparison_html import display_indices, render_measured_comparison
from .measured_comparison_interpolation import (
    INTERPOLATION_PRECISION_DIGITS,
    InterpolationResult,
    interpolate_union_grid,
    render_difference_svg,
    write_interpolation_csv,
)
from .measured_comparison_models import (
    MeasuredComparisonReport,
    MeasuredInterpolationReview,
)
from .physical_voltage import VoltageInputs, load_voltage_inputs
from .source_bound_receipt_publication import (
    StagedReceiptDirectory,
    staged_source_bound_receipt_from_factory,
)
from .source_state_models import freeze_path_digest_inventory


def compare_measured_series(
    root: Path,
    project_id: str,
    baseline: Path,
    candidate: Path,
    channel: str,
    alignment: Literal["absolute", "elapsed"],
    output: Path | None = None,
    *,
    baseline_capture: Path | None = None,
    candidate_capture: Path | None = None,
    requirement: Path | None = None,
    interpolation: Literal["linear"] | None = None,
    max_gap_s: Decimal | None = None,
) -> MeasuredComparisonReport:
    """Overlay saved traces with optional descriptive interpolation and exact-sample checks."""
    if alignment not in {"absolute", "elapsed"}:
        raise ValueError("Select absolute or elapsed time alignment")
    if interpolation not in {None, "linear"}:
        raise ValueError("Select the supported linear interpolation policy")
    if (interpolation is None) != (max_gap_s is None):
        raise ValueError("Linear interpolation and its maximum gap must be selected together")
    if max_gap_s is not None and (not max_gap_s.is_finite() or max_gap_s <= 0):
        raise ValueError("Maximum interpolation gap must be a positive finite duration")
    if max_gap_s is not None:
        with localcontext() as context:
            context.prec = 600
            max_gap_s = max_gap_s.normalize(context)
    acceptance_paths = (baseline_capture, candidate_capture, requirement)
    if any(path is not None for path in acceptance_paths) and not all(
        path is not None for path in acceptance_paths
    ):
        raise ValueError(
            "Baseline capture, candidate capture, and shared requirement must be selected together"
        )
    root = root.resolve()
    first = read_measured_comparison_run(root, project_id, baseline, channel)
    second = read_measured_comparison_run(root, project_id, candidate, channel)
    if first.path == second.path:
        raise ValueError("Select two distinct measured receipts")
    if first.identity.unit != second.identity.unit:
        raise ValueError("Selected channels have different units")
    voltage_inputs: tuple[VoltageInputs, VoltageInputs] | None = None
    if baseline_capture is not None and candidate_capture is not None and requirement is not None:
        baseline_voltage = load_voltage_inputs(
            root, project_id, baseline, baseline_capture, requirement
        )
        candidate_voltage = load_voltage_inputs(
            root, project_id, candidate, candidate_capture, requirement
        )
        if (
            baseline_voltage.capture_source.model.channel != channel
            or candidate_voltage.capture_source.model.channel != channel
        ):
            raise ValueError("Both voltage capture contexts must select the compared channel")
        voltage_inputs = (baseline_voltage, candidate_voltage)
    before_times = (
        tuple(value - first.times[0] for value in first.times)
        if alignment == "elapsed"
        else first.times
    )
    after_times = (
        tuple(value - second.times[0] for value in second.times)
        if alignment == "elapsed"
        else second.times
    )
    interpolation_result: InterpolationResult | None = None
    if interpolation == "linear" and max_gap_s is not None:
        interpolation_result = interpolate_union_grid(
            before_times, first.values, after_times, second.values, max_gap_s
        )
    overlap = (
        "OVERLAP"
        if max(before_times[0], after_times[0]) < min(before_times[-1], after_times[-1])
        else "DISJOINT"
    )
    before_indices = display_indices(first.values)
    after_indices = display_indices(second.values)
    if (
        read_measured_comparison_run(root, project_id, baseline, channel) != first
        or read_measured_comparison_run(root, project_id, candidate, channel) != second
    ):
        raise ValueError("Selected measured evidence changed during comparison")

    target = output or Path("build/measured-comparison") / f"{project_id}-{uuid4().hex[:12]}"

    def freshness_evidence(
        publication: StagedReceiptDirectory,
    ) -> MeasuredComparisonFreshnessEvidence:
        return MeasuredComparisonFreshnessEvidence(
            root=root,
            project_id=project_id,
            baseline_path=baseline,
            candidate_path=candidate,
            channel=channel,
            alignment=alignment,
            interpolation_policy=interpolation,
            max_gap_s=max_gap_s,
            baseline=first,
            candidate=second,
            voltage_inputs=voltage_inputs,
            output_directory=publication.output_directory,
            staging_directory=publication.staging_directory,
        )

    with staged_source_bound_receipt_from_factory(root, project_id, target, freshness_evidence) as (
        publication,
        _evidence,
    ):
        directory = publication.staging_directory
        (directory / "baseline-source.csv").write_bytes(first.source_bytes)
        (directory / "candidate-source.csv").write_bytes(second.source_bytes)
        artifacts = {
            "baseline-source.csv": digest(directory / "baseline-source.csv"),
            "candidate-source.csv": digest(directory / "candidate-source.csv"),
        }
        difference_svg = ""
        interpolation_review = None
        if interpolation_result is not None and max_gap_s is not None:
            csv_path = directory / "aligned-difference.csv"
            write_interpolation_csv(csv_path, interpolation_result.points)
            csv_hash = digest(csv_path)
            artifacts["aligned-difference.csv"] = csv_hash
            difference_svg, plot_status, display_points = render_difference_svg(
                interpolation_result.points,
                min(before_times[0], after_times[0]),
                first.identity.unit,
            )
            interpolation_review = MeasuredInterpolationReview(
                method="linear",
                status=interpolation_result.status,
                plot_status=plot_status,
                max_gap_seconds=max_gap_s,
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
        acceptance = None
        if voltage_inputs is not None:
            before, after = voltage_inputs
            if (
                load_voltage_inputs(
                    root,
                    project_id,
                    before.measured_path,
                    before.capture_source.path,
                    before.requirement_source.path,
                )
                != before
                or load_voltage_inputs(
                    root,
                    project_id,
                    after.measured_path,
                    after.capture_source.path,
                    after.requirement_source.path,
                )
                != after
            ):
                raise ValueError("Voltage context or requirement changed during comparison")
            acceptance = measured_voltage_acceptance(
                root, publication.output_directory, before, after
            )
            for name, content, expected in (
                (
                    "baseline-capture.json",
                    before.capture_source.content,
                    before.capture_source.sha256,
                ),
                (
                    "candidate-capture.json",
                    after.capture_source.content,
                    after.capture_source.sha256,
                ),
                (
                    "requirement.json",
                    before.requirement_source.content,
                    before.requirement_source.sha256,
                ),
            ):
                if expected is None:
                    continue
                if content is None:
                    raise ValueError(f"Selected voltage evidence is unavailable: {name}")
                (directory / name).write_bytes(content)
                observed = digest(directory / name)
                if observed != expected:
                    raise ValueError(f"Selected voltage evidence changed during copy: {name}")
                artifacts[name] = observed
        report = MeasuredComparisonReport(
            project_id=project_id,
            alignment=alignment,
            channel=channel,
            unit=first.identity.unit,
            baseline=first.identity,
            candidate=second.identity,
            source_status="CURRENT"
            if first.identity.source_state == second.identity.source_state == "CURRENT"
            else "HISTORICAL",
            overlap=overlap,
            display_points_baseline=len(before_indices),
            display_points_candidate=len(after_indices),
            output_directory=str(publication.output_directory),
            artifacts_sha256=artifacts,
            acceptance=acceptance,
            interpolation=interpolation_review,
        )
        (directory / "index.html").write_text(
            render_measured_comparison(
                report,
                before_times,
                first.values,
                before_indices,
                after_times,
                second.values,
                after_indices,
                difference_svg=difference_svg,
            ),
            encoding="utf-8",
        )
        report = report.model_copy(
            update={
                "artifacts_sha256": freeze_path_digest_inventory(
                    {**artifacts, "index.html": digest(directory / "index.html")}
                )
            }
        )
        write_model(directory / "comparison.json", report)
    return report
