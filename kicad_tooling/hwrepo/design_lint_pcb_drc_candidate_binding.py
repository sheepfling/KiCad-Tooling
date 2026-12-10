"""Bind direct PCB DRC candidates to the current project source inventory."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TypeAlias, cast

from kicad_tooling.hwrepo.design_lint_pcb_drc_binding_models import (
    PcbDrcCandidateSourceBindingEvidence,
    PcbDrcCandidateSourceBindingFailure,
    PcbDrcCandidateSourceBindingFailureCode,
    PcbDrcCandidateSourceFileEvidence,
    PcbDrcCandidateSourceRecord,
    PcbDrcCurrentSourceEvidence,
)
from kicad_tooling.hwrepo.design_lint_pcb_drc_global_severity_candidate_evidence import (
    PcbDrcSeverityCandidate,
)
from kicad_tooling.hwrepo.design_lint_pcb_dru_rule_candidate_evidence import (
    PcbDruConflictingSeveritiesCandidate,
    PcbDruRuleCandidate,
    PcbDruRuleWithoutConstraintCandidate,
    PcbDruTextVariableCandidate,
    SourceBoundPcbDruInput,
    SourceBoundPcbDruRuleFile,
)
from kicad_tooling.hwrepo.design_lint_pcb_dru_rule_name_evidence import (
    PcbDruCasefoldRuleNameCandidate,
    PcbDruDuplicateRuleNameCandidate,
)
from kicad_tooling.hwrepo.design_lint_types import Candidate
from kicad_tooling.hwrepo.model_primitives import Digest, RepositoryPath
from kicad_tooling.hwrepo.pcb_drc_exclusion_review import PcbDrcExclusionCandidate
from kicad_tooling.hwrepo.pcb_mechanical_edge_candidate_evidence import (
    PcbMechanicalEdgeClearanceCandidate,
)
from kicad_tooling.hwrepo.project_models import ProjectKind
from kicad_tooling.hwrepo.source_state_models import (
    SourceHashInventory,
    freeze_path_digest_inventory,
)

_PCB_DRC_RULE_IDS = frozenset(
    {
        "pcb.custom_drc_rule_ignored",
        "pcb.custom_drc_rule_excluded",
        "pcb.custom_drc_rule_without_constraint",
        "pcb.custom_drc_duplicate_rule_name",
        "pcb.custom_drc_casefold_rule_name_collision",
        "pcb.custom_drc_conflicting_severities",
        "pcb.custom_drc_text_variable_review",
        "pcb.core_drc_check_ignored",
        "pcb.dfm_drc_check_ignored",
        "pcb.core_drc_check_warning",
        "pcb.dfm_drc_check_warning",
        "pcb.warning_default_drc_check_ignored",
        "pcb.signal_integrity_drc_check_downgraded",
        "pcb.electrical_drc_check_downgraded",
        "pcb.miscellaneous_drc_check_downgraded",
        "pcb.drc_exclusion_present",
        "pcb.mechanical_edge_clearance_rule_coverage",
    }
)

PcbDrcCandidate: TypeAlias = (
    PcbDruRuleCandidate
    | PcbDruTextVariableCandidate
    | PcbDruRuleWithoutConstraintCandidate
    | PcbDruConflictingSeveritiesCandidate
    | PcbDruDuplicateRuleNameCandidate
    | PcbDruCasefoldRuleNameCandidate
    | PcbDrcSeverityCandidate
    | PcbDrcExclusionCandidate
    | PcbMechanicalEdgeClearanceCandidate
)


@dataclass(frozen=True, slots=True)
class PcbDrcCandidateSourceIdentity:
    """Current project identity required to admit direct DRC candidate tuples."""

    project_id: str
    project_kind: ProjectKind
    kicad_version: str
    source_hashes: SourceHashInventory

    def __post_init__(self) -> None:
        object.__setattr__(self, "source_hashes", freeze_path_digest_inventory(self.source_hashes))


@dataclass(frozen=True, slots=True)
class PcbDrcCandidateSourceInput:
    """One project source path and digest retained by a typed DRC candidate."""

    path: RepositoryPath
    sha256: Digest


@dataclass(frozen=True, slots=True)
class PcbDrcCandidateSourceBindingAssessment:
    """Rendered compatibility issues paired with their frozen comparison evidence."""

    messages: tuple[str, ...]
    evidence: PcbDrcCandidateSourceBindingEvidence | None


def pcb_drc_candidate_source_inputs(
    candidate: PcbDruRuleCandidate
    | PcbDruTextVariableCandidate
    | PcbDruRuleWithoutConstraintCandidate
    | PcbDruConflictingSeveritiesCandidate
    | PcbDruDuplicateRuleNameCandidate
    | PcbDruCasefoldRuleNameCandidate
    | PcbDrcSeverityCandidate
    | PcbDrcExclusionCandidate
    | PcbMechanicalEdgeClearanceCandidate,
) -> tuple[PcbDrcCandidateSourceInput, ...] | None:
    """Return the typed source path and digest pairs retained by one DRC candidate."""
    if isinstance(
        candidate,
        (
            PcbDruRuleCandidate,
            PcbDruRuleWithoutConstraintCandidate,
            PcbDruConflictingSeveritiesCandidate,
            PcbDruDuplicateRuleNameCandidate,
            PcbDruCasefoldRuleNameCandidate,
        ),
    ):
        source = candidate.source_evidence
        rule_file: SourceBoundPcbDruRuleFile = source.source_file
        return (PcbDrcCandidateSourceInput(rule_file.source_path, rule_file.source_sha256),)
    if isinstance(candidate, PcbDruTextVariableCandidate):
        source = candidate.source_evidence
        rule_file = source.source_file
        project: SourceBoundPcbDruInput = source.project_source
        board: SourceBoundPcbDruInput = source.board_source
        return (
            PcbDrcCandidateSourceInput(rule_file.source_path, rule_file.source_sha256),
            PcbDrcCandidateSourceInput(project.source_path, project.source_sha256),
            PcbDrcCandidateSourceInput(board.source_path, board.source_sha256),
        )
    if isinstance(candidate, PcbDrcSeverityCandidate):
        source = candidate.source_evidence
        return (
            PcbDrcCandidateSourceInput(source.settings.project_path, source.settings.source_sha256),
        )
    if isinstance(candidate, PcbDrcExclusionCandidate):
        source = candidate.source_evidence
        return (PcbDrcCandidateSourceInput(source.source_path, source.source_sha256),)
    source = candidate.source_evidence
    bound = source.bound_drc
    inputs = [
        PcbDrcCandidateSourceInput(bound.project_path, bound.project_sha256),
        PcbDrcCandidateSourceInput(bound.board_path, bound.board_sha256),
    ]
    if bound.rules_sha256 is not None:
        inputs.append(PcbDrcCandidateSourceInput(bound.rules_path, bound.rules_sha256))
    return tuple(inputs)


def pcb_drc_candidate_kicad_version(
    candidate: PcbDruRuleCandidate
    | PcbDruTextVariableCandidate
    | PcbDruRuleWithoutConstraintCandidate
    | PcbDruConflictingSeveritiesCandidate
    | PcbDruDuplicateRuleNameCandidate
    | PcbDruCasefoldRuleNameCandidate
    | PcbDrcSeverityCandidate
    | PcbDrcExclusionCandidate
    | PcbMechanicalEdgeClearanceCandidate,
) -> str | None:
    if isinstance(candidate, PcbDrcSeverityCandidate):
        source = candidate.source_evidence
        return source.settings.kicad_version
    if isinstance(candidate, PcbDrcExclusionCandidate):
        source = candidate.source_evidence
        return source.kicad_version
    if isinstance(candidate, PcbMechanicalEdgeClearanceCandidate):
        source = candidate.source_evidence
        return source.kicad_version
    source = candidate.source_evidence
    return source.source_file.kicad_version


def pcb_drc_candidate_project_kind(
    candidate: PcbDruRuleCandidate
    | PcbDruTextVariableCandidate
    | PcbDruRuleWithoutConstraintCandidate
    | PcbDruConflictingSeveritiesCandidate
    | PcbDruDuplicateRuleNameCandidate
    | PcbDruCasefoldRuleNameCandidate
    | PcbDrcSeverityCandidate
    | PcbDrcExclusionCandidate
    | PcbMechanicalEdgeClearanceCandidate,
) -> ProjectKind | None:
    if isinstance(candidate, PcbDrcSeverityCandidate):
        source = candidate.source_evidence
        return source.settings.project_kind
    if isinstance(
        candidate,
        (
            PcbDruRuleCandidate,
            PcbDruTextVariableCandidate,
            PcbDruRuleWithoutConstraintCandidate,
            PcbDruConflictingSeveritiesCandidate,
            PcbDruDuplicateRuleNameCandidate,
            PcbDruCasefoldRuleNameCandidate,
        ),
    ):
        source = candidate.source_evidence
        return source.source_file.project_kind
    return None


def _candidate_source_record(candidate: Candidate) -> PcbDrcCandidateSourceRecord:
    """Snapshot the typed source facts used by the admission check for one candidate."""
    typed_candidate = cast(PcbDrcCandidate, candidate)
    try:
        source_inputs = pcb_drc_candidate_source_inputs(typed_candidate)
        if source_inputs is None:
            return PcbDrcCandidateSourceRecord(
                rule_id=candidate.rule_id,
                kicad_version=None,
                project_kind=None,
                source_inputs=None,
            )
        kicad_version = pcb_drc_candidate_kicad_version(typed_candidate)
        project_kind = pcb_drc_candidate_project_kind(typed_candidate)
    except AttributeError:
        return PcbDrcCandidateSourceRecord(
            rule_id=candidate.rule_id,
            kicad_version=None,
            project_kind=None,
            source_inputs=None,
        )
    return PcbDrcCandidateSourceRecord(
        rule_id=candidate.rule_id,
        kicad_version=kicad_version,
        project_kind=project_kind,
        source_inputs=tuple(
            PcbDrcCandidateSourceFileEvidence(path=item.path, sha256=item.sha256)
            for item in source_inputs
        ),
    )


def _binding_failure_message(
    failure: PcbDrcCandidateSourceBindingFailure,
    candidates: tuple[PcbDrcCandidateSourceRecord, ...],
) -> str:
    if failure.code == "current_source_missing":
        return (
            "Direct PCB DRC candidates have no current project source identity; recapture "
            "the project source inventory and rebuild those candidates."
        )
    if failure.code == "project_identity_mismatch":
        return "PCB DRC source identity does not match the requested project."
    if failure.code == "project_kind_mismatch":
        return "PCB DRC source identity does not match the contract-coach project kind."
    if failure.code == "not_pcb_project":
        return "Direct PCB DRC candidates require a PCB project source identity."
    if failure.code == "coach_source_inventory_mismatch":
        return "PCB DRC source inventory differs from the contract-coach source inventory."

    candidate_index = failure.candidate_index
    if candidate_index is None:
        raise AssertionError(f"Candidate failure has no candidate index: {failure.code}")
    candidate = candidates[candidate_index]
    if failure.code == "candidate_source_evidence_missing":
        return f"PCB DRC candidate {candidate.rule_id!r} has no recognized typed source evidence."
    if failure.code == "candidate_kicad_version_mismatch":
        return (
            f"PCB DRC candidate {candidate.rule_id!r} was produced for a different KiCad version."
        )
    if failure.code == "candidate_project_kind_mismatch":
        return f"PCB DRC candidate {candidate.rule_id!r} was produced for a different project kind."
    if failure.code == "candidate_source_missing_or_stale":
        return (
            f"PCB DRC candidate {candidate.rule_id!r} source {failure.source_path!r} is "
            "absent from or differs from the current project source inventory."
        )
    raise AssertionError(f"Unhandled PCB DRC source-binding failure code: {failure.code}")


def assess_pcb_drc_candidate_sources(
    *,
    candidates: tuple[Candidate, ...],
    project_id: str,
    coach_project_id: str,
    coach_project_kind: ProjectKind | None,
    coach_source_hashes: SourceHashInventory,
    current_source: PcbDrcCandidateSourceIdentity | None,
) -> PcbDrcCandidateSourceBindingAssessment:
    """Assess candidates and retain the exact inputs behind any blocked admission."""
    if not candidates:
        return PcbDrcCandidateSourceBindingAssessment(messages=(), evidence=None)
    drc_candidates = tuple(
        candidate for candidate in candidates if candidate.rule_id in _PCB_DRC_RULE_IDS
    )
    if not drc_candidates:
        return PcbDrcCandidateSourceBindingAssessment(messages=(), evidence=None)

    candidate_records = tuple(_candidate_source_record(candidate) for candidate in drc_candidates)
    failures: list[PcbDrcCandidateSourceBindingFailure] = []

    def add_failure(
        code: PcbDrcCandidateSourceBindingFailureCode,
        *,
        candidate_index: int | None = None,
        source_path: RepositoryPath | None = None,
    ) -> None:
        failures.append(
            PcbDrcCandidateSourceBindingFailure(
                code=code,
                candidate_index=candidate_index,
                source_path=source_path,
            )
        )

    if current_source is None:
        add_failure("current_source_missing")
    else:
        if current_source.project_id != project_id or coach_project_id != project_id:
            add_failure("project_identity_mismatch")
        if coach_project_kind is None or current_source.project_kind is not coach_project_kind:
            add_failure("project_kind_mismatch")
        if current_source.project_kind not in {ProjectKind.PCB, ProjectKind.PCB_ONLY}:
            add_failure("not_pcb_project")
        if dict(current_source.source_hashes) != dict(coach_source_hashes):
            add_failure("coach_source_inventory_mismatch")

        for index, candidate_record in enumerate(candidate_records):
            if candidate_record.source_inputs is None:
                add_failure("candidate_source_evidence_missing", candidate_index=index)
                continue
            if candidate_record.kicad_version != current_source.kicad_version:
                add_failure("candidate_kicad_version_mismatch", candidate_index=index)
            if (
                candidate_record.project_kind is not None
                and candidate_record.project_kind is not current_source.project_kind
            ):
                add_failure("candidate_project_kind_mismatch", candidate_index=index)
            for source_input in candidate_record.source_inputs:
                if current_source.source_hashes.get(source_input.path) != source_input.sha256:
                    add_failure(
                        "candidate_source_missing_or_stale",
                        candidate_index=index,
                        source_path=source_input.path,
                    )

    if not failures:
        return PcbDrcCandidateSourceBindingAssessment(messages=(), evidence=None)

    evidence = PcbDrcCandidateSourceBindingEvidence(
        requested_project_id=project_id,
        coach_project_id=coach_project_id,
        coach_project_kind=coach_project_kind,
        coach_source_hashes=dict(coach_source_hashes),
        current_source=(
            PcbDrcCurrentSourceEvidence(
                project_id=current_source.project_id,
                project_kind=current_source.project_kind,
                kicad_version=current_source.kicad_version,
                source_hashes=dict(current_source.source_hashes),
            )
            if current_source is not None
            else None
        ),
        candidates=candidate_records,
        failures=tuple(failures),
    )
    return PcbDrcCandidateSourceBindingAssessment(
        messages=tuple(
            _binding_failure_message(failure, candidate_records) for failure in failures
        ),
        evidence=evidence,
    )


def bind_pcb_drc_candidate_sources(
    *,
    candidates: tuple[Candidate, ...],
    project_id: str,
    coach_project_id: str,
    coach_project_kind: ProjectKind | None,
    coach_source_hashes: SourceHashInventory,
    current_source: PcbDrcCandidateSourceIdentity | None,
) -> tuple[str, ...]:
    """Preserve the compatibility message API for direct source-binding callers."""
    return assess_pcb_drc_candidate_sources(
        candidates=candidates,
        project_id=project_id,
        coach_project_id=coach_project_id,
        coach_project_kind=coach_project_kind,
        coach_source_hashes=coach_source_hashes,
        current_source=current_source,
    ).messages
