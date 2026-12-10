"""Inspect one project verification receipt for the offline overview."""

from __future__ import annotations

from pathlib import Path

from .contracts import repo_path
from .project_verification_report_models import ProjectVerificationReport
from .report_receipt_access import bind_report_receipt_directory, read_report_receipt
from .repository import checkout_input_hashes
from .review_overview_evidence import ReviewContext, artifact_issues, checked_link
from .review_overview_models import OverviewItem, OverviewLink
from .review_overview_result import receipt_result
from .source_state_models import SourceHashInventory
from .verification_receipts import (
    VerificationOutputManifestReadState,
    inspect_verification_output_manifest,
)


def inspect_verification(context: ReviewContext, path: Path) -> OverviewItem:
    receipt = read_report_receipt(path, ProjectVerificationReport)
    report = receipt.report
    checksum = receipt.sha256
    if (
        report.project_id != context.project_id
        or not bind_report_receipt_directory(
            context.root, report.run_directory, path.parent
        ).matches
    ):
        raise ValueError("Verification receipt has a different project or output directory")
    stale: list[str] = []
    unknown: list[str] = []
    links: list[OverviewLink] = []
    source_hashes: SourceHashInventory = {}
    manifest_read = inspect_verification_output_manifest(path.parent, checksum)
    unavailable: tuple[str, ...] = ()
    if manifest_read.status is VerificationOutputManifestReadState.INVALID:
        stale.append("Verification artifact manifest is invalid or does not bind the report.")
        loaded = None
    elif manifest_read.status is VerificationOutputManifestReadState.UNAVAILABLE:
        unavailable = ("Verification artifact manifest could not be read reliably.",)
        loaded = None
    elif manifest_read.status is VerificationOutputManifestReadState.MISSING:
        loaded = None
    else:
        loaded = manifest_read.require_capture()
    if manifest_read.status is VerificationOutputManifestReadState.MISSING and not stale:
        unknown.append("Verification summary has no standalone source hash inventory.")
    if loaded is not None:
        manifest = loaded.manifest
        source_hashes = dict(manifest.source_hashes)
        if not manifest.source_stable:
            stale.append("Repository source changed during verification.")
        try:
            if source_hashes != checkout_input_hashes(context.root):
                stale.append("Repository source differs from the verification run.")
        except (OSError, ValueError):
            unknown.append("Repository source inventory is unavailable.")
        stale.extend(artifact_issues(context, path.parent, manifest.artifact_entries))
        for name in (
            "verification.txt",
            "portable.json",
            "doctor.json",
            "runtime-environment.json",
            "native.json",
            "design-lint.json",
            "electrical.json",
            "diagnosis.json",
        ):
            expected = manifest.artifact_digest(name)
            if expected is not None:
                link = checked_link(context, repo_path(path.parent, name), name, expected)
                if link is not None:
                    links.append(link)
        link = checked_link(context, loaded.path, "Verification hash manifest", loaded.sha256)
        if link is None:
            stale.append("Verification artifact manifest changed or is missing.")
        else:
            links.append(link.model_copy(update={"receipt_bound": False}))
    result = receipt_result(
        context,
        "verification",
        path,
        checksum,
        report.status,
        source_hashes=source_hashes,
        links=tuple(links),
        stale=tuple(stale),
        unknown=tuple(unknown),
        notes=(f"Depth: {report.depth}", *report.next_actions),
    )
    if unavailable and result.freshness != "STALE":
        return result.model_copy(
            update={
                "freshness": "UNAVAILABLE",
                "issues": (*result.issues, *unavailable),
            }
        )
    return result
