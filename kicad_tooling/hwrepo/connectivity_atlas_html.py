"""Offline searchable HTML for the complete observed netlist membership."""

from __future__ import annotations

from html import escape
from pathlib import Path
from urllib.parse import quote

from .connectivity_atlas_models import ConnectivityAtlasReport
from .contracts import relative_path_from, repo_path


def _cell(value: str | None) -> str:
    return escape(value or "—")


def render_connectivity_atlas(root: Path, report: ConnectivityAtlasReport) -> str:
    """Render all retained pins with client-side search and state filtering."""
    output = Path(report.output_directory)
    summary_href = escape(
        quote(
            relative_path_from(repo_path(root, report.native_summary), output).as_posix(),
            safe="/.-_",
        ),
        quote=True,
    )
    findings_label = (
        "unreported"
        if report.native_netlist_findings is None
        else str(report.native_netlist_findings)
    )
    component_by_reference = {item.reference.casefold(): item for item in report.components}
    rows: list[str] = []
    for pin in report.pins:
        component = component_by_reference[pin.reference.casefold()]
        net_label = pin.net or "Unconnected"
        searchable = " ".join(
            value
            for value in (
                net_label,
                pin.unconnected_group,
                pin.pin,
                component.value,
                component.symbol,
                component.footprint,
                pin.function,
                pin.electrical_type,
            )
            if value
        )
        rows.append(
            f'<tr data-state="{pin.state}" data-dnp="{str(component.dnp).lower()}" '
            f'data-search="{escape(searchable.casefold(), quote=True)}">'
            f"<td><strong>{_cell(net_label)}</strong>"
            f"<small>{_cell(pin.unconnected_group)}</small></td>"
            f"<td><code>{_cell(pin.pin)}</code></td>"
            f"<td>{_cell(component.symbol)}</td>"
            f"<td>{_cell(component.value)}</td>"
            f"<td>{_cell(component.footprint)}</td>"
            f"<td>{_cell(pin.function)}</td>"
            f"<td>{_cell(pin.electrical_type)}</td>"
            f'<td><span class="badge {pin.state.casefold()}">{pin.state}</span>'
            f"{' · DNP' if component.dnp else ''}</td></tr>"
        )
    component_rows = "".join(
        f"<tr><td><code>{_cell(item.reference)}</code></td>"
        f"<td>{_cell(item.value)}</td><td>{_cell(item.symbol)}</td>"
        f"<td>{_cell(item.footprint)}</td><td>{'Yes' if item.dnp else 'No'}</td></tr>"
        for item in report.components
    )
    return f"""<!doctype html>
<html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Connectivity atlas · {escape(report.project_id)}</title>
<style>
:root{{font:15px/1.5 system-ui,sans-serif;color:#1d2a39;background:#f2f5f8}}
body{{max-width:1400px;margin:28px auto;padding:0 18px}}main{{background:#fff;border:1px solid #d8e0e7;border-radius:12px;padding:24px}}
h1,h2{{line-height:1.2}}.stats{{display:flex;flex-wrap:wrap;gap:10px;margin:20px 0}}.stat{{background:#edf4f5;border-radius:8px;padding:10px 14px}}
table{{border-collapse:collapse;width:100%;font-size:14px}}th,td{{text-align:left;vertical-align:top;border-bottom:1px solid #e1e7ed;padding:8px}}
th{{position:sticky;top:0;background:#edf2f6}}small{{display:block;color:#627181}}code{{overflow-wrap:anywhere}}.tools{{display:flex;gap:10px;flex-wrap:wrap;margin:14px 0}}
input,select,button{{font:inherit;padding:8px;border:1px solid #9caab7;border-radius:6px;background:white}}input{{min-width:260px;flex:1}}input[type=checkbox]{{min-width:auto;flex:0}}
.badge{{border-radius:99px;padding:2px 8px;font-size:12px;background:#e7edf2}}.connected{{background:#d8f2e5}}.unconnected{{background:#ffe3df}}
.notice{{border-left:4px solid #b98524;background:#fff8e9;padding:12px}}a{{color:#096980}}a:focus-visible,button:focus-visible,input:focus-visible,select:focus-visible{{outline:3px solid #16a6b5;outline-offset:2px}}
</style><main>
<h1>Connectivity atlas · {escape(report.project_id)}</h1>
<p>Exact pin-to-net membership from KiCad {escape(report.kicad_version)} native output. Source status: <strong>{report.project_source_status}</strong> · native summary: <strong>{report.native_summary_status}</strong> · netlist check: <strong>{report.native_netlist_check_status}</strong> · findings: {findings_label}.</p>
<p>Source commit: <code>{escape(report.source_commit)}</code> · toolchain: <code>{escape(report.toolchain_id)}</code> · <a href="{summary_href}">native summary</a> · <a href="connectivity-atlas.json">structured receipt</a></p>
{f'<p class="notice">Native netlist finding: {escape(report.native_netlist_error)}</p>' if report.native_netlist_error else ""}
<div class="stats"><div class="stat"><strong>{len({pin.net for pin in report.pins if pin.net is not None})}</strong> connected nets</div>
<div class="stat"><strong>{sum(pin.state == "CONNECTED" for pin in report.pins)}</strong> connected pins</div>
<div class="stat"><strong>{sum(pin.state == "UNCONNECTED" for pin in report.pins)}</strong> unconnected pins</div>
<div class="stat"><strong>{len(report.components)}</strong> components</div></div>
<p class="notice">Rows report native pin membership only. Sharing a component does not establish conduction between its pins; this atlas does not infer power topology, PCB copper continuity, external wiring, or approval.</p>
<h2>Pin membership</h2><div class="tools"><label for="query">Search all displayed pin and net fields</label>
<input id="query" type="search" autocomplete="off" placeholder="Net, reference, symbol, function…">
<label for="state">State</label><select id="state"><option value="ALL">All</option><option value="CONNECTED">Connected</option><option value="UNCONNECTED">Unconnected</option></select>
<label><input id="dnp" type="checkbox"> DNP only</label><span id="count" aria-live="polite"></span></div>
<div style="overflow:auto;max-height:70vh"><table><thead><tr><th>Net</th><th>Pin</th><th>Symbol</th><th>Value</th><th>Footprint</th><th>Function</th><th>Electrical type</th><th>Observed state</th></tr></thead>
<tbody>{"".join(rows) if rows else '<tr><td colspan="8">No retained pin records.</td></tr>'}</tbody></table></div>
<details><summary>Component inventory ({len(report.components)})</summary><div style="overflow:auto"><table><thead><tr><th>Reference</th><th>Value</th><th>Symbol</th><th>Footprint</th><th>DNP</th></tr></thead><tbody>{component_rows}</tbody></table></div></details>
<h2>Evidence hashes</h2><dl><dt>Native summary</dt><dd><code>{report.native_summary_sha256}</code></dd><dt>Native netlist</dt><dd><code>{report.netlist_sha256}</code></dd><dt>Export command</dt><dd><code>{report.netlist_command_sha256}</code></dd></dl>
</main><script>
const query=document.getElementById('query'),state=document.getElementById('state'),dnp=document.getElementById('dnp'),rows=[...document.querySelectorAll('tbody tr[data-state]')],count=document.getElementById('count');
function update(){{const text=query.value.trim().toLocaleLowerCase();let visible=0;for(const row of rows){{const showText=!text||row.dataset.search.includes(text);const showState=state.value==='ALL'||row.dataset.state===state.value;const showDnp=!dnp.checked||row.dataset.dnp==='true';const show=showText&&showState&&showDnp;row.hidden=!show;if(show)visible++}}count.textContent=`${{visible}} of ${{rows.length}} pins shown`}}
for(const control of [query,state,dnp])control.addEventListener('input',update);update();
</script></html>"""
