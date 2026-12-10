"""Read saved overview, check, finding, and release evidence for history review."""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import TypeAlias

from .artifact_access import read_regular_bytes
from .contracts import parse_model_text, repo_path
from .evidence import digest
from .findings_view_models import FindingsViewReport
from .model_primitives import Digest
from .native_project_validation_models import ValidationSummary
from .project_configuration_sources import capture_project_configuration_by_id
from .project_source_identity import project_source_relation
from .project_verification_report_models import ProjectVerificationReport
from .release_contract_models import ReleaseManifest
from .report_receipt_access import (
    bind_report_receipt_directory,
    read_report_receipt,
    selected_report_receipt_path,
)
from .review_overview_models import OverviewItem, ReviewOverviewReport
from .schematic_geometry_source import source_tree_sha256
from .source_state_models import CurrentProjectSourceIdentity
from .verification_history_models import (
    HistoryArtifact,
    HistoryEvidence,
    HistoryRelease,
    HistorySnapshot,
)
from .verification_history_snapshot_models import SavedSnapshot
from .verification_history_verification import recheck_verification

HistoryReceiptModel: TypeAlias = ValidationSummary | FindingsViewReport | ProjectVerificationReport


def _relative(root: Path, requested: Path) -> str:
    try:
        relative = requested.relative_to(root) if requested.is_absolute() else requested
    except ValueError as exc:
        raise ValueError("Select a path inside this project checkout") from exc
    return relative.as_posix()


def _read_selected_receipt(path: Path, kind: str) -> tuple[HistoryReceiptModel, Digest] | None:
    if kind == "native":
        receipt = read_report_receipt(path, ValidationSummary)
    elif kind == "findings":
        receipt = read_report_receipt(path, FindingsViewReport)
    elif kind == "verification":
        receipt = read_report_receipt(path, ProjectVerificationReport)
    else:
        return None
    return receipt.report, receipt.sha256


def _item(root: Path, item: OverviewItem) -> tuple[HistoryEvidence, HistoryReceiptModel | None]:
    if item.selected_path is None:
        return (
            HistoryEvidence(
                kind=item.kind,
                status="NOT_RUN",
                captured_freshness=item.freshness,
                integrity="NOT_SELECTED",
            ),
            None,
        )
    path = selected_report_receipt_path(
        root, Path(item.selected_path), Path(item.selected_path).name
    )
    state = "MISSING" if not path.is_file() else "CURRENT"
    issues: list[str] = list(item.issues)
    parsed: HistoryReceiptModel | None = None
    if state == "CURRENT":
        try:
            if item.report_sha256 is None:
                state = "STALE"
                issues.append("Selected receipt no longer matches the overview hash.")
            else:
                receipt = _read_selected_receipt(path, item.kind)
                if receipt is not None:
                    parsed_report, parsed_sha256 = receipt
                    if parsed_sha256 != item.report_sha256:
                        state = "STALE"
                        issues.append("Selected receipt no longer matches the overview hash.")
                    else:
                        parsed = parsed_report
        except (OSError, ValueError, TypeError) as exc:
            state = "UNAVAILABLE"
            issues.append(f"Selected receipt is unavailable: {exc}")
    if state == "CURRENT" and item.freshness in {"STALE", "UNAVAILABLE"}:
        state = "STALE"
        issues.append("Receipt was already stale or unavailable when the overview was made.")
    return (
        HistoryEvidence(
            kind=item.kind,
            selected_path=item.selected_path,
            status=item.status,
            captured_freshness=item.freshness,
            integrity=state,
            report_sha256=item.report_sha256,
            issues=tuple(issues),
        ),
        parsed if state == "CURRENT" else None,
    )


