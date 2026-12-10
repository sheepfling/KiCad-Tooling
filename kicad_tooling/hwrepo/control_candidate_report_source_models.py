"""Typed report rows for control-input candidate source observations."""

from __future__ import annotations

from typing import Annotated, Literal, TypeAlias

from pydantic import Field, model_validator

from .design_lint_control_candidate_evidence import (
    ControlInputBiasGapCandidateSource,
    UnconnectedControlInputCandidateSource,
)
from .design_lint_open_output_candidate_evidence import OpenOutputBiasGapCandidateSource
from .model_primitives import Digest, RepositoryPath, StrictModel


class UnconnectedControlInputReportSource(StrictModel):
    """One unconnected control pin without duplicating the captured netlist."""

    kind: Literal["unconnected_control_input"]
    evidence: UnconnectedControlInputCandidateSource


class ConnectedControlBiasGapReportSource(StrictModel):
    """One connected control-input net and its native peer observations."""

    kind: Literal["connected_control_bias_gap"]
    evidence: ControlInputBiasGapCandidateSource


class OpenOutputBiasGapReportSource(StrictModel):
    """One open-output net and the native pins/resistors used by its review prompt."""

    kind: Literal["open_output_bias_gap"]
    evidence: OpenOutputBiasGapCandidateSource


ControlCandidateReportSource: TypeAlias = Annotated[
    UnconnectedControlInputReportSource
    | ConnectedControlBiasGapReportSource
    | OpenOutputBiasGapReportSource,
    Field(discriminator="kind"),
]


class ControlCandidateReportSourceScan(StrictModel):
    """Netlist and contract identity plus every retained control candidate source."""

    netlist_sha256: Digest | None
    contract_source_path: RepositoryPath | None
    contract_source_sha256: Digest | None
    candidates: tuple[ControlCandidateReportSource, ...]

    @model_validator(mode="after")
    def source_identity_is_complete(self) -> ControlCandidateReportSourceScan:
        if (self.contract_source_path is None) != (self.contract_source_sha256 is None):
            raise ValueError("Control candidate contract identity must include path and hash")
        if self.candidates and self.netlist_sha256 is None:
            raise ValueError("Control candidate rows require a native netlist hash")
        return self
