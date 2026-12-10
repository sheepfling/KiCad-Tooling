"""Typed reviewer-note scope and portable findings handoff evidence."""

from __future__ import annotations

from collections import defaultdict
from typing import Literal, Self

from pydantic import Field, model_validator

from .findings_view_models import ReviewFinding, finding_fingerprint
from .model_primitives import Digest, Identifier, NonEmptyText, RepositoryPath, StrictModel
from .project_source_identity import project_source_relation
from .source_state_models import (
    CurrentProjectSourceIdentity,
    SerializedPathDigestInventory,
    freeze_path_digest_inventory,
)
from .verification_history_models import EvidenceState, HistorySnapshot

SnapshotRole = Literal["baseline", "candidate"]
NoteAssessment = Literal["observation", "needs_review", "resolved_claim"]
NoteState = Literal["CURRENT", "OUTDATED_RECEIPT", "OUTDATED_FINGERPRINT", "UNAVAILABLE"]


class ReviewerNote(StrictModel):
    id: Identifier
    reviewer: NonEmptyText
    recorded_at: NonEmptyText
    snapshot: SnapshotRole
    overview_sha256: Digest
    finding_fingerprint: Digest
    assessment: NoteAssessment
    text: NonEmptyText


class ReviewerNotesFile(StrictModel):
    schema_version: Literal["1"] = "1"
    project_id: Identifier
    notes: tuple[ReviewerNote, ...]

    @model_validator(mode="after")
    def unique_ids(self) -> ReviewerNotesFile:
        ids = [item.id for item in self.notes]
        if len(ids) != len(set(ids)):
            raise ValueError("Reviewer note IDs must be unique")
        return self


class HandoffFinding(StrictModel):
    snapshot: SnapshotRole
    fingerprint: Digest
    finding: ReviewFinding

    @model_validator(mode="after")
    def fingerprint_matches_finding(self) -> Self:
        if self.fingerprint != finding_fingerprint(self.finding):
            raise ValueError("Handoff finding fingerprint does not match its finding")
        return self


class HandoffNote(StrictModel):
    note: ReviewerNote
    state: NoteState
    conflict: bool = False


class HandoffSnapshot(StrictModel):
    snapshot: SnapshotRole
    identity: HistorySnapshot
    findings_receipt: RepositoryPath | None = None
    findings_receipt_sha256: Digest | None = None
    findings_integrity: EvidenceState
    issues: tuple[NonEmptyText, ...] = ()


class HandoffCurrentSourceIdentity(StrictModel):
    """Retain the exact current-source basis used to classify saved snapshots."""

    project_manifest_sha256: Digest
    source_hashes: SerializedPathDigestInventory

    @model_validator(mode="after")
    def freeze_source_hashes(self) -> HandoffCurrentSourceIdentity:
        object.__setattr__(self, "source_hashes", freeze_path_digest_inventory(self.source_hashes))
        return self

    def as_capture(self) -> CurrentProjectSourceIdentity:
        """Return the shared in-memory identity consumed by route owners."""
        return CurrentProjectSourceIdentity(
            source_hashes=self.source_hashes,
            project_manifest_sha256=self.project_manifest_sha256,
        )


class HandoffEvidenceLink(StrictModel):
    snapshot: SnapshotRole
    source_path: RepositoryPath
    packet_file: RepositoryPath
    sha256: Digest


