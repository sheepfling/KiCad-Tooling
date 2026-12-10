"""Render a static timeline of explicitly selected historical evidence."""

from __future__ import annotations

from collections.abc import Sequence
from html import escape
from pathlib import Path
from urllib.parse import quote

from .contracts import relative_path_from, repo_path
from .verification_history_models import (
    HistoryReadiness,
    HistoryReadinessChange,
    readiness_check_values,
    readiness_issue_code_comparison_blocker_message,
    readiness_issue_code_comparison_blockers,
)
from .verification_timeline_models import (
    TimelinePoint,
    TimelineTransition,
    VerificationTimelineReport,
)


def _href(root: Path, output: Path, path: str) -> str:
    target = repo_path(root, path)
    return escape(quote(relative_path_from(target, output).as_posix(), safe="/.-_"), quote=True)


def _link(root: Path, output: Path, label: str, path: str | None) -> str:
    if path is None:
        return escape(label)
    return f'<a href="{_href(root, output, path)}">{escape(label)}</a>'


def _check_result(value: bool | None) -> str:
    if value is None:
        return "not recorded"
    return "passed" if value else "failed"


def _readiness_summary(readiness: HistoryReadiness) -> str:
    receipt = f"receipt {readiness.integrity}" if readiness.receipt else "no receipt selected"
    issue_codes = ", ".join(readiness.issue_codes) or "none listed"
    checks = "; ".join(
        f"{label}: {_check_result(value)}" for label, value in readiness_check_values(readiness)
    )
    return f"{readiness.status} · {receipt} · issue codes (retained): {issue_codes} · {checks}"


def _point(root: Path, output: Path, index: int, item: TimelinePoint) -> str:
    release = item.release
    readiness = item.readiness
    release_text = (
        f"{escape(release.release_id or 'unknown')} · authored status {escape(release.status)} · "
        f"source relation {escape(release.source_relation)}"
        if release.manifest is not None
        else "No release manifest selected"
    )
    if release.manifest is not None:
        release_text = _link(root, output, release_text, release.manifest)
    readiness_text = escape(_readiness_summary(readiness))
    if readiness.receipt is not None:
        readiness_text += f" · {_link(root, output, readiness.receipt, readiness.receipt)}"
    evidence = "".join(
        f"<tr><th>{escape(entry.kind)}</th><td>{escape(entry.status)}</td>"
        f"<td>{escape(entry.integrity)}</td></tr>"
        for entry in item.evidence
    )
    stages = "".join(
        f"<tr><th>{escape(stage.name)}</th><td>{escape(stage.status)}</td></tr>"
        for stage in item.stages
    )
    issues = "".join(
        f"<li>{escape(issue)}</li>"
        for issue in (*item.snapshot.issues, *release.issues, *readiness.issues)
    )
    return (
        f'<li class="point"><span class="step">{index:02d}</span><article>'
        f"<h2>{escape(item.label)}</h2>"
        f"<p>{_link(root, output, 'Saved overview', item.snapshot.overview)} · "
        f"SHA-256 <code>{item.snapshot.overview_sha256}</code></p>"
        f"<p>Source is <strong>{escape(item.snapshot.source_relation)}</strong>; "
        f"{len(item.snapshot.source_hashes)} recorded files; commit "
        f"<code>{escape(item.snapshot.source_commit or 'unknown')}</code>.</p>"
        f"<p>Release: {release_text}</p><p>Readiness: {readiness_text}</p>"
        "<div class='tables'><div><h3>Evidence</h3><table><thead><tr><th>Area</th>"
        "<th>Recorded status</th><th>Receipt integrity</th></tr></thead><tbody>"
        f"{evidence}</tbody></table></div><div><h3>Verification stages</h3>"
        f"<table><thead><tr><th>Stage</th><th>Recorded result</th></tr></thead><tbody>"
        f"{stages}</tbody></table></div></div>"
        + (f"<ul class='issues'>{issues}</ul>" if issues else "")
        + "</article></li>"
    )