def load_snapshot(
    root: Path,
    project_id: str,
    requested: Path,
    source_identity: CurrentProjectSourceIdentity,
) -> SavedSnapshot:
    configuration_sources = capture_project_configuration_by_id(root, project_id)
    path = selected_report_receipt_path(root, requested, "overview.json")
    overview_receipt = read_report_receipt(path, ReviewOverviewReport)
    overview = overview_receipt.report
    checksum = overview_receipt.sha256
    if (
        overview.project_id != project_id
        or not bind_report_receipt_directory(root, overview.output_directory, path.parent).matches
    ):
        raise ValueError("Selected overview identifies a different project or output directory")
    if len({item.kind for item in overview.items}) != len(overview.items):
        raise ValueError("Selected overview repeats an evidence category")
    issues: list[str] = []
    captured_catalog_source = overview.toolchains_catalog_source
    catalog_relation = (
        "UNKNOWN"
        if captured_catalog_source is None
        else "CURRENT"
        if captured_catalog_source == configuration_sources.toolchains_catalog_source
        else "HISTORICAL"
    )
    if captured_catalog_source is None:
        issues.append("Overview has no captured toolchain-catalog source identity.")
    index_hash = overview.artifacts_sha256.get("index.html")
    if index_hash is None or not (path.parent / "index.html").is_file():
        issues.append("Overview page is missing or has no saved hash.")
    elif digest(path.parent / "index.html") != index_hash:
        issues.append("Overview page changed after capture.")
    records: list[HistoryEvidence] = []
    native: ValidationSummary | None = None
    findings: FindingsViewReport | None = None
    verification: ProjectVerificationReport | None = None
    for item in overview.items:
        record, parsed = _item(root, item)
        if item.kind == "native" and isinstance(parsed, ValidationSummary):
            native = parsed
            source = parsed.checks.get("source_scope")
            if (
                parsed.project_id != project_id
                or source is None
                or dict(source.source_hashes) != dict(overview.current_source_hashes)
                or dict(item.source_hashes) != dict(overview.current_source_hashes)
            ):
                native = None
                record = record.model_copy(
                    update={
                        "integrity": "STALE",
                        "issues": (
                            *record.issues,
                            "Native project or source scope differs from the overview.",
                        ),
                    }
                )
            elif (
                captured_catalog_source is None
                or parsed.toolchains_catalog_source != captured_catalog_source
            ):
                native = None
                record = record.model_copy(
                    update={
                        "integrity": "STALE",
                        "issues": (
                            *record.issues,
                            "Native toolchain-catalog identity differs from the overview.",
                        ),
                    }
                )
        if item.kind == "findings" and isinstance(parsed, FindingsViewReport):
            findings = parsed
            if (
                parsed.project_id != project_id
                or dict(parsed.source_hashes) != dict(overview.current_source_hashes)
                or dict(item.source_hashes) != dict(overview.current_source_hashes)
            ):
                findings = None
                record = record.model_copy(
                    update={
                        "integrity": "STALE",
                        "issues": (
                            *record.issues,
                            "Findings project or source scope differs from the overview.",
                        ),
                    }
                )
        if item.kind == "verification" and isinstance(parsed, ProjectVerificationReport):
            verification = parsed
            if (
                parsed.project_id != project_id
                or item.selected_path is None
                or not bind_report_receipt_directory(
                    root, parsed.run_directory, root / Path(item.selected_path).parent
                ).matches
            ):
                verification = None
                record = record.model_copy(
                    update={
                        "integrity": "STALE",
                        "issues": (
                            *record.issues,
                            "Verification project or receipt directory differs from the overview.",
                        ),
                    }
                )
            if verification is not None:
                record = recheck_verification(root, item, record)
                if record.integrity != "CURRENT":
                    verification = None
        records.append(record)
    commit = native.checked_commit if native is not None else None
    relation = project_source_relation(
        overview.current_source_hashes,
        overview.project_manifest_sha256,
        source_identity,
    )
    configuration_sources.require_current(root, label="Verification history project configuration")
    return SavedSnapshot(
        identity=HistorySnapshot(
            overview=path.relative_to(root).as_posix(),
            overview_sha256=checksum,
            project_manifest_sha256=overview.project_manifest_sha256,
            source_hashes=overview.current_source_hashes,
            source_fingerprint=source_tree_sha256(overview.current_source_hashes),
            source_relation=relation,
            source_commit=commit,
            toolchains_catalog_source=captured_catalog_source,
            toolchains_catalog_relation=catalog_relation,
            issues=tuple(issues),
        ),
        overview=overview,
        evidence=tuple(records),
        native=native,
        findings=findings,
        verification=verification,
    )


def load_release(
    root: Path, requested: Path | None, snapshot: SavedSnapshot, project_id: str
) -> HistoryRelease:
    if requested is None:
        return HistoryRelease()
    relative = _relative(root, requested)
    path = repo_path(root, relative)
    if not path.exists():
        return HistoryRelease(
            manifest=relative,
            source_relation="UNKNOWN",
            status="MISSING",
            issues=("Selected release manifest is missing.",),
        )
    if not path.is_file():
        return HistoryRelease(
            manifest=relative,
            source_relation="UNKNOWN",
            status="UNAVAILABLE",
            issues=("Selected release manifest is not a regular file.",),
        )
    try:
        content, _ = read_regular_bytes(path, maximum=16 * 1024 * 1024)
        manifest = parse_model_text(content.decode("utf-8"), ReleaseManifest)
    except (OSError, TypeError, ValueError) as exc:
        return HistoryRelease(
            manifest=relative,
            source_relation="UNKNOWN",
            status="UNAVAILABLE",
            issues=(f"Selected release manifest is unavailable: {exc}",),
        )
    checksum = hashlib.sha256(content).hexdigest()
    snapshot_commit = snapshot.identity.git_commit_value
    relation = (
        "UNKNOWN"
        if snapshot_commit is None or project_id not in manifest.projects
        else "MATCHED"
        if manifest.source_commit == snapshot_commit
        else "MISMATCH"
    )
    issues: list[str] = []
    if project_id not in manifest.projects:
        issues.append(
            "Release manifest does not explicitly select this project; product scope is not resolved."
        )
    if snapshot_commit is None:
        issues.append("Snapshot has no Git commit hash to bind this release manifest.")
    elif manifest.source_commit != snapshot_commit:
        issues.append("Release manifest commit differs from selected native snapshot.")
    artifacts: list[HistoryArtifact] = []
    for item in manifest.artifacts:
        try:
            selected = repo_path(root, item.path)
            actual = digest(selected) if selected.is_file() else None
        except (OSError, ValueError):
            actual = None
            integrity = "UNAVAILABLE"
        else:
            integrity = (
                "MISSING" if actual is None else "CURRENT" if actual == item.sha256 else "STALE"
            )
        if integrity == "UNAVAILABLE":
            issues.append(f"Release artifact is unavailable: {item.path}")
        artifacts.append(
            HistoryArtifact(
                id=item.id,
                kind=item.kind.value,
                path=item.path,
                sha256=item.sha256,
                integrity=integrity,
            )
        )
    if len({item.id for item in artifacts}) != len(artifacts):
        raise ValueError("Release manifest repeats an artifact ID")
    return HistoryRelease(
        manifest=relative,
        manifest_sha256=checksum,
        release_id=manifest.release_id,
        source_commit=manifest.source_commit,
        source_relation=relation,
        status=manifest.status.value,
        approval=manifest.approval,
        artifacts=tuple(artifacts),
        issues=tuple(issues),
    )
