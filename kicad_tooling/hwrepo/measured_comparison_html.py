"""Bounded offline overlay for two explicitly aligned measured traces."""

from __future__ import annotations

import json
import math
from decimal import Decimal
from html import escape

from .measured_comparison_models import MeasuredComparisonReport, MeasuredVoltageRunReview

MAX_DISPLAY_POINTS = 4002


def display_indices(values: tuple[Decimal, ...]) -> tuple[int, ...]:
    """Retain endpoints and ordered extrema from bounded buckets for display."""
    if len(values) <= MAX_DISPLAY_POINTS:
        return tuple(range(len(values)))
    interior = len(values) - 2
    buckets = (MAX_DISPLAY_POINTS - 2) // 2
    step = math.ceil(interior / buckets)
    selected = {0, len(values) - 1}
    for start in range(1, len(values) - 1, step):
        stop = min(start + step, len(values) - 1)
        selected.add(min(range(start, stop), key=values.__getitem__))
        selected.add(max(range(start, stop), key=values.__getitem__))
    return tuple(sorted(selected))


def _plot_points(
    times: tuple[Decimal, ...],
    values: tuple[Decimal, ...],
    indices: tuple[int, ...],
    origin: Decimal,
) -> tuple[tuple[float, float], ...]:
    points = tuple((float(times[index] - origin), float(values[index])) for index in indices)
    if any(not math.isfinite(x) or not math.isfinite(y) for x, y in points):
        raise ValueError("Selected data exceeds finite display coordinates")
    if any(points[index][0] <= points[index - 1][0] for index in range(1, len(points))):
        raise ValueError("Selected time spacing cannot be represented in the display")
    return points


def _applicable_voltage_limit(report: MeasuredComparisonReport):
    acceptance = report.acceptance
    if (
        acceptance is None
        or acceptance.scope_match != "MATCH"
        or acceptance.conditions_match != "MATCH"
        or acceptance.requirement is None
        or acceptance.requirement.limit is None
        or acceptance.baseline.status not in {"PASS", "FAIL"}
        or acceptance.candidate.status not in {"PASS", "FAIL"}
    ):
        return None
    return acceptance.requirement.limit