def _rows(rows: Sequence[tuple[str, ...]], empty: str, columns: int = 4) -> str:
    if not rows:
        return f'<tr><td class="muted" colspan="{columns}">{escape(empty)}</td></tr>'
    return "".join(
        "<tr>" + "".join(f"<td>{escape(value)}</td>" for value in row) + "</tr>" for row in rows
    )


def _readiness_comparison_notice(
    readiness: HistoryReadinessChange,
    schema_version: str,
) -> str:
    if readiness.comparison_available:
        return (
            "added issue codes: "
            + (", ".join(readiness.added_issue_codes) or "none")
            + "; removed issue codes: "
            + (", ".join(readiness.removed_issue_codes) or "none")
        )
    blockers = readiness_issue_code_comparison_blockers(readiness.before, readiness.after)
    if not blockers:
        return (
            f"Issue-code comparison availability was not recorded in timeline schema "
            f"{schema_version}; historical deltas are not reconstructed."
        )
    reasons = "; ".join(
        readiness_issue_code_comparison_blocker_message(blocker) for blocker in blockers
    )
    return f"Issue-code changes unavailable because {reasons}."


def _transition(
    root: Path,
    output: Path,
    item: TimelineTransition,
    schema_version: str,
) -> str:
    source = [
        (
            entry.path,
            entry.change,
            entry.before_sha256 or "—",
            entry.after_sha256 or "—",
        )
        for entry in item.source_changes
        if entry.change != "UNCHANGED"
    ]
    evidence = [
        (entry.kind, entry.change, entry.before.integrity, entry.after.integrity)
        for entry in item.evidence_changes
    ]
    stages = [(entry.name, entry.change, entry.before, entry.after) for entry in item.stage_changes]
    checks = [(entry.name, entry.before, entry.after, entry.detail) for entry in item.check_changes]
    findings = [
        (
            f"{entry.origin} · {entry.rule} · {entry.title}",
            entry.change,
            entry.before_fingerprint or "—",
            entry.after_fingerprint or "—",
            entry.explanation,
        )
        for entry in item.finding_changes
    ]
    artifacts = [
        (
            entry.id,
            entry.change,
            "—" if entry.before is None else f"{entry.before.integrity} · {entry.before.path}",
            "—" if entry.after is None else f"{entry.after.integrity} · {entry.after.path}",
        )
        for entry in item.artifact_changes
    ]
    readiness = item.readiness_change
    readiness_rows = [
        (
            "Computed readiness",
            readiness.change,
            _readiness_summary(readiness.before),
            _readiness_summary(readiness.after),
            _readiness_comparison_notice(readiness, schema_version),
        )
    ]
    changed_counts = (
        sum(entry.change != "UNCHANGED" for entry in item.source_changes),
        sum(entry.change != "UNCHANGED" for entry in item.evidence_changes),
        sum(entry.change != "UNCHANGED" for entry in item.stage_changes),
        sum(entry.change not in {"UNCHANGED"} for entry in item.finding_changes),
        sum(entry.change != "UNCHANGED" for entry in item.artifact_changes),
    )
    artifact_comparison_text = (
        "Artifact comparison is available from both selected release manifests."
        if item.artifact_comparison_available is True
        else "Artifact comparison unavailable until both selected release manifests are readable."
        if item.artifact_comparison_available is False
        else "Artifact comparison availability was not recorded in this schema."
    )
    ancestry_text = {
        "ANCESTOR": "Prior recorded commit is an ancestor of the next commit in this checkout.",
        "NOT_ANCESTOR": "Git does not show the prior commit as an ancestor of the next commit.",
        "SAME": "Both points record the same verified commit.",
        "UNKNOWN": "Git could not prove ancestry for both recorded commits.",
    }[item.source_ancestry]
    return f"""<section class="transition"><h2>{escape(item.before)} → {escape(item.after)}</h2>
<p>Source ancestry: <strong>{escape(item.source_ancestry)}</strong>. {escape(ancestry_text)}</p>
<p>{changed_counts[0]} changed source paths · {changed_counts[1]} evidence states ·
{changed_counts[2]} verification stages · {changed_counts[3]} findings ·
{changed_counts[4]} declared release artifacts. {escape(artifact_comparison_text)}</p>
<details><summary>Source changes</summary><table><thead><tr><th>Path</th><th>Change</th>
<th>Before SHA-256</th><th>After SHA-256</th></tr></thead><tbody>{_rows(source, "No source path changes.")}
</tbody></table></details>
<details><summary>Evidence changes</summary><table><thead><tr><th>Area</th><th>Change</th>
<th>Before integrity</th><th>After integrity</th></tr></thead><tbody>{_rows(evidence, "No evidence categories.")}
</tbody></table></details>
<details><summary>Verification stages</summary><table><thead><tr><th>Stage</th><th>Change</th>
<th>Before</th><th>After</th></tr></thead><tbody>{_rows(stages, "No stage records.")}
</tbody></table></details>
<details><summary>Native checks</summary><table><thead><tr><th>Check</th><th>Before</th>
<th>After</th><th>Detail</th></tr></thead><tbody>{_rows(checks, "No native check records.")}
</tbody></table></details>
<details><summary>Findings</summary><table><thead><tr><th>Finding</th><th>Change</th>
<th>Before fingerprint</th><th>After fingerprint</th><th>Explanation</th></tr></thead><tbody>
{_rows(findings, "Finding comparison unavailable because an input report is missing or stale.", 5)}
</tbody></table></details>
<details><summary>Release artifacts</summary><table><thead><tr><th>Artifact</th><th>Change</th>
<th>Before</th><th>After</th></tr></thead><tbody>{_rows(artifacts, "No release artifact records.")}
</tbody></table></details>
<details open><summary>Readiness transition</summary><table><thead><tr><th>Check</th><th>Change</th>
<th>Before</th><th>After</th><th>Issue changes</th></tr></thead><tbody>
{_rows(readiness_rows, "No readiness record.", 5)}</tbody></table></details></section>"""


