"""Escaped voltage envelope plot and condition review for saved test data."""

from __future__ import annotations

from decimal import Decimal
from html import escape

from .measured_envelope_plot import render_measured_envelope_plot
from .physical_voltage_models import PhysicalVoltageReviewReport


def render_physical_voltage(
    report: PhysicalVoltageReviewReport,
    times: tuple[Decimal, ...],
    values: tuple[Decimal, ...],
    retained: bool,
) -> str:
    capture = report.capture
    requirement = report.requirement
    source_freshness = report.source_freshness
    source_freshness_details = ""
    if source_freshness is not None:
        if source_freshness.reason is not None:
            source_freshness_details += f" · reason {escape(source_freshness.reason.value)}"
        if (
            source_freshness.observed_sha256 is not None
            and source_freshness.observed_sha256 != source_freshness.expected_sha256
        ):
            source_freshness_details += (
                f" · observed SHA-256 <code>{source_freshness.observed_sha256}</code>"
            )
    limit = (
        requirement.limit if requirement is not None and report.status in {"PASS", "FAIL"} else None
    )
    chart = render_measured_envelope_plot(
        "voltage over time",
        report.measured_unit or "unknown",
        times,
        values,
        limit.minimum_v if limit is not None else None,
        limit.maximum_v if limit is not None else None,
    )
    measured_links = (
        '<a href="source.csv">Retained source CSV</a> · '
        '<a href="data.csv">Full precision normalized data</a> · '
        '<a href="plot.svg">Original measured-series plot</a>'
        if retained
        else "Retained measurement artifacts are missing or changed"
    )
    condition_keys = sorted(
        set(capture.conditions)
        | (set(requirement.conditions) if requirement is not None else set())
    )
    conditions = "".join(
        f"<tr><th>{escape(key)}</th><td>{escape(capture.conditions.get(key, '—'))}</td>"
        f"<td>{escape(requirement.conditions.get(key, '—') if requirement else '—')}</td></tr>"
        for key in condition_keys
    )
    limits = (
        f"{escape(str(requirement.limit.minimum_v)) if requirement.limit.minimum_v is not None else 'none'}"
        f" to {escape(str(requirement.limit.maximum_v)) if requirement.limit.maximum_v is not None else 'none'} V"
        if requirement is not None
        and requirement.limit is not None
        and report.status in {"PASS", "FAIL"}
        else "No applicable authored limit"
    )
    issues = (
        "".join(f"<li>{escape(issue)}</li>" for issue in report.issues) or "<li>None reported.</li>"
    )
    return f"""<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Voltage test review · {escape(capture.test_id)}</title>
<style>:root{{font:15px/1.5 system-ui;color:#203446;background:#f3f6f8}}*{{box-sizing:border-box}}
body{{margin:0}}main{{max-width:1120px;margin:auto;padding:36px 20px 65px}}section{{background:white;
border:1px solid #d9e2e8;border-radius:12px;padding:20px;margin:18px 0}}h1{{font-size:2.2rem}}
.notice{{background:#fff2d9;border-left:4px solid #a56c27;padding:14px 17px;border-radius:6px}}
.scroll{{overflow:auto}}table{{width:100%;border-collapse:collapse}}th,td{{padding:10px;text-align:left;
vertical-align:top;border-bottom:1px solid #e2e8ed}}svg{{width:100%;height:auto;display:block}}
code{{font:12px ui-monospace,monospace;overflow-wrap:anywhere}}p,li,td{{overflow-wrap:anywhere}}
a{{color:#116078}}a:focus-visible{{outline:3px solid #218fa5}}.muted{{color:#607587}}</style><main>
<header><h1>Voltage test review · {escape(capture.test_id)}</h1>
<p><strong>{escape(report.status)}</strong> · {report.samples} retained sample(s) ·
{escape(capture.channel)} (imported {escape(report.measured_unit or "unknown")}; capture declares {
        escape(capture.unit)
    })</p>
<p class="notice">This compares recorded data with an explicitly authored voltage envelope.
The capture context and origin are project-authored claims; this view does not verify the instrument,
physical origin, test procedure, electrical safety, or release readiness.</p></header>
<section><h2>Voltage over time</h2>{chart}
<p>Observed minimum: <strong>{
        escape(str(report.observed_min)) if report.observed_min is not None else "unavailable"
    }</strong> {escape(report.measured_unit or "")} ·
maximum: <strong>{
        escape(str(report.observed_max)) if report.observed_max is not None else "unavailable"
    }</strong> {escape(report.measured_unit or "")}</p>
<p>Authored envelope: <strong>{limits}</strong> · out-of-limit samples:
<strong>{report.violation_count}</strong></p><p>{measured_links}</p></section>
<section><h2>Source and capture</h2><p>Project source: <code>{escape(capture.source_csv)}</code>
· SHA-256 <code>{report.source_sha256}</code> · source freshness:
<strong>{escape(report.source_freshness_label)}</strong>{source_freshness_details}</p>
<p>Captured at: {escape(capture.captured_at)} · declared origin: {escape(capture.recorded_origin)}
· instrument: {escape(capture.instrument)}</p>
<p>Selected receipt: <code>{escape(report.measured_receipt)}</code> · SHA-256
<code>{report.measured_receipt_sha256}</code></p>
<p><a href="capture.json">Exact capture context</a> · requirement:
{escape(report.requirement_state)}</p></section>
<section><h2>Conditions</h2><div class="scroll"><table><thead><tr><th>Condition</th>
<th>Capture</th><th>Requirement</th></tr></thead><tbody>{conditions}</tbody></table></div>
<p>Requirement basis: {escape(requirement.basis) if requirement else "not available"}</p>
{
        (
            '<p><a href="requirement.json">Exact selected requirement file</a></p>'
            if report.requirement_sha256
            else ""
        )
    }</section>
<section><h2>Review issues</h2><ul>{issues}</ul>
{
        (
            "<p>First out-of-limit sample: index "
            + str(report.first_violation.sample_index)
            + ", time "
            + escape(str(report.first_violation.time_seconds))
            + " s, value "
            + escape(str(report.first_violation.value_v))
            + " V.</p>"
            if report.first_violation
            else ""
        )
    }</section>
<p><a href="physical-voltage.json">Structured review receipt</a></p></main></html>"""
