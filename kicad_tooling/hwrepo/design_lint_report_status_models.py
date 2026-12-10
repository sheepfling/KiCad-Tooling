"""Typed blocker causes retained by serialized design-lint reports."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Annotated, Literal, Self

from pydantic import Field, model_validator

from .design_lint_pcb_drc_binding_models import PcbDrcCandidateSourceBindingEvidence
from .model_primitives import Digest, Identifier, NonEmptyText, NonNegativeCount, StrictModel
from .native_netlist_evidence_models import NativeNetlistEvidenceIdentity
from .project_models import ProjectKind
from .source_state_models import SerializedPathDigestInventory, freeze_path_digest_inventory

ProjectInspectionStage = Literal[
    "native_evidence_capture",
    "contract_coach_capture",
    "project_policy_capture",
    "native_evidence_validation",
    "coverage_analysis",
    "report_evaluation",
    "source_freshness_validation",
]
ProjectInspectionExceptionKind = Literal["OSError", "ValueError", "StopIteration"]

ReportStatusCauseCode = Literal[
    "peer_context_binding",
    "component_role_resolution",
    "complementary_alias_resolution",
    "coach_project_identity_mismatch",
    "pcb_drc_candidate_source_binding",
    "control_input_coverage_binding",
    "i2c_pullup_coverage_binding",
    "finding_disposition_blocked",
    "netlist_evidence_unavailable",
    "project_inspection_aborted",
]


class ProjectInspectionAbortEvidence(StrictModel):
    """Bounded failure context retained when project inspection aborts."""

    stage: ProjectInspectionStage
    exception_kind: ProjectInspectionExceptionKind


class CoachProjectIdentityMismatchEvidence(StrictModel):
    """Requested and observed project identity retained for rejected coach evidence."""

    requested_project_id: Identifier
    observed_project_id: Identifier
    observed_project_kind: ProjectKind | None = None
    observed_source_hashes: SerializedPathDigestInventory | None = None
    observed_netlist_sha256: Digest | None = None
    observed_native_summary: NonEmptyText | None = None
    observed_native_status: Literal["PASS", "FAIL"] | None = None
    observed_native_netlist_evidence_identity: NativeNetlistEvidenceIdentity | None = None

    @model_validator(mode="after")
    def validate_evidence(self) -> Self:
        """Keep observed identity separate from the requested report identity."""
        if self.requested_project_id == self.observed_project_id:
            raise ValueError("Coach project mismatch evidence must name different projects")
        if self.observed_source_hashes is not None:
            object.__setattr__(
                self,
                "observed_source_hashes",
                freeze_path_digest_inventory(self.observed_source_hashes),
            )
        native_identity = self.observed_native_netlist_evidence_identity
        if native_identity is not None:
            if self.observed_native_summary is None or self.observed_native_status is None:
                raise ValueError(
                    "Native artifact identity requires its observed summary path and status"
                )
            if native_identity.netlist_sha256 != self.observed_netlist_sha256:
                raise ValueError(
                    "Observed native artifact hash must match the observed netlist digest"
                )
        return self


class ReportStatusCause(StrictModel):
    """One typed reason a report must be blocked, linked to display issues."""

    code: ReportStatusCauseCode
    issue_indexes: Annotated[tuple[NonNegativeCount, ...], Field(min_length=1)]
    coach_project_identity_mismatch: CoachProjectIdentityMismatchEvidence | None = None
    project_inspection_abort: ProjectInspectionAbortEvidence | None = None
    pcb_drc_candidate_source_binding: PcbDrcCandidateSourceBindingEvidence | None = None

    @model_validator(mode="after")
    def evidence_matches_cause(self) -> ReportStatusCause:
        if (
            self.coach_project_identity_mismatch is not None
            and self.code != "coach_project_identity_mismatch"
        ):
            raise ValueError("Coach project identity evidence requires its matching status cause")
        if self.project_inspection_abort is not None and self.code != "project_inspection_aborted":
            raise ValueError("Project inspection evidence requires its matching status cause")
        if (
            self.pcb_drc_candidate_source_binding is not None
            and self.code != "pcb_drc_candidate_source_binding"
        ):
            raise ValueError("PCB DRC source evidence requires its matching status cause")
        if self.pcb_drc_candidate_source_binding is not None and len(
            self.pcb_drc_candidate_source_binding.failures
        ) != len(self.issue_indexes):
            raise ValueError("PCB DRC source failures must align with their display issues")
        return self


class ReportStatusBasis(StrictModel):
    """Non-coverage blocker evidence omitted from legacy report fields."""

    causes: tuple[ReportStatusCause, ...] = ()

    @model_validator(mode="after")
    def cause_references_are_unique(self) -> ReportStatusBasis:
        codes = tuple(cause.code for cause in self.causes)
        if len(codes) != len(set(codes)):
            raise ValueError("Report status cause codes must be unique")
        indexes = tuple(index for cause in self.causes for index in cause.issue_indexes)
        if len(indexes) != len(set(indexes)):
            raise ValueError("A report issue index cannot identify multiple status causes")
        return self


@dataclass(frozen=True, slots=True)
class ReportStatusIssueGroup:
    """Ordered display issues and their optional typed blocker cause."""

    messages: tuple[NonEmptyText, ...]
    cause_code: ReportStatusCauseCode | None = None
    coach_project_identity_mismatch: CoachProjectIdentityMismatchEvidence | None = None
    project_inspection_abort: ProjectInspectionAbortEvidence | None = None
    pcb_drc_candidate_source_binding: PcbDrcCandidateSourceBindingEvidence | None = None


@dataclass(frozen=True, slots=True)
class ReportStatusIssueProjection:
    """Flattened display issues and the cause indexes derived from their groups."""

    issues: tuple[NonEmptyText, ...]
    basis: ReportStatusBasis


def project_report_status_issues(
    groups: tuple[ReportStatusIssueGroup, ...],
) -> ReportStatusIssueProjection:
    """Flatten ordered issue groups and retain typed causes without copying text."""
    issues: list[NonEmptyText] = []
    causes: list[ReportStatusCause] = []
    for group in groups:
        start = len(issues)
        issues.extend(group.messages)
        if group.cause_code is None or not group.messages:
            if (
                group.coach_project_identity_mismatch is not None
                or group.project_inspection_abort is not None
                or group.pcb_drc_candidate_source_binding is not None
            ):
                raise ValueError("Typed status cause evidence requires a status cause and issue")
            continue
        if (
            group.cause_code == "coach_project_identity_mismatch"
            and group.coach_project_identity_mismatch is None
        ):
            raise ValueError("Coach project mismatch status cause requires typed project IDs")
        if group.cause_code == "project_inspection_aborted" and (
            group.project_inspection_abort is None
        ):
            raise ValueError("Project inspection status cause requires typed failure context")
        if group.cause_code == "pcb_drc_candidate_source_binding" and (
            group.pcb_drc_candidate_source_binding is None
        ):
            raise ValueError(
                "PCB DRC source status cause requires typed identity and candidate evidence"
            )
        causes.append(
            ReportStatusCause(
                code=group.cause_code,
                issue_indexes=tuple(range(start, len(issues))),
                coach_project_identity_mismatch=group.coach_project_identity_mismatch,
                project_inspection_abort=group.project_inspection_abort,
                pcb_drc_candidate_source_binding=group.pcb_drc_candidate_source_binding,
            )
        )
    return ReportStatusIssueProjection(
        issues=tuple(issues), basis=ReportStatusBasis(causes=tuple(causes))
    )
