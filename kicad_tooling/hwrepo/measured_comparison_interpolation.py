"""Explicit bounded interpolation for descriptive measured-run differences."""

from __future__ import annotations

import csv
import io
import json
import math
from bisect import bisect_left
from dataclasses import dataclass
from decimal import Decimal, localcontext
from html import escape
from itertools import pairwise
from pathlib import Path
from typing import Literal

MAX_GRID_POINTS = 200_000
MAX_PLOT_POINTS = 4_000
INTERPOLATION_PRECISION_DIGITS = 50


@dataclass(frozen=True, slots=True)
class InterpolationPoint:
    """One point on the union of two runs' original sample grids."""

    time_s: Decimal
    baseline: Decimal | None
    baseline_method: Literal["EXACT", "LINEAR", "GAP"]
    candidate: Decimal | None
    candidate_method: Literal["EXACT", "LINEAR", "GAP"]
    difference: Decimal | None


@dataclass(frozen=True, slots=True)
class InterpolationResult:
    """Full precision difference samples and their coverage counts."""

    status: Literal["READY", "NO_OVERLAP", "NO_COMPARABLE_POINTS"]
    overlap_start_s: Decimal | None
    overlap_stop_s: Decimal | None
    points: tuple[InterpolationPoint, ...]
    exact_points: int
    interpolated_points: int
    gap_excluded_points: int


def _validate_run(times: tuple[Decimal, ...], values: tuple[Decimal, ...]) -> None:
    if len(times) < 2 or len(times) != len(values):
        raise ValueError("Interpolation needs matching runs with at least two samples")
    if any(not item.is_finite() for item in (*times, *values)):
        raise ValueError("Interpolation inputs must be finite")
    if any(right <= left for left, right in pairwise(times)):
        raise ValueError("Interpolation times must be strictly increasing")


def _value_at(
    times: tuple[Decimal, ...],
    values: tuple[Decimal, ...],
    time_s: Decimal,
    max_gap_s: Decimal,
) -> tuple[Decimal | None, Literal["EXACT", "LINEAR", "GAP"]]:
    index = bisect_left(times, time_s)
    if index < len(times) and times[index] == time_s:
        return values[index], "EXACT"
    if index == 0 or index == len(times):
        return None, "GAP"
    left_time, right_time = times[index - 1], times[index]
    with localcontext() as context:
        context.prec = 600
        gap = right_time - left_time
        if gap > max_gap_s:
            return None, "GAP"
        scaled_delta = (values[index] - values[index - 1]) * (time_s - left_time)
    with localcontext() as context:
        context.prec = INTERPOLATION_PRECISION_DIGITS
        return values[index - 1] + scaled_delta / gap, "LINEAR"


def _derived_text(value: Decimal) -> str:
    with localcontext() as context:
        context.prec = 600
        return str(value.normalize(context))


def interpolate_union_grid(
    baseline_times: tuple[Decimal, ...],
    baseline_values: tuple[Decimal, ...],
    candidate_times: tuple[Decimal, ...],
    candidate_values: tuple[Decimal, ...],
    max_gap_s: Decimal,
) -> InterpolationResult:
    """Compare on the original-grid union inside the common interval, without extrapolation."""
    if not max_gap_s.is_finite() or max_gap_s <= 0:
        raise ValueError("Maximum interpolation gap must be a positive finite duration")
    _validate_run(baseline_times, baseline_values)
    _validate_run(candidate_times, candidate_values)
    overlap_start = max(baseline_times[0], candidate_times[0])
    overlap_stop = min(baseline_times[-1], candidate_times[-1])
    if overlap_start >= overlap_stop:
        return InterpolationResult("NO_OVERLAP", None, None, (), 0, 0, 0)
    grid = sorted(
        {
            time_s
            for time_s in (*baseline_times, *candidate_times)
            if overlap_start <= time_s <= overlap_stop
        }
    )
    if len(grid) > MAX_GRID_POINTS:
        raise ValueError(f"Interpolation union grid exceeds {MAX_GRID_POINTS} points")
    points: list[InterpolationPoint] = []
    exact_points = interpolated_points = gap_excluded_points = 0
    for time_s in grid:
        baseline, baseline_method = _value_at(baseline_times, baseline_values, time_s, max_gap_s)
        candidate, candidate_method = _value_at(
            candidate_times, candidate_values, time_s, max_gap_s
        )
        difference = None
        if baseline is None or candidate is None:
            gap_excluded_points += 1
        else:
            with localcontext() as context:
                context.prec = 600
                difference = candidate - baseline
            if baseline_method == candidate_method == "EXACT":
                exact_points += 1
            else:
                interpolated_points += 1
        points.append(
            InterpolationPoint(
                time_s=time_s,
                baseline=baseline,
                baseline_method=baseline_method,
                candidate=candidate,
                candidate_method=candidate_method,
                difference=difference,
            )
        )
    status = "READY" if exact_points + interpolated_points else "NO_COMPARABLE_POINTS"
    return InterpolationResult(
        status,
        overlap_start,
        overlap_stop,
        tuple(points),
        exact_points,
        interpolated_points,
        gap_excluded_points,
    )


