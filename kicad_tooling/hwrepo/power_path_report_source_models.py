"""Typed saved-report sources for mapped power-path mismatch candidates."""

from __future__ import annotations

from typing import Annotated

from pydantic import Field, model_validator

from .model_primitives import (
    Digest,
    Identifier,
    NetName,
    NonEmptyText,
    NonNegativeCount,
    Reference,
    StrictModel,
)


class PowerPathMismatchReportSource(StrictModel):
    """One exact mismatch observation projected into a power-path finding."""

    path_id: Identifier
    basis: NonEmptyText
    start_pin: Reference
    start_net: NetName
    end_pin: Reference
    end_net: NetName
    elements: Annotated[tuple[NonEmptyText, ...], Field(min_length=1)]
    issues: Annotated[tuple[NonEmptyText, ...], Field(min_length=1)]

    @model_validator(mode="after")
    def mismatch_has_distinct_endpoints(self) -> PowerPathMismatchReportSource:
        if self.start_pin.casefold() == self.end_pin.casefold():
            raise ValueError("Power-path source endpoints must use distinct pins")
        if self.start_net.casefold() == self.end_net.casefold():
            raise ValueError("Power-path source endpoints must use distinct nets")
        return self


class PowerPathCandidateReportSourceScan(StrictModel):
    """Candidate observations bound to the exact mapped rule and netlist run."""

    map_sha256: Digest
    netlist_sha256: Digest | None
    requirement_count: Annotated[NonNegativeCount, Field(gt=0)]
    candidates: tuple[PowerPathMismatchReportSource, ...]

    @model_validator(mode="after")
    def candidate_rows_match_authored_path_scope(self) -> PowerPathCandidateReportSourceScan:
        path_ids = tuple(item.path_id.casefold() for item in self.candidates)
        if len(path_ids) != len(set(path_ids)):
            raise ValueError("Power-path report source path IDs must be unique")
        if len(self.candidates) > self.requirement_count:
            raise ValueError("Power-path source candidates exceed authored path requirements")
        return self
