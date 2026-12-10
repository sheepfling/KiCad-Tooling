"""Export selected historical findings and attributed notes into one offline packet."""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from types import MappingProxyType
from uuid import uuid4

from .artifact_access import read_regular_bytes
from .contracts import parse_model_text, write_model
from .evidence import digest_bytes
from .findings_view_evidence import verified_findings_drawing
from .findings_view_models import finding_fingerprint
from .model_primitives import Digest, RepositoryPath
from .project_source_access import project_owned_source_path
from .project_source_identity import current_project_source_identity
from .report_receipt_access import (
    bind_report_receipt_directory,
    selected_report_receipt_path,
)
from .review_handoff_html import render_review_handoff
from .review_handoff_models import (
    HandoffCurrentSourceIdentity,
    HandoffEvidenceLink,
    HandoffFinding,
    HandoffNote,
    HandoffSnapshot,
    ReviewerNotesFile,
    ReviewHandoffReport,
    SnapshotRole,
    classify_handoff_notes,
)
from .source_bound_receipt_publication import staged_source_bound_receipt
from .source_state_models import CurrentProjectSourceIdentity, freeze_path_digest_inventory
from .verification_history_evidence import load_snapshot
from .verification_history_snapshot_models import SavedSnapshot


@dataclass(frozen=True, slots=True)
class _Input:
    baseline: SavedSnapshot
    candidate: SavedSnapshot
    notes_path: Path
    notes_sha256: str
    notes_bytes: bytes
    notes: ReviewerNotesFile
    current_source: CurrentProjectSourceIdentity


@dataclass(frozen=True, slots=True)
class HandoffEvidenceCapture:
    """One snapshot's retained bytes, source links, and any unavailable evidence."""

    snapshot: SnapshotRole
    packet_files: Mapping[RepositoryPath, bytes]
    links: tuple[HandoffEvidenceLink, ...]
    issues: tuple[str, ...]

    def __post_init__(self) -> None:
        packet_files = dict(self.packet_files)
        links = tuple(self.links)
        issues = tuple(self.issues)
        linked_paths = tuple(link.packet_file for link in links)
        if len(linked_paths) != len(set(linked_paths)) or set(linked_paths) != set(packet_files):
            raise ValueError("Handoff evidence files and source links must match exactly")
        if any(link.snapshot != self.snapshot for link in links):
            raise ValueError("Handoff evidence link belongs to a different snapshot")
        if any(digest_bytes(packet_files[link.packet_file]) != link.sha256 for link in links):
            raise ValueError("Handoff evidence bytes differ from their source-link digest")
        object.__setattr__(self, "packet_files", MappingProxyType(packet_files))
        object.__setattr__(self, "links", links)
        object.__setattr__(self, "issues", issues)


@dataclass(frozen=True, slots=True)
class ReviewHandoffFreshnessEvidence:
    """Captured source and receipt evidence that must remain current until publication."""

    root: Path
    project_id: str
    baseline: Path
    candidate: Path
    notes: Path
    inputs: _Input
    baseline_evidence: HandoffEvidenceCapture
    candidate_evidence: HandoffEvidenceCapture

    def verify(self) -> None:
        """Reject a handoff if its selected source, notes, or receipts changed."""
        if (
            _read_input(self.root, self.project_id, self.baseline, self.candidate, self.notes)
            != self.inputs
        ):
            raise ValueError("Selected source or reviewer notes changed during handoff export")
        if _evidence_bytes(self.root, "baseline", self.inputs.baseline) != self.baseline_evidence:
            raise ValueError("Baseline handoff evidence changed during export")
        if (
            _evidence_bytes(self.root, "candidate", self.inputs.candidate)
            != self.candidate_evidence
        ):
            raise ValueError("Candidate handoff evidence changed during export")