def interpolation_csv_bytes(points: tuple[InterpolationPoint, ...]) -> bytes:
    """Serialize each common-grid point, including rows excluded by the maximum gap."""
    stream = io.StringIO(newline="")
    writer = csv.writer(stream)
    writer.writerow(
        (
            "comparison_time_s",
            "baseline_value",
            "baseline_method",
            "candidate_value",
            "candidate_method",
            "candidate_minus_baseline",
            "status",
        )
    )
    for point in points:
        writer.writerow(
            (
                str(point.time_s),
                ""
                if point.baseline is None
                else str(point.baseline)
                if point.baseline_method == "EXACT"
                else _derived_text(point.baseline),
                point.baseline_method,
                ""
                if point.candidate is None
                else str(point.candidate)
                if point.candidate_method == "EXACT"
                else _derived_text(point.candidate),
                point.candidate_method,
                "" if point.difference is None else _derived_text(point.difference),
                "COMPARABLE" if point.difference is not None else "MAX_GAP_EXCEEDED",
            )
        )
    return stream.getvalue().encode("utf-8")


def write_interpolation_csv(path: Path, points: tuple[InterpolationPoint, ...]) -> None:
    """Retain the canonical common-grid CSV bytes."""
    path.write_bytes(interpolation_csv_bytes(points))