def classify_handoff_notes(
    authored: tuple[ReviewerNote, ...],
    baseline: HandoffSnapshot,
    candidate: HandoffSnapshot,
    findings: tuple[HandoffFinding, ...],
    selected: tuple[Digest, ...],
) -> tuple[HandoffNote, ...]:
    """Classify note identity and conflicts against the selected receipt evidence."""
    snapshots = {"baseline": baseline, "candidate": candidate}
    available = {(item.snapshot, item.fingerprint) for item in findings}
    records: list[HandoffNote] = []
    for note in authored:
        if note.finding_fingerprint not in selected:
            continue
        snapshot = snapshots[note.snapshot]
        if note.overview_sha256 != snapshot.identity.overview_sha256:
            state = "OUTDATED_RECEIPT"
        elif snapshot.findings_integrity != "CURRENT":
            state = "UNAVAILABLE"
        elif (note.snapshot, note.finding_fingerprint) not in available:
            state = "OUTDATED_FINGERPRINT"
        else:
            state = "CURRENT"
        records.append(HandoffNote(note=note, state=state))
    assessments: dict[tuple[str, str, str], set[str]] = defaultdict(set)
    for record in records:
        if record.state == "CURRENT":
            note = record.note
            assessments[(note.snapshot, note.overview_sha256, note.finding_fingerprint)].add(
                note.assessment
            )
    return tuple(
        record.model_copy(
            update={
                "conflict": record.state == "CURRENT"
                and len(
                    assessments[
                        (
                            record.note.snapshot,
                            record.note.overview_sha256,
                            record.note.finding_fingerprint,
                        )
                    ]
                )
                > 1
            }
        )
        for record in records
    )


class ReviewHandoffReport(StrictModel):
    schema_version: Literal["1"] = "1"
    lane: Literal["REVIEW_HANDOFF"] = "REVIEW_HANDOFF"
    build_authorized: Literal[False] = False
    project_id: Identifier
    current_source_identity: HandoffCurrentSourceIdentity | None = None
    requested_fingerprints: tuple[Digest, ...]
    baseline: HandoffSnapshot
    candidate: HandoffSnapshot
    findings: tuple[HandoffFinding, ...]
    notes_path: RepositoryPath
    notes_sha256: Digest
    notes: tuple[HandoffNote, ...]
    evidence_links: tuple[HandoffEvidenceLink, ...] = ()
    issues: tuple[NonEmptyText, ...] = ()
    output_directory: str
    artifacts_sha256: SerializedPathDigestInventory = Field(default_factory=dict)

    @model_validator(mode="after")
    def freeze_artifact_hashes(self) -> ReviewHandoffReport:
        object.__setattr__(
            self, "artifacts_sha256", freeze_path_digest_inventory(self.artifacts_sha256)
        )
        return self

    @model_validator(mode="after")
    def validate_note_and_finding_identity(self) -> Self:
        if not 1 <= len(self.requested_fingerprints) <= 100:
            raise ValueError("Review handoff must select between 1 and 100 fingerprints")
        if len(set(self.requested_fingerprints)) != len(self.requested_fingerprints):
            raise ValueError("Review handoff fingerprints must be unique")
        if self.baseline.snapshot != "baseline" or self.candidate.snapshot != "candidate":
            raise ValueError("Review handoff snapshots must retain their baseline/candidate roles")
        if self.current_source_identity is not None:
            current = self.current_source_identity.as_capture()
            for snapshot in (self.baseline, self.candidate):
                expected_relation = project_source_relation(
                    snapshot.identity.source_hashes,
                    snapshot.identity.project_manifest_sha256,
                    current,
                )
                if snapshot.identity.source_relation != expected_relation:
                    raise ValueError(
                        f"{snapshot.snapshot} source relation disagrees with retained current "
                        "source identity"
                    )
        selected = set(self.requested_fingerprints)
        finding_keys = {(item.snapshot, item.fingerprint) for item in self.findings}
        if len(finding_keys) != len(self.findings):
            raise ValueError("Review handoff findings must be unique per snapshot and fingerprint")
        if any(item.fingerprint not in selected for item in self.findings):
            raise ValueError("Review handoff includes a finding that was not requested")
        expected_notes = classify_handoff_notes(
            tuple(item.note for item in self.notes),
            self.baseline,
            self.candidate,
            self.findings,
            self.requested_fingerprints,
        )
        if expected_notes != self.notes:
            raise ValueError("Review handoff note state/conflict does not match its evidence")
        note_ids = tuple(item.note.id for item in self.notes)
        if len(set(note_ids)) != len(note_ids):
            raise ValueError("Review handoff note IDs must be unique")
        return self
