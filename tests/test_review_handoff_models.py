"""Review handoff reports enforce the fingerprint and note-state contracts."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.findings_view_models import ReviewFinding
from kicad_tooling.hwrepo.review_handoff_models import (
    HandoffCurrentSourceIdentity,
    HandoffFinding,
    HandoffNote,
    HandoffSnapshot,
    NoteAssessment,
    ReviewerNote,
    ReviewHandoffReport,
    SnapshotRole,
)
from kicad_tooling.hwrepo.verification_history_models import HistorySnapshot

pytestmark = [pytest.mark.architecture, pytest.mark.evidence_lint]

BASELINE_OVERVIEW = "a" * 64
CANDIDATE_OVERVIEW = "b" * 64
FINDING_FINGERPRINT = "c" * 64


def _snapshot(role: SnapshotRole, overview_sha256: str) -> HandoffSnapshot:
    return HandoffSnapshot(
        snapshot=role,
        identity=HistorySnapshot(
            overview=f"build/review-overview/{role}/overview.json",
            overview_sha256=overview_sha256,
            project_manifest_sha256="d" * 64,
            source_hashes={"examples/projects/controller/board.kicad_pcb": "e" * 64},
            source_fingerprint="f" * 64,
            source_relation="CURRENT",
        ),
        findings_receipt=f"build/findings-history/{role}/review.json",
        findings_receipt_sha256="1" * 64,
        findings_integrity="CURRENT",
    )


def _note(note_id: str, assessment: NoteAssessment, overview_sha256: str) -> ReviewerNote:
    return ReviewerNote(
        id=note_id,
        reviewer=f"Reviewer {note_id}",
        recorded_at="2026-12-05T18:00:00Z",
        snapshot="candidate",
        overview_sha256=overview_sha256,
        finding_fingerprint=FINDING_FINGERPRINT,
        assessment=assessment,
        text=f"Assessment {assessment}",
    )


def _report() -> ReviewHandoffReport:
    finding = ReviewFinding(
        origin="DESIGN_LINT",
        rule="power.return",
        severity="warning",
        title="Return path",
        fingerprint=FINDING_FINGERPRINT,
        evidence={"net": ("GND",)},
    )
    baseline = _snapshot("baseline", BASELINE_OVERVIEW)
    candidate = _snapshot("candidate", CANDIDATE_OVERVIEW)
    notes = (
        _note("observation", "observation", CANDIDATE_OVERVIEW),
        _note("review", "needs_review", CANDIDATE_OVERVIEW),
        _note("outdated", "observation", "0" * 64),
    )
    return ReviewHandoffReport(
        project_id="controller",
        current_source_identity=HandoffCurrentSourceIdentity(
            project_manifest_sha256="d" * 64,
            source_hashes={"examples/projects/controller/board.kicad_pcb": "e" * 64},
        ),
        requested_fingerprints=(FINDING_FINGERPRINT,),
        baseline=baseline,
        candidate=candidate,
        findings=(
            HandoffFinding(snapshot="candidate", fingerprint=FINDING_FINGERPRINT, finding=finding),
        ),
        notes_path="examples/projects/controller/docs/reviewer-notes.json",
        notes_sha256="2" * 64,
        notes=(
            HandoffNote(note=notes[0], state="CURRENT", conflict=True),
            HandoffNote(note=notes[1], state="CURRENT", conflict=True),
            HandoffNote(note=notes[2], state="OUTDATED_RECEIPT"),
        ),
        output_directory="build/review-handoff/test",
    )


def test_handoff_finding_fingerprint_must_match_its_review_finding() -> None:
    finding = _report().findings[0].finding

    with pytest.raises(ValidationError, match="fingerprint does not match"):
        HandoffFinding(snapshot="candidate", fingerprint="0" * 64, finding=finding)


@pytest.mark.parametrize(
    ("field", "value"),
    (("state", "OUTDATED_RECEIPT"), ("conflict", False)),
)
def test_report_rejects_note_status_that_disagrees_with_source_evidence(
    field: str,
    value: str | bool,
) -> None:
    payload = _report().model_dump(mode="python")
    payload["notes"][0][field] = value

    with pytest.raises(ValidationError, match="note state/conflict"):
        ReviewHandoffReport.model_validate(payload)


def test_report_rejects_findings_outside_the_requested_fingerprint_set() -> None:
    payload = _report().model_dump(mode="python")
    payload["requested_fingerprints"] = ("9" * 64,)

    with pytest.raises(ValidationError, match="finding that was not requested"):
        ReviewHandoffReport.model_validate(payload)


def test_current_source_identity_freezes_its_path_hash_inventory() -> None:
    inventory = {"examples/projects/controller/board.kicad_pcb": "e" * 64}
    captured = HandoffCurrentSourceIdentity(
        project_manifest_sha256="d" * 64,
        source_hashes=inventory,
    )

    inventory["examples/projects/controller/board.kicad_pcb"] = "9" * 64

    assert captured.source_hashes["examples/projects/controller/board.kicad_pcb"] == "e" * 64
    with pytest.raises(TypeError):
        captured.source_hashes["later.kicad_pcb"] = "a" * 64


def test_report_rejects_source_relation_that_disagrees_with_retained_identity() -> None:
    payload = _report().model_dump(mode="python")
    payload["current_source_identity"]["source_hashes"][
        "examples/projects/controller/board.kicad_pcb"
    ] = "9" * 64

    with pytest.raises(ValidationError, match="source relation disagrees"):
        ReviewHandoffReport.model_validate(payload)


def test_legacy_schema_one_report_without_current_identity_remains_readable() -> None:
    payload = _report().model_dump(mode="python")
    payload.pop("current_source_identity")

    restored = ReviewHandoffReport.model_validate(payload)

    assert restored.schema_version == "1"
    assert restored.current_source_identity is None
