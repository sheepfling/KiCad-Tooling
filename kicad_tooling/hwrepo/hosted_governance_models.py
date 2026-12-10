"""Read-only observations of hosted repository governance controls."""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import AwareDatetime, Field, model_validator

from .model_primitives import (
    Digest,
    Identifier,
    NonEmptyText,
    PositiveCount,
    RepositoryPath,
    StrictModel,
)


class HostedApiObservation(StrictModel):
    """Identity and local capture interval for one decoded GitHub API response."""

    sequence: PositiveCount
    endpoint: NonEmptyText
    status: Literal["RECEIVED", "UNAVAILABLE"]
    started_utc: AwareDatetime
    completed_utc: AwareDatetime
    payload_sha256: Digest | None = None
    failure_sha256: Digest | None = None
    http_status_code: Annotated[int | None, Field(ge=100, le=599)] = None

    @model_validator(mode="after")
    def validate_capture_state(self) -> HostedApiObservation:
        if self.completed_utc < self.started_utc:
            raise ValueError("Hosted API capture must complete after it starts")
        if self.status == "RECEIVED":
            if self.payload_sha256 is None or self.failure_sha256 is not None:
                raise ValueError("Received API responses require only a payload digest")
            if self.http_status_code is not None:
                raise ValueError("The gh transport does not expose success status codes")
        elif self.payload_sha256 is not None or self.failure_sha256 is None:
            raise ValueError("Unavailable API responses require only a failure digest")
        return self


class HostedApiCapture(StrictModel):
    """Sequential API observations; responses do not form an atomic server snapshot."""

    consistency: Literal["SEQUENTIAL_NON_ATOMIC"] = "SEQUENTIAL_NON_ATOMIC"
    observations: tuple[HostedApiObservation, ...] = ()
    started_utc: AwareDatetime | None = None
    completed_utc: AwareDatetime | None = None

    @model_validator(mode="after")
    def validate_observation_window(self) -> HostedApiCapture:
        if not self.observations:
            if self.started_utc is not None or self.completed_utc is not None:
                raise ValueError("Empty API captures cannot declare an observation window")
            return self
        expected_sequences = tuple(range(1, len(self.observations) + 1))
        actual_sequences = tuple(item.sequence for item in self.observations)
        if actual_sequences != expected_sequences:
            raise ValueError("Hosted API observation sequence must be contiguous and ordered")
        if (
            self.started_utc != self.observations[0].started_utc
            or self.completed_utc != self.observations[-1].completed_utc
        ):
            raise ValueError("Hosted API window must match its first and last observations")
        if self.started_utc is None or self.completed_utc is None:
            raise ValueError("Non-empty API captures require an observation window")
        if self.completed_utc < self.started_utc:
            raise ValueError("Hosted API observation window must not move backwards")
        return self


class HostedGovernanceInputSource(StrictModel):
    """Exact local policy bytes used to interpret hosted control observations."""

    id: Literal["TEAM_POLICY", "GOVERNANCE_RECORD"]
    path: RepositoryPath
    sha256: Digest


class HostedGovernanceCheck(StrictModel):
    """One observed hosted control, with uncertainty preserved."""

    id: Identifier
    status: Literal["PASS", "NEEDS_SETUP", "UNKNOWN"]
    expected: NonEmptyText
    observed: NonEmptyText
    source: NonEmptyText | None = None
    next_action: NonEmptyText | None = None


class HostedGovernanceReport(StrictModel):
    """Read-only API observations, never team or hardware approval."""

    schema_version: Literal["1", "2"] = "2"
    lane: Literal["HOSTED_GOVERNANCE_AUDIT"] = "HOSTED_GOVERNANCE_AUDIT"
    build_authorized: Literal[False] = False
    repository: NonEmptyText | None = None
    default_branch: NonEmptyText | None = None
    required_status_checks: tuple[NonEmptyText, ...] = ()
    hosted_controls_status: Literal["PASS", "NEEDS_SETUP", "UNKNOWN"]
    status: Literal["PASS", "NEEDS_SETUP", "UNKNOWN"]
    checks: tuple[HostedGovernanceCheck, ...]
    next_actions: tuple[NonEmptyText, ...] = ()
    api_capture: HostedApiCapture | None = None
    authored_sources: tuple[HostedGovernanceInputSource, ...] = ()

    @model_validator(mode="after")
    def validate_api_capture_version(self) -> HostedGovernanceReport:
        if self.schema_version == "2" and self.api_capture is None:
            raise ValueError("Hosted governance report schema 2 requires API capture")
        if self.schema_version == "1" and self.api_capture is not None:
            raise ValueError("Hosted governance report schema 1 cannot contain API capture")
        if self.schema_version == "1" and self.authored_sources:
            raise ValueError("Hosted governance report schema 1 cannot contain authored sources")
        source_ids = tuple(source.id for source in self.authored_sources)
        if len(source_ids) != len(set(source_ids)):
            raise ValueError("Hosted governance report authored source IDs must be unique")
        if "GOVERNANCE_RECORD" in source_ids and "TEAM_POLICY" not in source_ids:
            raise ValueError("Governance record source requires its team policy source")
        return self
