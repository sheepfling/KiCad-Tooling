"""Offline, escaped tables for two selected verification snapshots."""

from __future__ import annotations

from html import escape
from pathlib import Path
from urllib.parse import quote

from .contracts import relative_path_from, repo_path
from .release_approval_presentation import render_release_approval_summary
from .verification_history_models import (
    HistoryArtifact,
    HistoryEvidence,
    HistoryReadiness,
    HistoryRelease,
    HistorySnapshot,
    VerificationHistoryReport,
    readiness_check_values,
    readiness_issue_code_comparison_blocker_message,
    readiness_issue_code_comparison_blockers,
    release_artifact_comparison_available,
    release_manifest_comparison_available,
)


def _href(root: Path, output: Path, path: str) -> str:
    target = repo_path(root, path)
    return escape(quote(relative_path_from(target, output).as_posix(), safe="/.-_"), quote=True)


def _snapshot(
    root: Path, output: Path, title: str, snapshot: HistorySnapshot, release: HistoryRelease
) -> str:
    issues = "".join(f"<li>{escape(item)}</li>" for item in (*snapshot.issues, *release.issues))
    release_text = (
        f"{escape(release.release_id or 'unknown')} · "
        f"commit relation {escape(release.source_relation)}"
        if release.manifest is not None
        else "No release manifest selected"
    )
    approval_text = render_release_approval_summary(release.status, release.approval)
    catalog = (
        f"{escape(snapshot.toolchains_catalog_relation)} · "
        f"<code>{escape(snapshot.toolchains_catalog_source.path)}</code> · "
        f"SHA-256 <code>{snapshot.toolchains_catalog_source.sha256}</code>"
        if snapshot.toolchains_catalog_source is not None
        else f"{escape(snapshot.toolchains_catalog_relation)} · identity unavailable"
    )
    return (
        '<article class="card">'
        f"<h2>{escape(title)}</h2>"
        f'<p><a href="{_href(root, output, snapshot.overview)}">Selected overview</a> · '
        f"SHA-256 <code>{snapshot.overview_sha256}</code></p>"
        f"<p>Source: <strong>{escape(snapshot.source_relation)}</strong> · "
        f"{len(snapshot.source_hashes)} files · inventory <code>{snapshot.source_fingerprint}</code></p>"
        f"<p>Recorded commit: <code>{escape(snapshot.source_commit or 'unknown')}</code></p>"
        f"<p>Project manifest SHA-256: <code>{snapshot.project_manifest_sha256}</code></p>"
        f"<p>Toolchain catalog: {catalog}</p>"
        f"<p>Release manifest: {release_text}</p>"
        f"<p>{approval_text}</p>" + (f"<ul>{issues}</ul>" if issues else "") + "</article>"
    )


def _evidence(item: HistoryEvidence) -> str:
    return (
        f"{escape(item.status)} · captured {escape(item.captured_freshness)} · "
        f"now {escape(item.integrity)}"
        + (f" · <code>{escape(item.selected_path)}</code>" if item.selected_path else "")
        + (f"<small>{escape('; '.join(item.issues))}</small>" if item.issues else "")
    )


def _artifact(item: HistoryArtifact | None) -> str:
    if item is None:
        return "—"
    return (
        f"{escape(item.kind)} · {escape(item.integrity)} · "
        f"<code>{escape(item.path)}</code> · SHA-256 <code>{item.sha256}</code>"
    )


def _readiness(item: HistoryReadiness) -> str:
    checks = readiness_check_values(item)
    check_states = " · ".join(
        f"{label}: {'not recorded' if value is None else 'passed' if value else 'failed'}"
        for label, value in checks
    )
    receipt = f"receipt {item.integrity}" if item.receipt is not None else "no receipt selected"
    details = " · ".join(
        (
            f"computed {item.status}",
            receipt,
            item.checked_on or "date unknown",
            check_states,
        )
    )
    issues = f"<small>{escape('; '.join(item.issues))}</small>" if item.issues else ""
    codes = (
        f"<small>Policy issue codes: {escape(', '.join(item.issue_codes))}</small>"
        if item.issue_codes
        else ""
    )
    receipt_path = f" · <code>{escape(item.receipt)}</code>" if item.receipt else ""
    return f"{escape(details)}{receipt_path}{codes}{issues}"


def _readiness_comparison_notice(report: VerificationHistoryReport) -> str:
    if report.schema_version not in {"5", "6"}:
        return (
            f"Issue-code comparison was not recorded in verification-history schema "
            f"{report.schema_version}; historical deltas are not reconstructed."
        )
    readiness = report.readiness_change
    if readiness.comparison_available:
        return (
            f"Added issue codes: {escape(', '.join(readiness.added_issue_codes) or 'none')}; "
            f"resolved issue codes: {escape(', '.join(readiness.removed_issue_codes) or 'none')}."
        )
    blockers = readiness_issue_code_comparison_blockers(readiness.before, readiness.after)
    reasons = "; ".join(
        readiness_issue_code_comparison_blocker_message(blocker) for blocker in blockers
    )
    return f"Issue-code changes unavailable because {escape(reasons)}."


