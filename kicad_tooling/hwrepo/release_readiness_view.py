"""Capture a computed release check with its selected manifest and input bytes."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from datetime import UTC, date, datetime
from html import escape
from pathlib import Path
from types import MappingProxyType
from urllib.parse import quote
from uuid import uuid4

from ..git import git_output
from .artifact_access import read_regular_bytes
from .contracts import parse_model_text, relative_path_from, repo_path, write_model
from .evidence import digest
from .model_primitives import Digest, GitCommit
from .release import check
from .release_approval_presentation import render_release_approval_summary
from .release_artifact_inputs import capture_release_artifact_inventory
from .release_contract_models import ReleaseManifest
from .release_readiness_view_models import ReleaseDependencyInventory, ReleaseReadinessViewReport
from .repository import checkout_input_hashes
from .source_bound_receipt_publication import staged_source_bound_receipt
from .source_state_models import SourceHashInventory


def declared_file_hashes(root: Path, manifest: ReleaseManifest) -> ReleaseDependencyInventory:
    """Record manifest inputs and nested artifacts from typed evidence reports."""
    capture = capture_release_artifact_inventory(root, manifest)
    return ReleaseDependencyInventory(
        declared_files_sha256=capture.files_sha256,
        artifact_enumeration_complete=capture.artifact_enumeration_complete,
        evidence_references_match=capture.evidence_references_match,
        report_artifact_digests_match=capture.report_artifact_digests_match,
    )


@dataclass(frozen=True, slots=True)
class ReleaseReadinessFreshnessEvidence:
    """Captured readiness inputs that must remain current through receipt publication."""

    root: Path
    manifest_path: Path
    manifest: ReleaseManifest
    manifest_sha256: Digest
    source_commit: GitCommit
    source_stable: bool
    source_hashes: SourceHashInventory
    dependency_inventory: ReleaseDependencyInventory

    def verify(self) -> None:
        """Recheck stable captures; unstable evaluations remain explicitly reportable."""
        if not self.source_stable:
            return
        content, _ = read_regular_bytes(self.manifest_path, maximum=16 * 1024 * 1024)
        if hashlib.sha256(content).hexdigest() != self.manifest_sha256:
            raise ValueError("Selected release manifest changed during readiness view publication")
        if checkout_input_hashes(self.root) != self.source_hashes:
            raise ValueError("Release source inputs changed during readiness view publication")
        if declared_file_hashes(self.root, self.manifest) != self.dependency_inventory:
            raise ValueError("Release artifact inventory changed during readiness view publication")
        if git_output(self.root, "rev-parse", "HEAD") != self.source_commit:
            raise ValueError("Source commit changed during readiness view publication")


def _render(root: Path, report: ReleaseReadinessViewReport) -> str:
    directory = Path(report.output_directory)
    manifest_link = escape(
        quote(
            relative_path_from(repo_path(root, report.manifest), directory).as_posix(), safe="/.-_"
        ),
        quote=True,
    )
    rows = (
        "".join(
            f"<tr><td>{escape(item.code)}</td><td>{escape(item.location)}</td>"
            f"<td>{escape(item.message)}</td></tr>"
            for item in report.readiness.issues
        )
        or '<tr><td colspan="3">No policy issues were reported.</td></tr>'
    )
    approval_summary = render_release_approval_summary(
        report.manifest_status,
        report.approval,
        report.approval_identity_authentication,
    )
    return f"""<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Release readiness · {escape(report.readiness.release_id)}</title>
