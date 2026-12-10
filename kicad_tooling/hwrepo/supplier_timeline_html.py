"""Render currency-scoped supplier offer history as an offline HTML report."""

from __future__ import annotations

from html import escape

from .supplier_analysis_models import SupplierOfferCost
from .supplier_timeline_models import (
    SupplierOfferSeries,
    SupplierTimelinePoint,
    SupplierTimelineReport,
)


def _money(value: int | None, currency: str) -> str:
    return "unavailable" if value is None else f"{value:,} {escape(currency)} minor units"


def _chart(series: SupplierOfferSeries, points: tuple[SupplierTimelinePoint, ...]) -> str:
    values = tuple(None if item is None else item.extended_minor for item in series.observations)
    available = [value for value in values if value is not None]
    if len(available) < 2:
        return '<p class="muted">Not enough package-adjusted prices for a trend line.</p>'
    width, height, left, right, top, bottom = 800, 190, 38, 780, 18, 142
    low, high = min(available), max(available)
    span = max(high - low, 1)
    x_step = (right - left) / max(len(values) - 1, 1)
    coordinates = tuple(
        None
        if value is None
        else (
            left + index * x_step,
            bottom - (value - low) * (bottom - top) / span,
        )
        for index, value in enumerate(values)
    )
    segments: list[list[tuple[float, float]]] = []
    for coordinate in coordinates:
        if coordinate is None:
            if segments and segments[-1]:
                segments.append([])
        else:
            if not segments:
                segments.append([])
            segments[-1].append(coordinate)
    lines = "".join(
        f'<polyline points="{" ".join(f"{x:.1f},{y:.1f}" for x, y in segment)}" />'
        for segment in segments
        if len(segment) > 1
    )
    dots = "".join(
        f'<circle cx="{x:.1f}" cy="{y:.1f}" r="5"><title>{escape(points[index].label)}: '
        f"{values[index]:,} {escape(series.currency)} minor units</title></circle>"
        for index, coordinate in enumerate(coordinates)
        if coordinate is not None
        for x, y in (coordinate,)
    )
    labels = "".join(
        f'<text x="{left + index * x_step:.1f}" y="166" text-anchor="middle">'
        f"{escape(point.label[:12])}</text>"
        for index, point in enumerate(points)
    )
    svg = (
        f'<svg viewBox="0 0 {width} {height}" role="img" aria-label="Package-adjusted '
        f'extended offer price in {escape(series.currency)} minor units">'
        f'<line class="axis" x1="{left}" y1="{top}" x2="{left}" y2="{bottom}" />'
        f'<line class="axis" x1="{left}" y1="{bottom}" x2="{right}" y2="{bottom}" />'
        f'<text x="{left}" y="12">{high:,}</text><text x="{left}" y="158">{low:,}</text>'
        f'<g class="trend">{lines}</g><g class="dots">{dots}</g>{labels}</svg>'
    )
    return f"<figure>{svg}<figcaption>Package-adjusted extended cost · {escape(series.currency)} minor units</figcaption></figure>"


def _observation(item: SupplierOfferCost | None, currency: str) -> str:
    if item is None:
        return '<span class="muted">No offer recorded.</span>'
    value = item
    return (
        f"<strong>{escape(value.status)}</strong><br>"
        f"Unit {_money(value.unit_price_minor, currency)}<br>"
        f"Extended {_money(value.extended_minor, currency)}<br>"
        f"Requested {value.requested_quantity if value.requested_quantity is not None else 'unavailable'} · "
        f"order {value.order_quantity if value.order_quantity is not None else 'unavailable'} · "
        f"break {value.quantity_break}<br>"
        f"<small>Declared availability: {escape(value.availability)} · lead time "
        f"{value.lead_time_days if value.lead_time_days is not None else 'unavailable'} days · "
        f"minimum {value.minimum_order_quantity if value.minimum_order_quantity is not None else 'unavailable'} · "
        f"multiple {value.package_multiple if value.package_multiple is not None else 'unavailable'}<br>"
        f"Source: {escape(value.source_url)}</small>"
    )


def _series_row(series: SupplierOfferSeries, points: tuple[SupplierTimelinePoint, ...]) -> str:
    columns = "".join(
        f"<td>{_observation(item, series.currency)}</td>" for item in series.observations
    )
    identity = (
        f"{escape(series.part_id)}<br><small>{escape(series.supplier)} / "
        f"{escape(series.supplier_sku)} · break {series.quantity_break} · "
        f"{escape(series.currency)}</small>"
    )
    return f"<tr><th>{identity}{_chart(series, points)}</th>{columns}</tr>"


