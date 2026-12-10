"""Offline assembly hierarchy and authored connection cards for one variant."""

from __future__ import annotations

import os
from html import escape
from os.path import relpath
from pathlib import Path
from urllib.parse import quote

from .product_visual_models import ProductVisualEndpoint, ProductVisualReport

_STYLE = """
body{font:1rem/1.5 system-ui,sans-serif;color:#203044;background:#f3f6f7;margin:0}
main{max-width:1450px;margin:auto;padding:1.5rem}section{background:#fff;border:1px solid #d7e0e3;
border-radius:.6rem;padding:1rem;margin:1rem 0}h1{margin-bottom:.2rem}a{color:#075d76}
.note{background:#fff3d8;padding:.7rem}.muted{color:#52687a}.scroll{overflow:auto;max-height:70vh}
table{border-collapse:collapse;width:100%}th,td{border-bottom:1px solid #e2e8eb;padding:.6rem;
text-align:left;vertical-align:top}th{background:#f7f9fa}code{overflow-wrap:anywhere}
.omitted{opacity:.65}.unresolved{background:#fff3d8}.relations{display:grid;grid-template-columns:
repeat(auto-fit,minmax(min(100%,460px),1fr));gap:.75rem}.relation{border:1px solid #cfdbdf;
border-radius:.5rem;padding:.75rem}.connection{display:grid;grid-template-columns:minmax(0,1fr) auto
minmax(0,1fr);align-items:center;gap:.6rem}.endpoint{border:1px solid #d7e0e3;background:#f7f9fa;
border-radius:.4rem;padding:.5rem;overflow-wrap:anywhere}.edge{font-size:1.3rem;color:#27728d}
.relation.functional .edge{color:#9b5b20}.relation.mechanical .edge{color:#6b5b91}
.relation.protocol .edge{color:#367055}
.trace-highlight{outline:3px solid #e2a829;outline-offset:2px;background:#fff9e7}
.trace-results li{margin:.55rem 0}.trace-results small{display:block;color:#52687a}
input,select{font:inherit;padding:.5rem;width:min(100%,30rem)}[hidden]{display:none!important}
"""

_SCRIPT = """
const search=document.getElementById('visual-search');
function filter(){const query=search.value.toLowerCase();let shown=0;
document.querySelectorAll('.searchable').forEach(item=>{
item.hidden=!item.textContent.toLowerCase().includes(query);if(!item.hidden)shown++;
});document.getElementById('count').textContent=shown+' item(s) shown';}
search.addEventListener('input',filter);filter();
const traceStart=document.getElementById('trace-start');
const traceSummary=document.getElementById('trace-summary');
const traceResults=document.getElementById('trace-results');
const traceEdges=[...document.querySelectorAll('.trace-relation')].map(item=>({
item,id:item.dataset.connectionId,from:item.dataset.fromTerminal,to:item.dataset.toTerminal,
fromStatus:item.dataset.fromStatus,toStatus:item.dataset.toStatus,
population:item.dataset.population,kind:item.dataset.kind,harness:item.dataset.harness}));
const adjacency=new Map();
traceEdges.forEach(edge=>{
if(edge.kind!=='electrical'||edge.population==='OMITTED')return;
[edge.from,edge.to].forEach(terminal=>{
if(!adjacency.has(terminal))adjacency.set(terminal,[]);adjacency.get(terminal).push(edge);
});
});
const terminalLabels=new Map();
document.querySelectorAll('.endpoint[data-terminal-id]').forEach(item=>{
if(!terminalLabels.has(item.dataset.terminalId))
terminalLabels.set(item.dataset.terminalId,item.dataset.endpointLabel||item.dataset.terminalId);
});
const traceObservations=[...document.querySelectorAll('.trace-observation')];
const traceHarnesses=[...document.querySelectorAll('.trace-harness')];
function renderTrace(){
document.querySelectorAll('.trace-highlight').forEach(item=>item.classList.remove('trace-highlight'));
traceResults.replaceChildren();const start=traceStart.value;
if(!start){traceSummary.textContent='Choose a terminal to explore its authored electrical relationships.';return;}
const queue=[start],terminals=new Set([start]),seen=new Set(),reached=[];
while(queue.length){const current=queue.shift();
for(const edge of adjacency.get(current)||[]){if(seen.has(edge.id))continue;seen.add(edge.id);
const reverse=edge.to===current,next=reverse?edge.from:edge.to;
const nextStatus=reverse?edge.fromStatus:edge.toStatus;reached.push({edge,reverse});
if(nextStatus==='RESOLVED'&&!terminals.has(next)){terminals.add(next);queue.push(next);}
}}
if(!reached.length){traceSummary.textContent='No non-omitted electrical relation is reachable from '+start+'.';return;}
traceSummary.textContent=reached.length+' authored electrical relation(s) across '+terminals.size+
' terminal(s). Branches are retained; this is not a unique route or a continuity result.';
for(const item of reached){const edge=item.edge;edge.item.classList.add('trace-highlight');
traceHarnesses.filter(row=>row.dataset.harnessId===edge.harness)
.forEach(row=>row.classList.add('trace-highlight'));
const li=document.createElement('li'),link=document.createElement('a'),detail=document.createElement('small');
link.href='#relation-'+encodeURIComponent(edge.id);link.textContent=edge.id+' · '+(edge.harness||'no harness');
li.appendChild(link);detail.textContent=(terminalLabels.get(edge.from)||edge.from)+' → '+
(terminalLabels.get(edge.to)||edge.to)+' ('+(item.reverse?'traversed toward authored source':'authored direction')+
'; population: '+edge.population+').';li.appendChild(detail);
traceObservations.filter(row=>row.dataset.connectionId===edge.id).forEach(row=>{
row.classList.add('trace-highlight');const observation=document.createElement('small');
observation.textContent='Board evidence: '+row.children[4].textContent+' · '+row.children[5].textContent+
' · '+row.children[6].textContent+' · '+row.children[7].textContent;li.appendChild(observation);
});traceResults.appendChild(li);
}}
traceStart.addEventListener('change',renderTrace);renderTrace();
"""