<style>:root{{font:15px/1.5 system-ui;color:#203145;background:#f3f6f9}}
body{{max-width:1100px;margin:32px auto;padding:0 20px}}main{{background:white;padding:24px;border:1px solid #d8e1e8;border-radius:12px}}
table{{border-collapse:collapse;width:100%}}th,td{{text-align:left;vertical-align:top;padding:10px;border-bottom:1px solid #e2e8ee}}
code{{overflow-wrap:anywhere}}a{{color:#126477}}a:focus-visible{{outline:3px solid #318e9c}}
</style><main><h1>Release readiness · {escape(report.readiness.release_id)}</h1>
<p>Computed {escape(report.checked_on.isoformat())}: <strong>{escape(report.readiness.status)}</strong> ·
{len(report.readiness.issues)} issues · source stable: {str(report.source_stable).lower()} ·
evidence artifact inventory complete: {str(report.dependency_inventory_complete).lower()} ·
evidence references match: {str(report.evidence_references_match).lower()} ·
report artifact digests match: {str(report.report_artifact_digests_match).lower()}.</p>
<p><a href="{manifest_link}">Selected release manifest</a> · SHA-256
<code>{report.manifest_sha256}</code></p>
<p>{approval_summary}</p>
<p>Checked source commit: <code>{report.source_commit}</code>. This saved result applies to
the captured inputs; it does not authorize a build, approval, package, or publication.</p>
<p><a href="readiness.json">Structured receipt</a></p>
<h2>Policy issues</h2><table><thead><tr><th>Code</th><th>Location</th><th>Message</th></tr></thead>
<tbody>{rows}</tbody></table></main></html>"""


def capture_release_readiness(
    root: Path,
    manifest_path: Path,
    output: Path | None = None,
    *,
    today: date | None = None,
) -> ReleaseReadinessViewReport:
    """Retain a check outcome, including failures, without granting release authority."""
    root = root.resolve()
    requested = manifest_path.relative_to(root) if manifest_path.is_absolute() else manifest_path
    path = repo_path(root, requested.as_posix())
    content, _ = read_regular_bytes(path, maximum=16 * 1024 * 1024)
    manifest = parse_model_text(content.decode("utf-8"), ReleaseManifest)
    source_hashes = checkout_input_hashes(root)
    dependency_inventory = declared_file_hashes(root, manifest)
    commit = git_output(root, "rev-parse", "HEAD")
    checked_on = today or datetime.now(UTC).date()
    readiness = check(root, manifest, checked_on)
    end_dependency_inventory = declared_file_hashes(root, manifest)
    source_stable = (
        source_hashes == checkout_input_hashes(root)
        and dependency_inventory.declared_files_sha256
        == end_dependency_inventory.declared_files_sha256
        and dependency_inventory.artifact_enumeration_complete
        == end_dependency_inventory.artifact_enumeration_complete
        and dependency_inventory.evidence_references_match
        == end_dependency_inventory.evidence_references_match
        and dependency_inventory.report_artifact_digests_match
        == end_dependency_inventory.report_artifact_digests_match
        and commit == git_output(root, "rev-parse", "HEAD")
        and hashlib.sha256(content).hexdigest() == digest(path)
    )
    freshness = ReleaseReadinessFreshnessEvidence(
        root=root,
        manifest_path=path,
        manifest=manifest,
        manifest_sha256=hashlib.sha256(content).hexdigest(),
        source_commit=commit,
        source_stable=source_stable,
        source_hashes=source_hashes,
        dependency_inventory=dependency_inventory,
    )
    freshness.verify()
    target = (
        output or Path("build/release-readiness-view") / f"{manifest.release_id}-{uuid4().hex[:12]}"
    )
    with staged_source_bound_receipt(freshness, manifest.release_id, target) as publication:
        report = ReleaseReadinessViewReport(
            schema_version="4",
            manifest=requested.as_posix(),
            manifest_release_id=manifest.release_id,
            manifest_sha256=freshness.manifest_sha256,
            manifest_status=manifest.status,
            approval=manifest.approval,
            source_commit=commit,
            source_stable=source_stable,
            dependency_inventory_complete=dependency_inventory.artifact_enumeration_complete,
            evidence_references_match=dependency_inventory.evidence_references_match,
            report_artifact_digests_match=dependency_inventory.report_artifact_digests_match,
            checked_on=checked_on,
            source_hashes=source_hashes,
            declared_files_sha256=dependency_inventory.declared_files_sha256,
            readiness=readiness,
            output_directory=str(publication.output_directory),
        )
        index = publication.staging_directory / "index.html"
        index.write_text(_render(root, report), encoding="utf-8")
        report = report.model_copy(
            update={"artifacts_sha256": MappingProxyType({"index.html": digest(index)})}
        )
        write_model(publication.staging_directory / "readiness.json", report)
    return report
