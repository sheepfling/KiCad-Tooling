"""Typed results for source-bound copper-to-netlist review."""

from __future__ import annotations

from typing import Literal

from pydantic import model_validator

from .model_primitives import NonEmptyText, NonNegativeCount, StrictModel

CopperGeometryScope = Literal[
    "positive_x2_circular_primitives",
    # Retain the historical label so older source-bound receipts remain readable.
    "positive_x2_circular_primitives_and_single_contour_linear_regions",
    "positive_x2_circular_primitives_and_linear_regions",
    "positive_x2_circular_primitives_and_bounded_arc_regions",
    "positive_x2_circular_primitives_and_rectangular_pad_flashes",
    "positive_x2_circular_primitives_and_rectangular_pad_flashes_and_bounded_regions",
    "positive_x2_circular_primitives_and_obround_pad_flashes",
    "positive_x2_circular_primitives_and_rectangular_and_obround_pad_flashes",
    "positive_x2_circular_primitives_and_obround_pad_flashes_and_bounded_regions",
    "positive_x2_circular_primitives_and_rectangular_and_obround_pad_flashes_and_bounded_regions",
    "positive_x2_circular_primitives_and_roundrect_pad_flashes",
    "positive_x2_circular_primitives_and_roundrect_pad_flashes_and_bounded_regions",
    "positive_x2_circular_primitives_and_rectangular_and_roundrect_pad_flashes",
    "positive_x2_circular_primitives_and_rectangular_and_roundrect_pad_flashes_and_bounded_regions",
    "positive_x2_circular_primitives_and_obround_and_roundrect_pad_flashes",
    "positive_x2_circular_primitives_and_obround_and_roundrect_pad_flashes_and_bounded_regions",
    "positive_x2_circular_primitives_and_rectangular_and_obround_and_roundrect_pad_flashes",
    "positive_x2_circular_primitives_and_rectangular_and_obround_and_roundrect_pad_flashes_and_bounded_regions",
]


class FabricationCopperFinding(StrictModel):
    code: Literal[
        "MISSING_TERMINAL_COPPER",
        "OPEN_NET_COMPONENTS",
        "UNLISTED_COPPER_NET",
        "CROSS_NET_COPPER_CONTACT",
        "UNSUPPORTED_EVIDENCE",
    ]
    location: NonEmptyText
    message: NonEmptyText
    nets: tuple[NonEmptyText, ...] = ()
    layers: tuple[NonEmptyText, ...] = ()


class FabricationCopperReview(StrictModel):
    """Review supported copper connectivity against a KiCad IPC-D-356 list."""

    status: Literal["MATCHED", "REVIEW"]
    kicad_version: NonEmptyText
    coordinate_origin: Literal["absolute", "plot"]
    scope: CopperGeometryScope = "positive_x2_circular_primitives_and_linear_regions"
    layer_names: tuple[NonEmptyText, ...] = ()
    terminal_count: NonNegativeCount = 0
    primitive_count: NonNegativeCount = 0
    region_count: NonNegativeCount = 0
    findings: tuple[FabricationCopperFinding, ...] = ()

    @model_validator(mode="after")
    def findings_match_status(self) -> FabricationCopperReview:
        if self.status == "MATCHED" and self.findings:
            raise ValueError("MATCHED copper review cannot contain findings")
        if self.status == "REVIEW" and not self.findings:
            raise ValueError("REVIEW copper result needs a localized finding")
        if self.status == "MATCHED" and not self.layer_names:
            raise ValueError("MATCHED copper review needs at least one analyzed layer")
        return self
