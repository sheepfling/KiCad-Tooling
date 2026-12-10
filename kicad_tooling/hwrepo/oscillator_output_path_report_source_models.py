"""Typed saved-report evidence for mapped oscillator output paths."""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import Field, model_validator

from .model_primitives import Digest, NonEmptyText, NonNegativeCount, Reference, StrictModel
from .oscillator_output_path_models import (
    OscillatorOutputPathMap,
    oscillator_output_path_map_sha256,
)


class OscillatorOutputPathMismatchReportSource(StrictModel):
    """Exact mismatch facts projected into one oscillator-path finding."""

    path_id: NonEmptyText
    basis: NonEmptyText
    oscillator_output_pin: Reference
    topology: Literal["direct", "series"]
    load_pins: Annotated[tuple[Reference, ...], Field(min_length=1)]
    series_resistor: Reference | None
    issues: Annotated[tuple[NonEmptyText, ...], Field(min_length=1)]

    @model_validator(mode="after")
    def mismatch_matches_its_path_shape(self) -> OscillatorOutputPathMismatchReportSource:
        if len({pin.casefold() for pin in self.load_pins}) != len(self.load_pins):
            raise ValueError("Oscillator report load pins must be unique")
        if (self.topology == "series") != (self.series_resistor is not None):
            raise ValueError("Oscillator report resistor must match its authored topology")
        return self


class OscillatorOutputPathCandidateReportSourceScan(StrictModel):
    """One authored oscillator map and its source-bound mismatch observations."""

    path_map: OscillatorOutputPathMap
    map_sha256: Digest
    netlist_sha256: Digest | None
    requirement_count: Annotated[NonNegativeCount, Field(gt=0)]
    candidates: tuple[OscillatorOutputPathMismatchReportSource, ...]

    @model_validator(mode="after")
    def source_identity_matches_map(self) -> OscillatorOutputPathCandidateReportSourceScan:
        if oscillator_output_path_map_sha256(self.path_map) != self.map_sha256:
            raise ValueError("Oscillator output source map must match its retained digest")
        if self.requirement_count != len(self.path_map.paths):
            raise ValueError("Oscillator output source scope must match authored paths")
        path_ids = tuple(item.path_id.casefold() for item in self.candidates)
        if len(path_ids) != len(set(path_ids)):
            raise ValueError("Oscillator output source paths must be unique")
        if any(
            path_id not in {item.id.casefold() for item in self.path_map.paths}
            for path_id in path_ids
        ):
            raise ValueError("Oscillator output mismatch sources must belong to the retained map")
        if len(self.candidates) > self.requirement_count:
            raise ValueError("Oscillator output source candidates exceed authored paths")
        return self


OscillatorPathReportScan = OscillatorOutputPathCandidateReportSourceScan
