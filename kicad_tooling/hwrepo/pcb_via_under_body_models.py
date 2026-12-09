"""Typed native outline observations and project scope for via-under-body review."""

from __future__ import annotations

from typing import Literal

from pydantic import Field, model_validator

from .model_primitives import NonEmptyText, Reference, StrictModel


class PcbFootprintOutlineObservation(StrictModel):
    """Native outer hull for one footprint's Fab or courtyard graphics."""

    reference: Reference
    source: Literal["fab", "courtyard"]
    outlines_nm: tuple[tuple[tuple[int, int], ...], ...] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_outline_rings(self) -> PcbFootprintOutlineObservation:
        for ring in self.outlines_nm:
            if len(ring) < 3 or len(set(ring)) < 3 or ring[0] == ring[-1]:
                raise ValueError(
                    "Native footprint hull rings need three distinct open-ring vertices"
                )
            area_twice = sum(
                first[0] * ring[(index + 1) % len(ring)][1]
                - ring[(index + 1) % len(ring)][0] * first[1]
                for index, first in enumerate(ring)
            )
            if area_twice == 0:
                raise ValueError("Native footprint hull ring has zero area")
        return self


class PcbViaUnderBodyConfig(StrictModel):
    """Project-configurable scope for the conservative PCB via body screen."""

    schema_version: Literal["1"] = "1"
    footprint_patterns: tuple[NonEmptyText, ...] = ("*QFN*", "*DFN*", "*SON*", "*LGA*")
    include_references: tuple[Reference, ...] = ()
    exclude_references: tuple[Reference, ...] = ()
    fallback_to_courtyard: bool = True

    @model_validator(mode="after")
    def validate_scope(self) -> PcbViaUnderBodyConfig:
        for label, values in (
            ("footprint patterns", self.footprint_patterns),
            ("included references", self.include_references),
            ("excluded references", self.exclude_references),
        ):
            if len({value.casefold() for value in values}) != len(values):
                raise ValueError(f"Via-under-body {label} must be unique")
        included = {value.casefold() for value in self.include_references}
        excluded = {value.casefold() for value in self.exclude_references}
        if included & excluded:
            raise ValueError("Via-under-body references cannot be both included and excluded")
        if not self.footprint_patterns and not self.include_references:
            raise ValueError("Via-under-body scope needs a pattern or an explicit reference")
        return self
