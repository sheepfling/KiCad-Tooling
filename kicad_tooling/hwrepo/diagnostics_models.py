"""Typed finding and report contracts for project diagnostics and rescue."""

from __future__ import annotations

from typing import Literal, Self

from pydantic import model_validator

from .model_primitives import NonEmptyText, RepositoryPath, StrictModel


class DiagnosticFinding(StrictModel):
    """One observed failure or review task with a concrete repair path."""

    severity: Literal["BLOCKING", "REVIEW"]
    code: NonEmptyText
    location: NonEmptyText
    observed: NonEmptyText
    action: NonEmptyText
    guide: RepositoryPath


def _has_blocking_findings(findings: tuple[DiagnosticFinding, ...]) -> bool:
    return any(row.severity == "BLOCKING" for row in findings)


class DiagnosticReport(StrictModel):
    """A local coaching view; success never constitutes engineering approval."""

    schema_version: Literal["1"] = "1"
    lane: Literal["PROJECT_DIAGNOSTICS"] = "PROJECT_DIAGNOSTICS"
    build_authorized: Literal[False] = False
    project_id: NonEmptyText
    scope: Literal["import", "project"]
    status: Literal["PASS", "NEEDS_WORK"]
    findings: tuple[DiagnosticFinding, ...]
    next_command: NonEmptyText
    follow_up_command: NonEmptyText | None = None
    run_directory: str | None = None

    @model_validator(mode="after")
    def validate_status(self) -> Self:
        """Keep the coaching status consistent with retained blocking findings."""
        expected = "NEEDS_WORK" if _has_blocking_findings(self.findings) else "PASS"
        if self.status != expected:
            raise ValueError("status must reflect whether blocking findings exist")
        return self


class LocalRescueReport(StrictModel):
    """Partial, read-only island inspection that cannot satisfy repository gates."""

    schema_version: Literal["1"] = "1"
    lane: Literal["LOCAL_PROJECT_RESCUE"] = "LOCAL_PROJECT_RESCUE"
    status: Literal["UNVERIFIED_GLOBAL"] = "UNVERIFIED_GLOBAL"
    build_authorized: Literal[False] = False
    ci_eligible: Literal[False] = False
    release_eligible: Literal[False] = False
    project_id: NonEmptyText
    selected_manifest: RepositoryPath | None = None
    local_inspection: Literal["CLEAR", "NEEDS_REPAIR"]
    findings: tuple[DiagnosticFinding, ...] = ()
    omitted_checks: tuple[NonEmptyText, ...]
    next_command: NonEmptyText
    run_directory: NonEmptyText

    @model_validator(mode="after")
    def validate_local_inspection(self) -> Self:
        """Keep the local state consistent with the retained blocking findings."""
        expected = "NEEDS_REPAIR" if _has_blocking_findings(self.findings) else "CLEAR"
        if self.local_inspection != expected:
            raise ValueError("local_inspection must reflect whether blocking findings exist")
        return self