def _read_input(
    root: Path, project_id: str, baseline: Path, candidate: Path, notes: Path
) -> _Input:
    current = current_project_source_identity(root, project_id)
    old = load_snapshot(
        root,
        project_id,
        baseline,
        current,
    )
    new = load_snapshot(
        root,
        project_id,
        candidate,
        current,
    )
    if old.identity.overview == new.identity.overview:
        raise ValueError("Select two different overview receipts")
    path = project_owned_source_path(root, project_id, notes, ".json").absolute_path
    raw, _ = read_regular_bytes(path, maximum=1024 * 1024)
    parsed = parse_model_text(raw.decode("utf-8"), ReviewerNotesFile)
    if parsed.project_id != project_id:
        raise ValueError("Reviewer notes identify a different project")
    return _Input(
        baseline=old,
        candidate=new,
        notes_path=path,
        notes_sha256=digest_bytes(raw),
        notes_bytes=raw,
        notes=parsed,
        current_source=current,
    )


def _fingerprints(selected: tuple[str, ...]) -> tuple[str, ...]:
    if not 1 <= len(selected) <= 100:
        raise ValueError("Select 1 to 100 finding fingerprints")
    if len(set(selected)) != len(selected) or any(
        re.fullmatch(r"[a-f0-9]{64}", value) is None for value in selected
    ):
        raise ValueError("Finding fingerprints must be unique lowercase SHA-256 values")
    return selected


def _snapshot(
    role: SnapshotRole,
    saved: SavedSnapshot,
    selected: tuple[str, ...],
) -> tuple[HandoffSnapshot, tuple[HandoffFinding, ...]]:
    evidence = next(item for item in saved.evidence if item.kind == "findings")
    report = saved.findings
    issues = list(evidence.issues)
    records: list[HandoffFinding] = []
    if report is not None:
        seen: set[str] = set()
        for finding in report.findings:
            fingerprint = finding_fingerprint(finding)
            if fingerprint in seen:
                raise ValueError(f"{role} findings repeat fingerprint {fingerprint}")
            seen.add(fingerprint)
            if fingerprint in selected:
                records.append(
                    HandoffFinding(snapshot=role, fingerprint=fingerprint, finding=finding)
                )
        for fingerprint in selected:
            if fingerprint not in seen:
                issues.append(f"Selected finding {fingerprint} is absent from {role}.")
    else:
        issues.append(f"{role} findings receipt is unavailable; selected findings cannot be shown.")
    return (
        HandoffSnapshot(
            snapshot=role,
            identity=saved.identity,
            findings_receipt=evidence.selected_path,
            findings_receipt_sha256=evidence.report_sha256,
            findings_integrity=evidence.integrity,
            issues=tuple(issues),
        ),
        tuple(records),
    )


def _notes(
    authored: ReviewerNotesFile,
    baseline: HandoffSnapshot,
    candidate: HandoffSnapshot,
    findings: tuple[HandoffFinding, ...],
    selected: tuple[str, ...],
) -> tuple[HandoffNote, ...]:
    return classify_handoff_notes(
        authored.notes,
        baseline,
        candidate,
        findings,
        selected,
    )