def render_supplier_timeline(report: SupplierTimelineReport) -> str:
    points = report.points
    headers = "".join(
        f"<th>{escape(item.label)}<small>{item.snapshot.observed_at.isoformat()} · "
        f"{escape(item.snapshot.freshness)} · {escape(item.snapshot.validation_status)} · "
        f"{escape(item.snapshot.snapshot_id)} · source <code>{item.snapshot.source_commit}</code> · "
        f"<code>{item.snapshot.sha256}</code></small></th>"
        for item in points
    )
    rows = "".join(_series_row(item, points) for item in report.series)
    if not rows:
        rows = f'<tr><td colspan="{len(points) + 1}">No offers in the selected snapshots.</td></tr>'
    issues = (
        "".join(f"<li>{escape(item)}</li>" for item in report.issues) or "<li>None reported.</li>"
    )
    validation_issues = (
        "".join(
            f"<li>{escape(point.label)}: {escape(issue)}</li>"
            for point in points
            for issue in point.snapshot.validation_issues
        )
        or "<li>None reported.</li>"
    )
    sources = "".join(
        f"<tr><th>{escape(path)}</th><td><code>{sha}</code></td></tr>"
        for path, sha in sorted({**report.parts_source_hashes, **report.parts_input_hashes}.items())
    )
    snapshots = "".join(
        f'<li><a href="snapshot-{index:02d}.json">{escape(point.label)} snapshot</a> · '
        f"{escape(point.snapshot.path)}</li>"
        for index, point in enumerate(points, 1)
    )
    comparison_basis = report.parts_source_comparison_basis
    comparison_summary = ""
    if comparison_basis is not None:
        comparison = comparison_basis.comparison
        comparison_summary = (
            "<p>Current basis: project manifest <code>"
            f"{comparison_basis.current_project_manifest_sha256}</code>; "
            f"{len(comparison_basis.current_project_source_hashes)} declared source files; "
            f"{len(comparison.observed_hashes)} of {len(comparison.expected_hashes)} recorded "
            f"source/input paths observed; {len(comparison.missing_paths)} missing and "
            f"{len(comparison.unavailable_paths)} unavailable. Full comparison is in the JSON receipt.</p>"
        )
    return f"""<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Supplier offer timeline · {escape(report.project_id)}</title>
<style>:root{{font:14px/1.5 system-ui;color:#203446;background:#f3f6f8}}*{{box-sizing:border-box}}
body{{margin:0}}main{{max-width:1500px;margin:auto;padding:34px 18px 60px}}section{{background:white;
border:1px solid #d9e2e8;border-radius:12px;padding:20px;margin:18px 0}}h1{{font-size:2rem}}
.notice{{background:#fff2d9;border-left:4px solid #a56c27;padding:14px 17px;border-radius:6px}}
.scroll{{overflow:auto}}table{{width:100%;border-collapse:collapse}}th,td{{padding:10px;text-align:left;
vertical-align:top;border-bottom:1px solid #e2e8ed;min-width:210px}}th{{min-width:250px}}
code{{font:11px ui-monospace,monospace;overflow-wrap:anywhere}}small{{display:block;color:#586b79}}
p,li,td{{overflow-wrap:anywhere}}a{{color:#116078}}a:focus-visible{{outline:3px solid #218fa5}}
svg{{display:block;width:100%;max-width:800px;height:auto;margin-top:16px;background:#f8fafb}}
svg text{{font:11px system-ui;fill:#586b79}}.axis{{stroke:#b7c7d1;stroke-width:1}}.trend polyline{{fill:none;
stroke:#16768a;stroke-width:3;stroke-linecap:round;stroke-linejoin:round}}.dots circle{{fill:#16768a}}
figcaption,.muted{{color:#607587;font-size:12px}}.issues{{color:#754322}}</style><main>
<header><h1>Supplier offer timeline · {escape(report.project_id)}</h1>
<p>As of {report.as_of.isoformat()} · maximum age {report.max_age_days} days · points in the supplied order ·
currency scopes: {escape(", ".join(report.currencies) or "none")}.</p>
<p class="notice">These are saved, manually captured offers. Declared availability and lead times are
historical claims, not live stock checks. Each price line uses one currency and the selected BOM quantity;
unavailable, stale, future, missing, and packaging-unknown values stay explicit. No currency conversion,
supplier selection, purchase, build, or release approval is implied.</p></header>
<section><h2>Evidence points</h2><p>Parts receipt: <code>{escape(report.parts_receipt)}</code> ·
SHA-256 <code>{report.parts_receipt_sha256}</code> · parts source freshness:
<strong>{report.parts_source_freshness_status.value}</strong>. Fitted references without a BOM line:
{escape(", ".join(report.unresolved_references) or "none")}.</p>
<p><a href="parts-report.json">Retained parts report</a></p><ul>{snapshots}</ul>
<div class="scroll"><table><thead><tr><th>Path</th><th>SHA-256</th></tr></thead><tbody>{sources}</tbody></table></div>
{comparison_summary}</section>
<section><h2>Offer history</h2><p>Each row is keyed by part, supplier, SKU, quantity break, and currency.
Charts show package-adjusted extended cost in currency minor units only when price and package terms support it.
The table preserves every selected point, including no-offer gaps.</p>
<div class="scroll"><table><thead><tr><th>Offer series</th>{headers}</tr></thead><tbody>{rows}</tbody></table></div></section>
<section><h2>Review issues</h2><ul>{issues}</ul><h3>Snapshot validation</h3><ul>{validation_issues}</ul></section>
<p><a href="supplier-timeline.json">Structured timeline receipt</a></p></main></html>"""
