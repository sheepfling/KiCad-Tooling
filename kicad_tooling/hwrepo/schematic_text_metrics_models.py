"""Pinned native text-metric contract used by schematic geometry review."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Annotated, Literal

from pydantic import Field, StringConstraints, model_validator

from .model_primitives import NonEmptyText, StrictModel


class SchematicTextMetricsResource(StrictModel):
    """Pinned KiCad standard-stroke glyph metrics used by schematic review lint."""

    schema_version: Literal["4"]
    kicad_version: Literal["10.0.6"]
    native_image: Literal[
        "kicad/kicad:10.0.6@sha256:18693567392b80da435f9fa952ce3a3e534c66eb5a6033f5b9c80aa3b19dd3ec"
    ]
    reference_size_mm: Annotated[float, Field(gt=0, allow_inf_nan=False)]
    stroke_width_mm: Annotated[float, Field(gt=0, allow_inf_nan=False)]
    single_glyph_svg_end_spacing_mm: Annotated[float, Field(ge=0, allow_inf_nan=False)]
    line_end_spacing_mm: Annotated[float, Field(ge=0, allow_inf_nan=False)]
    multiline_line_spacing_mm: Annotated[float, Field(gt=0, allow_inf_nan=False)]
    vertical_ink_envelope_ratio: tuple[
        Annotated[float, Field(allow_inf_nan=False)],
        Annotated[float, Field(allow_inf_nan=False)],
    ]
    metrics_method: NonEmptyText
    advances_mm: Mapping[
        Annotated[str, StringConstraints(min_length=1, max_length=1)],
        Annotated[float, Field(gt=0, allow_inf_nan=False)],
    ]

    @model_validator(mode="after")
    def complete_calibrated_glyph_metrics(self) -> SchematicTextMetricsResource:
        expected_characters = {
            " ",
            *(chr(code) for code in range(33, 127)),
            "°",
            "±",
            "µ",
            "×",
            "Ω",
            "—",
        }
        if set(self.advances_mm) != expected_characters:
            raise ValueError("Schematic text metrics must cover the calibrated glyph set exactly")
        top, bottom = self.vertical_ink_envelope_ratio
        if top >= bottom:
            raise ValueError("Schematic text metric vertical envelope is reversed")
        return self