def _table(title: str, headings: tuple[str, ...], rows: str, empty: str) -> str:
    header = "".join(f"<th>{escape(item)}</th>" for item in headings)
    body = rows or f'<tr><td colspan="{len(headings)}" class="muted">{escape(empty)}</td></tr>'
    return (
        f"<section><h2>{escape(title)}</h2><div class='scroll'><table>"
        f"<thead><tr>{header}</tr></thead><tbody>{body}</tbody></table></div></section>"
    )


def render_verification_history(root: Path, report: VerificationHistoryReport) -> str:
    """Render a static review page without implying a historical check is current."""
    output = Path(report.output_directory)
    evidence_rows = "".join(
        f"<tr><th>{escape(item.kind)}</th><td>{escape(item.change)}</td>"
        f"<td>{_evidence(item.before)}</td><td>{_evidence(item.after)}</td></tr>"
        for item in report.evidence_changes
    )
    source_rows = "".join(
        f"<tr><th><code>{escape(item.path)}</code></th><td>{escape(item.change)}</td>"
        f"<td><code>{item.before_sha256 or '—'}</code></td>"
        f"<td><code>{item.after_sha256 or '—'}</code></td></tr>"
        for item in report.source_changes
        if item.change != "UNCHANGED"
    )
    check_rows = "".join(
        f"<tr><th>{escape(item.name)}</th><td>{escape(item.before)}</td>"
        f"<td>{escape(item.after)}</td><td>{escape(item.detail)}</td></tr>"
        for item in report.check_changes
    )
    stage_rows = "".join(
        f"<tr><th>{escape(item.name)}</th><td>{escape(item.change)}</td>"
        f"<td>{escape(item.before)}</td><td>{escape(item.after)}</td></tr>"
        for item in report.stage_changes
    )
    finding_rows = "".join(
        f"<tr><th>{escape(item.origin)} · {escape(item.rule)} · {escape(item.title)}</th>"
        f"<td>{escape(item.change)}</td>"
        f"<td><code>{item.before_fingerprint or '—'}</code></td>"
        f"<td><code>{item.after_fingerprint or '—'}</code></td>"
        f"<td>{escape(item.explanation)}</td></tr>"
        for item in report.finding_changes
    )
    artifact_comparison_available = report.artifact_comparison_available
    if artifact_comparison_available is None:
        artifact_comparison_available = release_artifact_comparison_available(
            report.baseline_release,
            report.candidate_release,
        )
    artifact_rows = "".join(
        f"<tr><th>{escape(item.id)}</th><td>{escape(item.change)}</td>"
        f"<td>{_artifact(item.before)}</td><td>{_artifact(item.after)}</td></tr>"
        for item in report.artifact_changes
        if artifact_comparison_available
    )
    artifact_empty = (
        "Artifact comparison unavailable until both selected release manifests are readable."
        if not artifact_comparison_available
        else "Both selected release manifests declare no artifacts."
    )
    readiness = report.readiness_change
    readiness_rows = (
        f"<tr><th>Computed release check</th><td>{escape(readiness.change)}</td>"
        f"<td>{_readiness(readiness.before)}</td><td>{_readiness(readiness.after)}</td></tr>"
    )
    approval_change = report.release_approval_change
    if approval_change is None:
        approval_rows = (
            '<tr><td colspan="4" class="muted">'
            "Approval comparison is unavailable in this historical report schema."
            "</td></tr>"
        )
    else:
        approval_comparison_available = approval_change.comparison_available
        if approval_comparison_available is None:
            approval_comparison_available = release_manifest_comparison_available(
                report.baseline_release,
                report.candidate_release,
            )
        status_delta = (
            approval_change.status_change
            if approval_comparison_available and approval_change.status_change is not None
            else "UNAVAILABLE"
        )
        approval_delta = (
            approval_change.approval_change
            if approval_comparison_available and approval_change.approval_change is not None
            else "UNAVAILABLE"
        )
        approval_notice = (
            '<tr><td colspan="4" class="muted">'
            "Approval comparison unavailable until both selected release manifests are readable."
            "</td></tr>"
            if not approval_comparison_available
            else ""
        )
        before_approval = render_release_approval_summary(
            approval_change.before_status,
            approval_change.before_approval,
            approval_change.identity_authentication,
            include_status=False,
            include_identity_authentication=False,
        )
        after_approval = render_release_approval_summary(
            approval_change.after_status,
            approval_change.after_approval,
            approval_change.identity_authentication,
            include_status=False,
            include_identity_authentication=False,
        )
        identity_state = escape(approval_change.identity_authentication)
        approval_rows = (
            f"{approval_notice}"
            f"<tr><th>Manifest-authored status</th><td>{escape(status_delta)}</td>"
            f"<td>{escape(approval_change.before_status)}</td>"
            f"<td>{escape(approval_change.after_status)}</td></tr>"
            f"<tr><th>Named approval record</th><td>{escape(approval_delta)}</td>"
            f"<td>{before_approval}</td><td>{after_approval}</td></tr>"
            f"<tr><th>Identity authentication</th><td>{identity_state}</td>"
            f"<td>{identity_state}</td><td>{identity_state}</td></tr>"
        )
    catalog_change = report.toolchains_catalog_change
    catalog_before = (
        f"{escape(catalog_change.before_relation)} · "
        f"<code>{escape(catalog_change.before_source.path)}</code> · "
        f"<code>{catalog_change.before_source.sha256}</code>"
        if catalog_change.before_source is not None
        else f"{escape(catalog_change.before_relation)} · identity unavailable"
    )
    catalog_after = (
        f"{escape(catalog_change.after_relation)} · "
        f"<code>{escape(catalog_change.after_source.path)}</code> · "
        f"<code>{catalog_change.after_source.sha256}</code>"
        if catalog_change.after_source is not None
        else f"{escape(catalog_change.after_relation)} · identity unavailable"
    )
    catalog_rows = (
        f"<tr><th>Selected toolchain catalog</th><td>{escape(catalog_change.change)}</td>"
        f"<td>{catalog_before}</td><td>{catalog_after}</td></tr>"
    )
    readiness_delta = _readiness_comparison_notice(report)
    missing_findings = next(item for item in report.evidence_changes if item.kind == "findings")
    finding_empty = (
        "Finding comparison unavailable because one selected findings receipt is missing, stale, or not selected."
        if missing_findings.before.integrity != "CURRENT"
        or missing_findings.after.integrity != "CURRENT"
        else "No findings in either selected receipt."
    )
    return f"""<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Verification history · {escape(report.project_id)}</title>
<style>:root{{font:15px/1.5 system-ui;color:#203145;background:#f3f6f9}}*{{box-sizing:border-box}}
body{{margin:0}}main{{max-width:1250px;margin:auto;padding:36px 20px 65px}}h1{{font-size:2.2rem}}
section,.card{{background:white;padding:20px;margin:16px 0;border:1px solid #d8e1e8;border-radius:12px}}
.grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,420px),1fr));gap:16px}}
.grid .card{{margin:0}}table{{border-collapse:collapse;width:100%}}th,td{{text-align:left;vertical-align:top;
padding:10px;border-bottom:1px solid #e2e8ee;min-width:120px}}th{{font-weight:650}}.scroll{{overflow:auto}}
code{{font:12px ui-monospace,monospace;overflow-wrap:anywhere}}td,li,p{{overflow-wrap:anywhere}}
small{{display:block;color:#667888}}.muted{{color:#657587}}a{{color:#126477}}a:focus-visible{{outline:3px solid #318e9c}}
</style><main><header><h1>Verification history · {escape(report.project_id)}</h1>
<p>Two explicitly selected saved overviews. CURRENT describes the live checkout at export time;
HISTORICAL does not apply to the live source. Saved check results are not rerun here.</p>
<p><a href="history.json">Structured comparison</a> · Review only; no engineering or release approval.</p>
</header><div class="grid">
{_snapshot(root, output, "Baseline", report.baseline, report.baseline_release)}
{_snapshot(root, output, "Candidate", report.candidate, report.candidate_release)}</div>
{_table("Selected evidence", ("Area", "Change", "Baseline", "Candidate"), evidence_rows, "No evidence selected.")}
{_table("Changed source bytes", ("Path", "Change", "Baseline SHA-256", "Candidate SHA-256"), source_rows, "Source inventories match.")}
{_table("Toolchain catalog provenance", ("Source", "Change", "Baseline", "Candidate"), catalog_rows, "Catalog identity unavailable.")}
{_table("Native checks", ("Check", "Baseline", "Candidate", "Detail"), check_rows, "No native checks are available in either selected snapshot.")}
{_table("Verification stages", ("Stage", "Change", "Baseline", "Candidate"), stage_rows, "No verification summary was selected.")}
{_table("Findings", ("Finding", "Change", "Baseline fingerprint", "Candidate fingerprint", "Explanation"), finding_rows, finding_empty)}
{_table("Declared release artifacts", ("Artifact ID", "Change", "Baseline", "Candidate"), artifact_rows, artifact_empty)}
{_table("Manifest-authored approval", ("Record", "Change", "Baseline", "Candidate"), approval_rows, "No approval record was selected.")}
{_table("Release readiness", ("Check", "Change", "Baseline", "Candidate"), readiness_rows, "No readiness checks were selected.")}
<p>{readiness_delta}</p>
<p class="muted">A missing or changed findings report does not mean a finding was resolved.
Saved readiness outcomes are historical computed checks. A stale or missing receipt does not imply improvement.
Release manifests and their artifact availability are displayed separately from approval and packaging.</p>
</main></html>"""