def _display_segment(
    segment: tuple[tuple[float, float], ...], limit: int
) -> tuple[tuple[float, float], ...]:
    if len(segment) <= limit:
        return segment
    if limit < 4:
        return (segment[0], segment[-1])
    buckets = max(1, (limit - 2) // 2)
    step = math.ceil((len(segment) - 2) / buckets)
    selected = {0, len(segment) - 1}
    for start in range(1, len(segment) - 1, step):
        stop = min(start + step, len(segment) - 1)
        selected.add(min(range(start, stop), key=lambda index: segment[index][1]))
        selected.add(max(range(start, stop), key=lambda index: segment[index][1]))
    return tuple(segment[index] for index in sorted(selected))


def render_difference_svg(
    points: tuple[InterpolationPoint, ...], origin_s: Decimal, unit: str
) -> tuple[str, Literal["READY", "NO_COMPARABLE_POINTS", "TOO_FRAGMENTED"], int]:
    """Draw candidate-minus-baseline with breaks at every excluded gap."""
    segments: list[tuple[tuple[float, float], ...]] = []
    current: list[tuple[float, float]] = []
    for point in points:
        if point.difference is None:
            if current:
                segments.append(tuple(current))
                current = []
            continue
        with localcontext() as context:
            context.prec = 600
            x_value = float(point.time_s - origin_s)
        y_value = float(point.difference)
        if not math.isfinite(x_value) or not math.isfinite(y_value):
            raise ValueError("Interpolated differences exceed finite display coordinates")
        current.append((x_value, y_value))
    if current:
        segments.append(tuple(current))
    if not segments:
        return "", "NO_COMPARABLE_POINTS", 0
    if len(segments) * 2 > MAX_PLOT_POINTS:
        return "", "TOO_FRAGMENTED", 0
    per_segment = max(2, MAX_PLOT_POINTS // len(segments))
    displayed = tuple(_display_segment(segment, per_segment) for segment in segments)
    flattened = tuple(point for segment in displayed for point in segment)
    if any(right[0] <= left[0] for segment in displayed for left, right in pairwise(segment)):
        raise ValueError("Interpolated display times are not strictly representable")
    x_values = [item[0] for item in flattened]
    y_values = [item[1] for item in flattened]
    x_min, x_max = min(x_values), max(x_values)
    if x_max == x_min:
        padding = max(abs(x_min) * 0.05, 0.5)
        x_min, x_max = x_min - padding, x_max + padding
    y_min, y_max = min(0.0, min(y_values)), max(0.0, max(y_values))
    if y_max == y_min:
        padding = max(abs(y_min) * 0.05, 1.0)
        y_min, y_max = y_min - padding, y_max + padding
    if not math.isfinite(x_max - x_min) or not math.isfinite(y_max - y_min):
        raise ValueError("Interpolated difference range exceeds finite display coordinates")
    padding = (y_max - y_min) * 0.06
    y_min, y_max = y_min - padding, y_max + padding
    left, right, top, bottom, width, height = 72.0, 20.0, 20.0, 48.0, 1000.0, 360.0

    def project(point: tuple[float, float]) -> tuple[float, float]:
        return (
            left + (point[0] - x_min) / (x_max - x_min) * (width - left - right),
            height - bottom - (point[1] - y_min) / (y_max - y_min) * (height - top - bottom),
        )

    paths: list[str] = []
    circles: list[str] = []
    for segment in displayed:
        projected = tuple(project(point) for point in segment)
        if len(projected) == 1:
            x_point, y_point = projected[0]
            circles.append(f'<circle cx="{x_point:.2f}" cy="{y_point:.2f}" r="3"/>')
        else:
            path = " ".join(
                f"{'M' if index == 0 else 'L'} {x_point:.2f} {y_point:.2f}"
                for index, (x_point, y_point) in enumerate(projected)
            )
            paths.append(f'<path d="{path}"/>')
    x_grid = "".join(
        f'<line x1="{left + fraction * (width - left - right):.1f}" y1="{top}" '
        f'x2="{left + fraction * (width - left - right):.1f}" y2="{height - bottom}"/>'
        f'<text x="{left + fraction * (width - left - right):.1f}" y="{height - 15}" '
        f'text-anchor="middle">{x_min + fraction * (x_max - x_min):.6g}</text>'
        for fraction in (0, 0.25, 0.5, 0.75, 1)
    )
    y_grid = "".join(
        f'<line x1="{left}" y1="{height - bottom - fraction * (height - top - bottom):.1f}" '
        f'x2="{width - right}" y2="{height - bottom - fraction * (height - top - bottom):.1f}"/>'
        f'<text x="{left - 8}" y="{height - bottom - fraction * (height - top - bottom) + 4:.1f}" '
        f'text-anchor="end">{y_min + fraction * (y_max - y_min):.6g}</text>'
        for fraction in (0, 0.25, 0.5, 0.75, 1)
    )
    zero_y = height - bottom - (0.0 - y_min) / (y_max - y_min) * (height - top - bottom)
    points_json = escape(json.dumps(flattened, separators=(",", ":")), quote=True)
    svg = f"""<svg viewBox="0 0 {width:.0f} {height:.0f}" role="img"
id="difference-chart" tabindex="0" aria-describedby="difference-hover"
data-points="{points_json}" data-x-min="{x_min:.17g}" data-x-max="{x_max:.17g}"
data-y-min="{y_min:.17g}" data-y-max="{y_max:.17g}"
data-plot-left="{left:.0f}" data-plot-right="{width - right:.0f}"
data-plot-top="{top:.0f}" data-plot-bottom="{height - bottom:.0f}"
aria-label="Interpolated candidate minus baseline measurement difference">
<style>line{{stroke:#d8e1e8}}text{{font:12px system-ui;fill:#52677a}}path{{fill:none;stroke:#6b46a1;
stroke-width:2;vector-effect:non-scaling-stroke}}circle{{fill:#6b46a1}}
.difference-cursor{{stroke:#6b46a1;stroke-dasharray:4 3;pointer-events:none}}
.difference-marker{{fill:#fff;stroke:#6b46a1;stroke-width:2;pointer-events:none}}</style>
<g>{x_grid}{y_grid}<line x1="{left}" x2="{width - right}" y1="{zero_y:.2f}" y2="{zero_y:.2f}"
stroke="#203044" stroke-dasharray="5 4"/></g>{"".join(paths)}{"".join(circles)}
<rect x="{left}" y="{top}" width="{width - left - right}" height="{height - top - bottom}"
fill="transparent" pointer-events="all"/>
<line id="difference-cursor" class="difference-cursor" x1="{left}" x2="{left}"
y1="{top}" y2="{height - bottom}" visibility="hidden"/>
<circle id="difference-marker" class="difference-marker" cx="{left}" cy="{top}" r="5"
visibility="hidden"/>
<text x="500" y="{height - 2}" text-anchor="middle">Aligned time (s)</text>
<text x="17" y="180" transform="rotate(-90 17 180)" text-anchor="middle">Candidate − baseline ({escape(unit)})</text>
</svg>"""
    return svg, "READY", len(flattened)