def render_verification_timeline(root: Path, report: VerificationTimelineReport) -> str:
    """Render the supplied sequence without inventing timestamps or approval."""
    output = Path(report.output_directory)
    points = "".join(
        _point(root, output, index, item) for index, item in enumerate(report.points, 1)
    )
    transitions = "".join(
        _transition(root, output, item, report.schema_version) for item in report.transitions
    )
    return f"""<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Verification timeline · {escape(report.project_id)}</title>
<style>:root{{font:15px/1.5 system-ui;color:#203145;background:#f3f6f9}}*{{box-sizing:border-box}}
body{{margin:0}}main{{max-width:1280px;margin:auto;padding:36px 20px 65px}}h1{{font-size:2.2rem}}
.timeline{{list-style:none;padding:0 0 0 22px;border-left:3px solid #8aa9ba;margin:28px 0}}
.point{{position:relative;margin:0 0 26px}}.step{{position:absolute;left:-39px;top:18px;border-radius:50%;
background:#126477;color:white;width:32px;height:32px;text-align:center;padding-top:4px;font-weight:700}}
article,.transition{{background:white;padding:20px;margin:0 0 16px;border:1px solid #d8e1e8;border-radius:12px}}
.tables{{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,360px),1fr));gap:18px}}
table{{border-collapse:collapse;width:100%;margin:8px 0 18px}}th,td{{text-align:left;vertical-align:top;
padding:8px;border-bottom:1px solid #e2e8ee;overflow-wrap:anywhere}}th{{font-weight:650}}code{{font:12px ui-monospace,monospace;
overflow-wrap:anywhere}}details{{margin:14px 0;border-top:1px solid #e2e8ee;padding-top:8px}}
summary{{cursor:pointer;font-weight:650}}small,.muted{{color:#657587}}.issues{{color:#754322}}
a{{color:#126477}}a:focus-visible{{outline:3px solid #318e9c}}</style>
<main><header><h1>Verification timeline · {escape(report.project_id)}</h1>
<p>Points appear in the order explicitly supplied to the CLI or MCP tool. No dates or revision order
are inferred. Recorded results are historical evidence; missing, stale, unavailable, and NOT_RUN
states remain distinct. This view does not rerun checks or grant engineering, release, or manufacturing
approval.</p><p><a href="timeline.json">Structured timeline</a></p></header>
<ol class="timeline">{points}</ol><h2>Changes between adjacent points</h2>{transitions}
</main></html>"""