def _voltage_acceptance_section(report: MeasuredComparisonReport) -> str:
    acceptance = report.acceptance
    if acceptance is None:
        return ""
    requirement = acceptance.requirement
    limit = _applicable_voltage_limit(report)
    keys = sorted(
        set(acceptance.baseline.capture.conditions)
        | set(acceptance.candidate.capture.conditions)
        | (set(requirement.conditions) if requirement is not None else set())
    )
    condition_rows = (
        "".join(
            "<tr>"
            f"<th>{escape(key)}</th>"
            f"<td>{escape(acceptance.baseline.capture.conditions.get(key, '—'))}</td>"
            f"<td>{escape(acceptance.candidate.capture.conditions.get(key, '—'))}</td>"
            f"<td>{escape(requirement.conditions.get(key, '—') if requirement else '—')}</td>"
            "</tr>"
            for key in keys
        )
        or '<tr><td colspan="4">No condition values are available.</td></tr>'
    )
    runs = (
        ("Baseline", acceptance.baseline),
        ("Candidate", acceptance.candidate),
    )

    def source_freshness_summary(review: MeasuredVoltageRunReview) -> str:
        freshness = review.source_freshness
        if freshness is None:
            return escape(review.source_freshness_label)
        reason = "" if freshness.reason is None else f" · {escape(freshness.reason.value)}"
        return f"{escape(freshness.status.value)}{reason}"

    run_rows = "".join(
        "<tr>"
        f"<th>{label}</th><td>{review.status}</td>"
        f"<td>{source_freshness_summary(review)}</td>"
        f"<td>{escape(str(review.observed_min) if review.observed_min is not None else 'unavailable')}"
        " to "
        f"{escape(str(review.observed_max) if review.observed_max is not None else 'unavailable')}"
        f" {escape(review.measured_unit or '')}</td><td>{review.violation_count}</td>"
        f"<td>{escape(review.capture.captured_at)} · {escape(review.capture.instrument)} · "
        f"{escape(review.capture.recorded_origin)}</td></tr>"
        for label, review in runs
    )
    issue_rows = "".join(
        f"<li><strong>{label}:</strong> "
        + ("; ".join(escape(issue) for issue in review.issues) or "No issues reported.")
        + "</li>"
        for label, review in runs
    )
    limit_text = (
        f"{escape(str(limit.minimum_v)) if limit.minimum_v is not None else 'none'} to "
        f"{escape(str(limit.maximum_v)) if limit.maximum_v is not None else 'none'} V"
        if limit is not None
        else "No applicable limit guide; review scope, condition, unit, and source status."
    )
    capture_links = (
        '<a href="baseline-capture.json">Baseline capture</a> · '
        '<a href="candidate-capture.json">Candidate capture</a>'
    )
    requirement_link = (
        ' · <a href="requirement.json">Shared requirement</a>'
        if acceptance.requirement_sha256 is not None
        else " · Shared requirement file is absent."
    )
    return f"""<section><h2>Authored voltage acceptance</h2>
<p><strong>{acceptance.status}</strong> · requirement {acceptance.requirement_state} ·
scope {acceptance.scope_match.lower()} · conditions {acceptance.conditions_match.lower()}.</p>
<p>Envelope: <strong>{limit_text}</strong>. Exact retained samples are checked independently
for each run; equality at a bound passes. The optional interpolated difference does not change
these per-run results.</p>
<p>{capture_links}{requirement_link}</p>
<p>Requirement basis: {escape(requirement.basis) if requirement else "unavailable"}.</p>
<div class="scroll"><table><thead><tr><th>Run</th><th>Status</th><th>Source freshness</th>
<th>Observed range</th><th>Out-of-limit samples</th><th>Capture</th></tr></thead><tbody>{run_rows}</tbody></table></div>
<div class="scroll"><table><thead><tr><th>Condition</th><th>Baseline</th><th>Candidate</th>
<th>Requirement</th></tr></thead><tbody>{condition_rows}</tbody></table></div>
<ul>{issue_rows}</ul></section>"""