def _endpoint(value: ProductVisualEndpoint) -> str:
    identity = f"{value.instance or 'UNKNOWN'} / pin {value.pin or 'UNKNOWN'}"
    interface = (
        f"<br>Interface <code>{escape(value.interface_id)}</code> / "
        f"<code>{escape(value.interface_pin or 'UNKNOWN')}</code>"
        if value.interface_id
        else ""
    )
    return (
        f'<div class="endpoint" data-terminal-id="{escape(value.terminal_id, quote=True)}" '
        f'data-endpoint-label="{escape(identity, quote=True)}">'
        f"<strong>{escape(value.terminal_id)}</strong><br>"
        f"{escape(identity)}{interface}<br><small>{value.status}</small></div>"
    )


def render_product_visual(report: ProductVisualReport, root: Path) -> str:
    """Keep omitted and unresolved relationships visible beside valid projections."""
    harness_ids = {item.harness_id for item in report.harnesses}

    def source_link(repository_path: str) -> str:
        relative = relpath(root / repository_path, Path(report.output_directory)).replace(
            os.sep, "/"
        )
        return escape(quote(relative, safe="/."), quote=True)

    instances = "".join(
        f'<tr class="searchable {"omitted" if item.population == "OMITTED" else ""} '
        f'{"unresolved" if item.kind == "UNRESOLVED" else ""}">'
        f'<td style="padding-left:{min(item.path.count(".") + 1, 32) * 1.3:.1f}rem">'
        f"<code>{escape(item.path or 'ROOT')}</code></td><td>{escape(item.item)}</td>"
        f"<td>{item.quantity}</td><td>{item.kind}</td><td>{item.population}</td>"
        f"<td>{escape(item.project_id or '')}</td></tr>"
        for item in report.instances
    )
    terminal_labels: dict[str, str] = {}
    for relation in report.relations:
        for endpoint in (relation.from_endpoint, relation.to_endpoint):
            terminal_labels.setdefault(
                endpoint.terminal_id,
                f"{endpoint.instance or 'UNKNOWN'} / pin {endpoint.pin or 'UNKNOWN'}",
            )
    trace_options = "".join(
        f'<option value="{escape(identifier, quote=True)}">'
        f"{escape(identifier)} · {escape(label)}</option>"
        for identifier, label in sorted(terminal_labels.items())
    )
    relations = "".join(
        f'<article id="relation-{escape(item.id, quote=True)}" '
        f'class="relation searchable trace-relation {item.kind} {item.population.lower()}" '
        f'data-connection-id="{escape(item.id, quote=True)}" '
        f'data-from-terminal="{escape(item.from_endpoint.terminal_id, quote=True)}" '
        f'data-to-terminal="{escape(item.to_endpoint.terminal_id, quote=True)}" '
        f'data-from-status="{item.from_endpoint.status}" '
        f'data-to-status="{item.to_endpoint.status}" '
        f'data-population="{item.population}" data-kind="{item.kind}" '
        f'data-harness="{escape(item.harness or "", quote=True)}">'
        f"<h3>{escape(item.id)} · {escape(item.kind.title())}</h3>"
        f'<div class="connection">{_endpoint(item.from_endpoint)}'
        f'<span class="edge" aria-hidden="true">⟶</span>{_endpoint(item.to_endpoint)}</div>'
        f"<p><strong>{item.population}</strong>; assurance {escape(item.assurance)}"
        f"; harness "
        + (
            f'<a href="#harness-{escape(item.harness, quote=True)}">{escape(item.harness)}</a>'
            if item.harness and item.harness in harness_ids
            else escape(item.harness or "none")
        )
        + f"; evidence {escape(', '.join(item.evidence) or 'none')}.</p></article>"
        for item in report.relations
    )
    harnesses = "".join(
        f'<tr class="searchable trace-harness" id="harness-{escape(item.harness_id, quote=True)}" '
        f'data-harness-id="{escape(item.harness_id, quote=True)}">'
        f"<th>{escape(item.harness_id)}</th>"
        f"<td>{escape(item.instance)}</td><td>{item.length_mm:g} mm</td>"
        f"<td>{item.conductor_area_mm2:g} mm²</td>"
        f"<td>{escape(', '.join(item.endpoint_terminal_ids))}</td>"
        f"<td>{escape(', '.join(item.electrical_connection_ids))}</td></tr>"
        for item in report.harnesses
    )
    projects = "".join(
        f"<tr><th>{escape(item.project_id)}</th><td>{item.status}</td>"
        f"<td><code>{escape(item.config_path or 'UNKNOWN')}</code></td>"
        f"<td>{len(item.source_hashes)}</td><td>{escape(item.issue or '')}</td></tr>"
        for item in report.projects
    )
    board_evidence = "".join(
        f"<tr><th>{escape(item.project_id)}</th><td>{item.status}</td><td>"
        + (
            f'<a href="{source_link(item.electrical_report_path)}">'
            f"electrical report</a> <code>{item.electrical_report_sha256}</code>"
            if item.electrical_report_path and item.electrical_report_sha256
            else "not selected"
        )
        + "</td><td>"
        + (
            f'<a href="{source_link(item.pcb_snapshot_path)}">'
            f"native PCB snapshot</a> <code>{item.pcb_snapshot_sha256}</code>"
            if item.pcb_snapshot_path and item.pcb_snapshot_sha256
            else "not available"
        )
        + f"</td><td>{escape(item.issue or '')}</td></tr>"
        for item in report.harness_board_evidence
    )
    board_endpoints = "".join(
        f'<tr class="searchable trace-observation {"unresolved" if item.status != "OBSERVED" else ""}" '
        f'data-connection-id="{escape(item.connection_id, quote=True)}">'
        f"<td>{escape(item.harness_id)}</td><td>{escape(item.connection_id)}</td>"
        f"<td>{escape(item.endpoint)}</td><td>{escape(item.terminal_id)}</td>"
        f"<td>{escape(item.project_id or 'EXTERNAL')}</td>"
        f"<td><code>{escape(item.pad_reference or item.board_reference or 'UNRESOLVED')}</code></td>"
        f"<td><code>{escape(item.project_id or 'unscoped')} :: {escape(item.net or 'NO NET')}</code></td>"
        f"<td>{escape(item.status)}</td><td>{escape(item.issue or '')}</td></tr>"
        for item in report.harness_endpoint_observations
    )
    source = "".join(
        f"<li><code>{escape(name)}</code> SHA-256 <code>{sha}</code></li>"
        for name, sha in sorted(report.source_hashes.items())
    )
    issues = "".join(f"<li>{escape(item)}</li>" for item in report.issues)
    open_items = "".join(f"<li>{escape(item)}</li>" for item in report.open_items)
    projection_links = (
        '<a href="system.json">Canonical system view</a> · '
        '<a href="harness-schedule.json">Canonical harness schedule</a> · '
        if report.system_projection and report.harness_projection
        else "Canonical system and harness projections are unavailable for this review · "
    )
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Product view: {escape(report.product_id)} / {escape(report.variant_id)}</title>
<style>{_STYLE}</style></head><body><main>
<h1>Product view: {escape(report.product_id)} / {escape(report.variant_id)}</h1>
<p>Product revision <strong>{escape(report.product_revision)}</strong>; variant revision
<strong>{escape(report.variant_revision)}</strong>; source status <strong>{report.status}</strong>.</p>
<p class="note">Relationship arrows remain authored product claims. Board endpoint rows may show
exact native pad and net observations from explicitly selected current receipts. Net names are
scoped to one project and are never joined across boards. These rows do not prove a wire through a
harness, cable construction, product-level continuity, or build approval. Omitted and unresolved
items remain visible for review.</p>
<section><h2>Explore this variant</h2><label for="visual-search">Search instances and relations</label>
<p><input id="visual-search" type="search" autocomplete="off"></p>
<p id="count" aria-live="polite"></p></section>
<section><h2>Assembly hierarchy</h2><div class="scroll"><table><thead><tr><th>Instance path</th>
<th>Item</th><th>Quantity</th><th>Kind</th><th>Variant</th><th>Project</th></tr></thead>
<tbody>{instances}</tbody></table></div></section>
<section><h2>Interface and system relationships</h2><p class="muted">Blue electrical,
brown functional, purple mechanical, and green protocol arrows have different meanings. Endpoints retain
terminal IDs, instance paths, pins, and interface identities when authored.</p>
<div class="relations">{relations}</div></section>
<section><h2>Trace authored electrical relationships</h2><p>Choose a starting terminal to highlight
non-omitted electrical relations reachable through shared terminal IDs. The trace retains authored
direction and highlights the associated harness schedule and any selected board endpoint observations.
Missing, unresolved, and external endpoints remain visible. Branches are retained; this is not a unique
route, cable-construction, or continuity result.</p><label for="trace-start">Starting terminal</label>
<p><select id="trace-start"><option value="">Choose a terminal</option>{trace_options}</select></p>
<p id="trace-summary" aria-live="polite">Choose a terminal to explore its authored electrical relationships.</p>
<ol id="trace-results" class="trace-results"></ol></section>
<section><h2>Harness schedule</h2><p>These rows come from the canonical selected-variant
schedule when the source product passes its typed policy checks.</p><div class="scroll"><table>
<thead><tr><th>Harness</th><th>Instance</th><th>Length</th><th>Conductor area</th>
<th>Endpoints</th><th>Connections</th></tr></thead><tbody>{harnesses}</tbody></table></div></section>
<section><h2>Observed board endpoints</h2><p>Observation coverage: <strong>{report.observation_status}</strong>;
at least one current pad and net observed: <strong>{report.observed_board_endpoints}</strong>.
Only exact project instance, board reference, pin, and current native snapshot matches are shown as
observed. A matching net label on another board is separate evidence.</p><div class="scroll"><table>
<thead><tr><th>Harness</th><th>Connection</th><th>Side</th><th>Terminal</th><th>Project scope</th>
<th>Board pad</th><th>Project-scoped net</th><th>Status</th><th>Issue</th></tr></thead>
<tbody>{board_endpoints}</tbody></table></div>
<h3>Selected project evidence</h3><div class="scroll"><table><thead><tr><th>Project</th><th>Status</th>
<th>Electrical report</th><th>PCB snapshot</th><th>Issue</th></tr></thead>
<tbody>{board_evidence}</tbody></table></div></section>
<section><h2>Project source identity</h2><table><thead><tr><th>Project</th><th>Status</th>
<th>Config</th><th>Source files</th><th>Issue</th></tr></thead><tbody>{projects}</tbody></table>
<details><summary>All retained source hashes</summary><ul>{source}</ul></details></section>
<section><h2>Issues and authored open items</h2><h3>Review issues</h3><ul>{issues}</ul>
<h3>Product open items</h3><ul>{open_items}</ul></section>
<p><a href="product.json">Exact authored product record</a> ·
<a href="product-index.json">Selected product index</a> · {projection_links}
<a href="product-visual.json">Structured visual receipt</a></p>
</main><script>{_SCRIPT}</script></body></html>"""