def _evidence_bytes(root: Path, role: SnapshotRole, saved: SavedSnapshot) -> HandoffEvidenceCapture:
    files: dict[RepositoryPath, bytes] = {}
    links: list[HandoffEvidenceLink] = []
    issues: list[str] = []

    def copy(source: Path, name: str, expected: str) -> None:
        try:
            raw, _ = read_regular_bytes(source, maximum=32 * 1024 * 1024)
            if digest_bytes(raw) != expected:
                raise ValueError("digest mismatch")
        except (OSError, ValueError) as exc:
            issues.append(f"Evidence changed or is missing: {source.relative_to(root)} ({exc})")
            return
        link = HandoffEvidenceLink(
            snapshot=role,
            source_path=source.relative_to(root).as_posix(),
            packet_file=f"{role}/{name}",
            sha256=expected,
        )
        files[link.packet_file] = raw
        links.append(link)

    overview = selected_report_receipt_path(root, Path(saved.identity.overview), "overview.json")
    copy(overview, "overview.json", saved.identity.overview_sha256)
    evidence = next(item for item in saved.evidence if item.kind == "findings")
    if saved.findings is None or evidence.selected_path is None or evidence.report_sha256 is None:
        return HandoffEvidenceCapture(role, files, tuple(links), tuple(issues))
    report_path = selected_report_receipt_path(root, Path(evidence.selected_path), "review.json")
    if not bind_report_receipt_directory(
        root, saved.findings.output_directory, report_path.parent
    ).matches:
        issues.append(f"{role} findings output directory differs from its selected receipt.")
        return HandoffEvidenceCapture(role, files, tuple(links), tuple(issues))
    copy(report_path, "review.json", evidence.report_sha256)
    for drawing in saved.findings.drawings:
        name = drawing.file
        try:
            verified_findings_drawing(root, report_path, drawing, saved.findings)
        except (OSError, ValueError) as exc:
            issues.append(f"{role} drawing is missing or cannot be safely retained: {name} ({exc})")
            continue
        copy(report_path.parent / name, name, drawing.sha256)
    return HandoffEvidenceCapture(role, files, tuple(links), tuple(issues))


def export_review_handoff(
    root: Path,
    project_id: str,
    baseline: Path,
    candidate: Path,
    notes: Path,
    fingerprints: tuple[str, ...],
    output: Path | None = None,
) -> ReviewHandoffReport:
    """Package exact selected evidence without writing reviewer decisions to project source."""
    root = root.resolve()
    selected = _fingerprints(fingerprints)
    inputs = _read_input(root, project_id, baseline, candidate, notes)
    old_snapshot, old_findings = _snapshot("baseline", inputs.baseline, selected)
    new_snapshot, new_findings = _snapshot("candidate", inputs.candidate, selected)
    findings = (*old_findings, *new_findings)
    note_rows = _notes(inputs.notes, old_snapshot, new_snapshot, findings, selected)
    old_evidence = _evidence_bytes(root, "baseline", inputs.baseline)
    new_evidence = _evidence_bytes(root, "candidate", inputs.candidate)

    freshness = ReviewHandoffFreshnessEvidence(
        root=root,
        project_id=project_id,
        baseline=baseline,
        candidate=candidate,
        notes=notes,
        inputs=inputs,
        baseline_evidence=old_evidence,
        candidate_evidence=new_evidence,
    )
    freshness.verify()
    target = output or Path("build/review-handoff") / f"{project_id}-{uuid4().hex[:12]}"
    with staged_source_bound_receipt(freshness, project_id, target) as publication:
        directory = publication.staging_directory
        files: dict[RepositoryPath, Digest] = {}
        for name, raw in {
            **old_evidence.packet_files,
            **new_evidence.packet_files,
            "notes.json": inputs.notes_bytes,
        }.items():
            destination = directory / name
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(raw)
            files[name] = digest_bytes(raw)
        report = ReviewHandoffReport(
            project_id=project_id,
            current_source_identity=HandoffCurrentSourceIdentity(
                source_hashes=inputs.current_source.source_hashes,
                project_manifest_sha256=inputs.current_source.project_manifest_sha256,
            ),
            requested_fingerprints=selected,
            baseline=old_snapshot,
            candidate=new_snapshot,
            findings=findings,
            notes_path=inputs.notes_path.relative_to(root).as_posix(),
            notes_sha256=inputs.notes_sha256,
            notes=note_rows,
            evidence_links=(*old_evidence.links, *new_evidence.links),
            issues=(*old_evidence.issues, *new_evidence.issues),
            output_directory=str(publication.output_directory),
        )
        (directory / "index.html").write_text(render_review_handoff(report), encoding="utf-8")
        files["index.html"] = digest_bytes((directory / "index.html").read_bytes())
        report = report.model_copy(update={"artifacts_sha256": freeze_path_digest_inventory(files)})
        write_model(directory / "handoff.json", report)
    return report