def render_measured_comparison(
    report: MeasuredComparisonReport,
    before_times: tuple[Decimal, ...],
    before_values: tuple[Decimal, ...],
    before_indices: tuple[int, ...],
    after_times: tuple[Decimal, ...],
    after_values: tuple[Decimal, ...],
    after_indices: tuple[int, ...],
    *,
    difference_svg: str = "",
) -> str:
    origin = min(before_times[0], after_times[0])
    first = _plot_points(before_times, before_values, before_indices, origin)
    second = _plot_points(after_times, after_values, after_indices, origin)
    all_points = (*first, *second)
    x_min = min(x for x, _ in all_points)
    x_max = max(x for x, _ in all_points)
    limit = _applicable_voltage_limit(report)
    y_values = [y for _, y in all_points]
    if limit is not None:
        y_values.extend(
            float(value) for value in (limit.minimum_v, limit.maximum_v) if value is not None
        )
    if any(not math.isfinite(value) for value in y_values):
        raise ValueError("Selected measurement limits exceed the display range")
    y_min = min(y_values)
    y_max = max(y_values)
    if x_max <= x_min or not math.isfinite(x_max - x_min):
        raise ValueError("Selected traces have no displayable time span")
    if y_max == y_min:
        margin = max(abs(y_min) * 0.05, 1.0)
        y_min -= margin
        y_max += margin
    if not math.isfinite(y_max - y_min):
        raise ValueError("Selected values exceed the display range")
    width, height = 1000.0, 400.0
    left, right, top, bottom = 72.0, 20.0, 22.0, 60.0

    def project(points: tuple[tuple[float, float], ...]) -> str:
        return " ".join(
            f"{'M' if index == 0 else 'L'}"
            f"{left + (x - x_min) / (x_max - x_min) * (width - left - right):.3f},"
            f"{height - bottom - (y - y_min) / (y_max - y_min) * (height - top - bottom):.3f}"
            for index, (x, y) in enumerate(points)
        )

    baseline = project(first)
    candidate = project(second)
    x_grid = "".join(
        f'<line x1="{left + fraction * (width - left - right):.1f}" y1="{top}" '
        f'x2="{left + fraction * (width - left - right):.1f}" y2="{height - bottom}"/>'
        f'<text x="{left + fraction * (width - left - right):.1f}" y="{height - 31}" '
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
    limit_marks = ""
    if limit is not None:
        limit_marks = "".join(
            f'<line class="authored-limit" data-limit-kind="{kind}" '
            f'data-limit-value="{escape(str(value), quote=True)}" '
            f'x1="{left}" x2="{width - right}" y1="{position:.2f}" y2="{position:.2f}" '
            'stroke="#9c482f" stroke-width="1.5" stroke-dasharray="7 5"/>'
            f'<text x="{left + 5}" y="{position - 5:.2f}" fill="#873a2b" font-size="12">'
            f"Authored {kind}: {escape(str(value))} V</text>"
            for kind, value in (("minimum", limit.minimum_v), ("maximum", limit.maximum_v))
            if value is not None
            for position in (
                height
                - bottom
                - (float(value) - y_min) / (y_max - y_min) * (height - top - bottom),
            )
        )
    # Only finite numeric pairs enter the script. Keep source labels in escaped HTML.
    points_json = json.dumps({"baseline": first, "candidate": second}, separators=(",", ":"))
    axis = "Elapsed time (s)" if report.alignment == "elapsed" else "Absolute time (s)"
    interpolation = report.interpolation
    if interpolation is None:
        interpolation_summary = (
            "The overlay uses retained samples only; no cross-run interpolation was selected."
        )
        interpolation_section = ""
    else:
        interpolation_summary = (
            "The overlay uses each run's retained samples. The optional difference layer uses "
            f"{interpolation.method} interpolation only inside the common time interval and only "
            f"across adjacent-sample gaps no larger than {interpolation.max_gap_seconds} s. "
            "It does not extrapolate or affect exact-sample acceptance."
        )
        if interpolation.plot_status == "TOO_FRAGMENTED":
            plot = (
                "<p>Too many separate gap-bounded segments to draw clearly; use the full CSV.</p>"
            )
        elif interpolation.status == "NO_OVERLAP":
            plot = "<p>The selected runs have no shared time interval; no values were extrapolated.</p>"
        elif interpolation.status == "NO_COMPARABLE_POINTS":
            plot = "<p>No points met the selected maximum-gap policy; no difference curve is shown.</p>"
        else:
            plot = difference_svg
        difference_readout = (
            '<p id="difference-hover" aria-live="polite">Move over or focus the difference '
            "plot to inspect its nearest displayed comparable point. Use the left and right "
            "arrow keys to step through displayed points.</p>"
            if interpolation.plot_status == "READY"
            else ""
        )
        interpolation_section = f"""<section><h2>Descriptive interpolated difference</h2>
<p>Candidate minus baseline · method {interpolation.method} · maximum adjacent gap
{escape(str(interpolation.max_gap_seconds))} s · {interpolation.status.lower()}.</p>
<p>{interpolation.exact_points} exact grid points; {interpolation.interpolated_points} points
use at least one interpolated value; {interpolation.gap_excluded_points} grid points are excluded
because a required bracket exceeds the maximum gap. The common-grid CSV retains every point and
labels exact, interpolated, and excluded values. Derived values use
{interpolation.precision_digits}-digit decimal precision; original samples remain unchanged.</p>
{plot}{difference_readout}<p><a href="{escape(interpolation.csv_path, quote=True)}">Full aligned difference CSV</a>
· SHA-256 <code>{interpolation.csv_sha256}</code></p></section>"""
    return f"""<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Measured run comparison</title><style>
body{{font:15px/1.5 system-ui;color:#203044;background:#f3f6f8;margin:0}}
main{{max-width:1250px;margin:auto;padding:1.5rem}}section{{background:white;padding:1rem;
border-radius:.6rem;margin:1rem 0}}svg{{display:block;width:100%;height:auto;background:#fff}}
.grid line{{stroke:#d8e1e8}}.grid text{{font:12px system-ui;fill:#52677a}}
.baseline{{stroke:#176fbb}}.candidate{{stroke:#cb5a32}}.trace{{fill:none;stroke-width:2;
vector-effect:non-scaling-stroke}}a{{color:#075d76}}.muted{{color:#52677a}}
label{{margin-right:1.4rem}}code{{overflow-wrap:anywhere}}table{{border-collapse:collapse;width:100%}}
th,td{{border-bottom:1px solid #dce4e9;padding:.5rem;text-align:left;vertical-align:top}}
#difference-chart:focus-visible{{outline:3px solid #176fbb;outline-offset:3px}}
</style><main><h1>Measured run comparison · {escape(report.project_id)}</h1>
<p>Channel <strong>{escape(report.channel)}</strong> · <span id="unit">{
        escape(report.unit)
    }</span> ·
{escape(report.alignment)} alignment · {report.overlap.lower()} time windows ·
{report.source_status.lower()} source state.</p>
<p class="muted">{interpolation_summary} Time labels are seconds relative to the left axis
origin ({escape(str(origin))}).
{
        "Authored voltage limits appear only when both run scopes, units, and condition maps match."
        if report.acceptance is not None
        else "No acceptance limits or matching conditions are inferred."
    }</p>
<section><h2>Overlay</h2>
<p><label><input id="show-baseline" type="checkbox" checked> Baseline</label>
<label><input id="show-candidate" type="checkbox" checked> Candidate</label></p>
<svg id="chart" viewBox="0 0 1000 400" role="img"
aria-label="Overlay of baseline and candidate {escape(report.channel)} measurements">
<g class="grid">{x_grid}{y_grid}</g>{limit_marks}
<path id="baseline" class="trace baseline" d="{baseline}"/>
<path id="candidate" class="trace candidate" d="{candidate}"/>
<text x="500" y="390" text-anchor="middle">{axis}</text>
<text x="18" y="200" transform="rotate(-90 18 200)" text-anchor="middle">{
        escape(report.unit)
    }</text>
</svg><p id="hover" aria-live="polite">Move over the plot to inspect nearest displayed points.</p>
<p class="muted">Display retains endpoints and extrema: {report.display_points_baseline}
of {report.baseline.samples} baseline samples; {report.display_points_candidate}
of {report.candidate.samples} candidate samples. Download the full original CSVs below.</p>
</section>{interpolation_section}<section><h2>Selected evidence</h2><table><thead><tr><th>Run</th>
<th>Source</th><th>Samples</th><th>Source state</th><th>Retained CSV</th></tr></thead><tbody>
<tr><th>Baseline</th><td><code>{escape(report.baseline.source)}</code><br>
SHA-256 <code>{report.baseline.source_sha256}</code></td><td>{report.baseline.samples}</td>
<td>{report.baseline.source_state}</td><td><a href="baseline-source.csv">Original CSV</a></td></tr>
<tr><th>Candidate</th><td><code>{escape(report.candidate.source)}</code><br>
SHA-256 <code>{report.candidate.source_sha256}</code></td><td>{report.candidate.samples}</td>
<td>{
        report.candidate.source_state
    }</td><td><a href="candidate-source.csv">Original CSV</a></td></tr>
</tbody></table><p><a href="comparison.json">Structured comparison</a></p></section>
{_voltage_acceptance_section(report)}
<script>const points={points_json};const chart=document.getElementById('chart');
const unit=document.getElementById('unit').textContent;
for(const name of ['baseline','candidate']){{document.getElementById('show-'+name)
.addEventListener('change',event=>{{document.getElementById(name).style.display=
event.target.checked?'':'none';}});}}
function nearest(items,x){{let lo=0,hi=items.length-1;while(lo<hi){{const mid=(lo+hi)>>1;
if(items[mid][0]<x)lo=mid+1;else hi=mid;}}if(lo>0&&Math.abs(items[lo-1][0]-x)
<Math.abs(items[lo][0]-x))lo--;return items[lo];}}
chart.addEventListener('pointermove',event=>{{const rect=chart.getBoundingClientRect();
const px=(event.clientX-rect.left)/rect.width*1000;
const x={x_min}+Math.max(0,Math.min(1,(px-72)/908))*{x_max - x_min};
const labels=[];for(const name of ['baseline','candidate']){{if(document.getElementById(name).style.display==='none')
continue;const item=nearest(points[name],x);labels.push(name+': '+item[1]+' '+unit+' at '+
item[0]+' s from axis origin');}}document.getElementById('hover').textContent=
'Nearest displayed points — '+labels.join(' · ');}});
chart.addEventListener('pointerleave',()=>{{document.getElementById('hover').textContent=
'Move over the plot to inspect nearest displayed points.';}});
const differenceChart=document.getElementById('difference-chart');
const differenceReadout=document.getElementById('difference-hover');
if(differenceChart&&differenceReadout){{
const differencePoints=JSON.parse(differenceChart.dataset.points);
const differenceMarker=document.getElementById('difference-marker');
const differenceCursor=document.getElementById('difference-cursor');
const dxMin=Number(differenceChart.dataset.xMin),dxMax=Number(differenceChart.dataset.xMax);
const dyMin=Number(differenceChart.dataset.yMin),dyMax=Number(differenceChart.dataset.yMax);
const plotLeft=Number(differenceChart.dataset.plotLeft);
const plotRight=Number(differenceChart.dataset.plotRight);
const plotTop=Number(differenceChart.dataset.plotTop);
const plotBottom=Number(differenceChart.dataset.plotBottom);
let differenceIndex=-1;
function showDifference(index){{
if(!differencePoints.length)return;
differenceIndex=Math.max(0,Math.min(differencePoints.length-1,index));
const item=differencePoints[differenceIndex];
const x=plotLeft+(item[0]-dxMin)/(dxMax-dxMin)*(plotRight-plotLeft);
const y=plotBottom-(item[1]-dyMin)/(dyMax-dyMin)*(plotBottom-plotTop);
differenceMarker.setAttribute('cx',x);differenceMarker.setAttribute('cy',y);
differenceMarker.setAttribute('visibility','visible');
differenceCursor.setAttribute('x1',x);differenceCursor.setAttribute('x2',x);
differenceCursor.setAttribute('visibility','visible');
differenceReadout.textContent='Nearest displayed comparable point — candidate minus baseline: '+
item[1]+' '+unit+' at '+item[0]+' s from axis origin.';
}}
differenceChart.addEventListener('pointermove',event=>{{
const pointer=differenceChart.createSVGPoint();pointer.x=event.clientX;pointer.y=event.clientY;
const local=pointer.matrixTransform(differenceChart.getScreenCTM().inverse());
if(local.x<plotLeft||local.x>plotRight||local.y<plotTop||local.y>plotBottom)return;
const target=dxMin+(local.x-plotLeft)/(plotRight-plotLeft)*(dxMax-dxMin);
let lo=0,hi=differencePoints.length-1;
while(lo<hi){{const mid=(lo+hi)>>1;if(differencePoints[mid][0]<target)lo=mid+1;else hi=mid;}}
if(lo>0&&Math.abs(differencePoints[lo-1][0]-target)<
Math.abs(differencePoints[lo][0]-target))lo--;
showDifference(lo);
}});
differenceChart.addEventListener('pointerleave',()=>{{
differenceIndex=-1;differenceMarker.setAttribute('visibility','hidden');
differenceCursor.setAttribute('visibility','hidden');
differenceReadout.textContent='Move over or focus the difference plot to inspect its nearest '
+'displayed comparable point. Use the left and right arrow keys to step through displayed points.';
}});
differenceChart.addEventListener('keydown',event=>{{
if(!['ArrowLeft','ArrowRight','Home','End'].includes(event.key))return;
event.preventDefault();
if(event.key==='Home')showDifference(0);
else if(event.key==='End')showDifference(differencePoints.length-1);
else if(differenceIndex<0)showDifference(event.key==='ArrowLeft'?differencePoints.length-1:0);
else showDifference(differenceIndex+(event.key==='ArrowLeft'?-1:1));
}});
}}
</script></main></html>"""
