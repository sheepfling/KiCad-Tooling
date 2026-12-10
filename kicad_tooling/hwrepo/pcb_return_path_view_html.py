"""Offline HTML and SVG rendering for one PCB return-domain receipt."""

from __future__ import annotations

from html import escape

from .pcb_copper_view_html import COPPER_COMPONENT_STYLE, render_copper_component_section
from .pcb_return_path_view_models import PcbReturnPathViewReport


def _endpoint_table(report: PcbReturnPathViewReport) -> str:
    rows = "".join(
        "<tr>"
        f"<td>{escape(item.pad)}</td><td>{escape(item.expected_net)}</td>"
        f"<td>{escape(item.expected_footprint)}</td>"
        f"<td>{escape(item.observed_net or '—')}</td>"
        f"<td>{escape(item.observed_footprint or '—')}</td>"
        f"<td>{escape(item.status)}</td>"
        f"<td>{escape(item.copper_component or '—')}</td></tr>"
        for item in report.endpoints
    )
    return (
        "<table><thead><tr><th>Authored pad</th><th>Expected net</th>"
        "<th>Expected footprint</th><th>Observed net</th><th>Observed footprint</th>"
        f"<th>Identity</th><th>Native copper group</th></tr></thead><tbody>{rows}</tbody></table>"
    )


def _bond_table(report: PcbReturnPathViewReport) -> str:
    if not report.bonds:
        return ""
    rows = "".join(
        "<tr>"
        f"<td>{escape(item.reference)}</td><td>{escape(item.footprint)}</td>"
        f"<td>{escape('; '.join(', '.join(group) for group in item.pad_groups))}</td>"
        f"<td>{escape(item.status)}</td></tr>"
        for item in report.bonds
    )
    return (
        "<h2>Authored net-tie bridges</h2><table><thead><tr>"
        "<th>Reference</th><th>Footprint</th><th>Pad groups</th><th>Native result</th>"
        f"</tr></thead><tbody>{rows}</tbody></table>"
    )


def render_pcb_return_path_view(report: PcbReturnPathViewReport) -> str:
    """Render a self-contained layer-aware board-copper review page."""
    components = "".join(render_copper_component_section(item) for item in report.components)
    issues = "".join(f"<li>{escape(item)}</li>" for item in report.issues)
    if report.endpoints:
        endpoints = _endpoint_table(report)
    else:
        endpoints = "<p>No authored return endpoints were selected.</p>"
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>PCB return path · {escape(report.domain_id)}</title>
<style>
body{{font:15px/1.5 system-ui,sans-serif;max-width:1220px;margin:2rem auto;padding:0 1rem;color:#172033}}
h1,h2,h3{{line-height:1.2}}.status{{display:inline-block;padding:.25rem .65rem;border-radius:.4rem;background:#e5e7eb;font-weight:700}}
.status.PASS{{background:#dcfce7;color:#166534}}.status.FAIL,.status.STALE{{background:#fee2e2;color:#991b1b}}
.status.UNREVIEWED,.status.UNKNOWN,.status.UNAVAILABLE{{background:#fef3c7;color:#92400e}}
table{{border-collapse:collapse;width:100%;margin:.75rem 0 1.5rem;font-size:.9rem}}th,td{{border:1px solid #cbd5e1;padding:.4rem .55rem;text-align:left;vertical-align:top}}th{{background:#f1f5f9}}
.note{{padding:.85rem 1rem;background:#f1f5f9;border-left:4px solid #64748b}}
{COPPER_COMPONENT_STYLE}
</style></head><body>
<h1>PCB return domain · {escape(report.domain_id)}</h1>
<p><span class="status {escape(report.status)}">{escape(report.status)}</span>
&nbsp; Connectivity: <strong>{escape(report.connectivity_status)}</strong>
&nbsp; Source: <strong>{escape(report.source_status)}</strong>
&nbsp; Native copper: <strong>{escape(report.native_status)}</strong></p>
<p>{escape(report.basis)} · topology: <strong>{escape(report.topology)}</strong></p>
<p>Electrical receipt: <code>{escape(report.source_receipt)}</code><br>
Report SHA-256: <code>{escape(report.source_report_sha256)}</code><br>
Requirements SHA-256: <code>{escape(report.requirements_sha256)}</code><br>
Native snapshot SHA-256: <code>{escape(report.snapshot_sha256 or "not retained")}</code><br>
Native command SHA-256: <code>{escape(report.native_command_sha256 or "not retained")}</code><br>
Native probe SHA-256: <code>{escape(report.probe_sha256 or "not retained")}</code><br>
Board SHA-256: <code>{escape(report.board_sha256 or "not retained")}</code></p>
<h2>Authored endpoints</h2>{endpoints}{_bond_table(report)}
<h2>Native copper components</h2>
{components or "<p>No native copper component was retained. The authored relationship remains visible but unreviewed.</p>"}
<aside class="note"><strong>Reading this view.</strong> Layer colors identify the native copper layer. Pad circles mark native pad centers; they are not pad outlines. Track arcs show their retained start, midpoint, and end samples. This view reports a captured KiCad copper component and does not establish manufactured continuity, current capacity, thermal performance, or engineering approval.</aside>
{f"<h2>Review details</h2><ul>{issues}</ul>" if issues else ""}
</body></html>"""
