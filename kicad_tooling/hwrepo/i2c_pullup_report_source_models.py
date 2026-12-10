"""Typed report rows for I2C pull-up candidate source observations."""

from __future__ import annotations

from typing import Annotated, Literal, TypeAlias

from pydantic import Field, model_validator

from .i2c_pullup_heuristics import (
    I2cLowEquivalentResistanceObservation,
    I2cMultiplePullupRailFamilies,
    I2cPullupGap,
)
from .i2c_pullup_voltage_models import I2cPullupVoltageCoverageEntry
from .model_primitives import Digest, RepositoryPath, StrictModel


class I2cPullupGapReportSource(StrictModel):
    """Observed I2C bus pair missing one or more visible pull-up paths."""

    kind: Literal["missing_pullup"]
    evidence: I2cPullupGap


class I2cLowEquivalentResistanceReportSource(StrictModel):
    """Recognized resistor paths whose equivalent resistance is below the review range."""

    kind: Literal["low_equivalent_resistance"]
    evidence: I2cLowEquivalentResistanceObservation


class I2cMultiplePullupRailFamiliesReportSource(StrictModel):
    """Observed pull-up paths connected to distinct positive-rail families."""

    kind: Literal["multiple_pullup_rail_families"]
    evidence: I2cMultiplePullupRailFamilies


class I2cPullupVoltageCoverageReportSource(StrictModel):
    """Endpoint and rail evidence for an open pull-up input-limit review."""

    kind: Literal["pullup_input_limit_coverage"]
    evidence: I2cPullupVoltageCoverageEntry


I2cPullupCandidateReportSource: TypeAlias = Annotated[
    I2cPullupGapReportSource
    | I2cLowEquivalentResistanceReportSource
    | I2cMultiplePullupRailFamiliesReportSource
    | I2cPullupVoltageCoverageReportSource,
    Field(discriminator="kind"),
]


class I2cPullupCandidateReportSourceScan(StrictModel):
    """Source identity and every I2C pull-up candidate retained for report replay."""

    netlist_sha256: Digest | None
    contract_source_path: RepositoryPath | None
    contract_source_sha256: Digest | None
    candidates: tuple[I2cPullupCandidateReportSource, ...]

    @model_validator(mode="after")
    def source_identity_is_complete(self) -> I2cPullupCandidateReportSourceScan:
        if (self.contract_source_path is None) != (self.contract_source_sha256 is None):
            raise ValueError(
                "I2C pull-up candidate scan contract identity must include path and hash"
            )
        if self.candidates and self.netlist_sha256 is None:
            raise ValueError("I2C pull-up candidate rows require a native netlist hash")
        return self
