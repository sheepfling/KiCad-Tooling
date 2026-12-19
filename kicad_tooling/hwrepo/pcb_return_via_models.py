"""Reviewed nominal via geometry limits for a PCB return domain."""

from typing import Literal

from pydantic import Field, model_validator

from .model_primitives import NetName, NonEmptyText, PositiveCount, Reference, StrictModel
from .pcb_copper_stack_models import is_canonical_copper_layer
from .pcb_via_aspect import PcbViaAspectLimit
from .pcb_via_bank_current import ViaBankCurrentScope
from .pcb_via_barrel_screen import PcbViaBarrelScreen
from .pcb_via_dimension_feasibility import via_dimension_bounds_feasible


class PcbReturnViaLimits(StrictModel):
    """Inclusive nominal dimensions for vias in the reviewed copper component."""

    basis: NonEmptyText
    kind: Literal["through", "blind", "buried", "micro"] | None = None
    net: NetName | None = Field(default=None, exclude_if=lambda value: value is None)
    layer_span: tuple[str, str] | None = None
    maximum_endpoint_distance_nm: PositiveCount | None = None
    endpoint_distance_overrides_nm: dict[Reference, PositiveCount] = Field(
        default_factory=dict, exclude_if=lambda value: not value
    )
    minimum_endpoint_via_count: PositiveCount | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    endpoint_via_count_overrides: dict[Reference, PositiveCount] = Field(
        default_factory=dict, exclude_if=lambda value: not value
    )
    require_endpoint_via_barrel_eligibility: bool = Field(
        default=False, exclude_if=lambda value: not value
    )
    require_distinct_endpoint_via_allocation: bool = Field(
        default=False, exclude_if=lambda value: not value
    )
    require_single_loss_endpoint_via_allocation: bool = Field(
        default=False, exclude_if=lambda value: not value
    )
    endpoint_via_loss_count: PositiveCount | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    require_same_net_endpoint_vias: bool = Field(default=False, exclude_if=lambda value: not value)
    minimum_center_spacing_nm: PositiveCount | None = None
    maximum_nearest_center_spacing_nm: PositiveCount | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    maximum_stitch_hop_nm: PositiveCount | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    require_shared_layer_stitch_hops: bool = Field(
        default=False, exclude_if=lambda value: not value
    )
    require_redundant_stitch_hops: bool = Field(default=False, exclude_if=lambda value: not value)
    minimum_copper_gap_nm: PositiveCount | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    minimum_count: PositiveCount | None = None
    minimum_diameter_nm: PositiveCount | None = None
    maximum_diameter_nm: PositiveCount | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    minimum_drill_nm: PositiveCount | None = None
    maximum_drill_nm: PositiveCount | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    minimum_annular_width_nm: PositiveCount | None = None
    barrel_screen: PcbViaBarrelScreen | None = Field(default=None, exclude_if=lambda v: v is None)
    bank_current: ViaBankCurrentScope | None = Field(default=None, exclude_if=lambda v: v is None)
    aspect_limit: PcbViaAspectLimit | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    maximum_annular_radial_loss_nm: PositiveCount | None = Field(
        default=None, exclude_if=lambda value: value is None
    )

    @model_validator(mode="after")
    def require_limit(self) -> "PcbReturnViaLimits":
        if self.endpoint_via_loss_count is not None and (
            self.endpoint_via_loss_count < 2 or not self.require_distinct_endpoint_via_allocation
        ):
            raise ValueError(
                "Multiple-loss allocation requires distinct allocation and at least two losses"
            )
        if (
            self.require_single_loss_endpoint_via_allocation
            and not self.require_distinct_endpoint_via_allocation
        ):
            raise ValueError("Single-loss allocation requires distinct endpoint via allocation")
        if self.require_same_net_endpoint_vias and self.maximum_endpoint_distance_nm is None:
            raise ValueError("Same-net endpoint vias require a maximum endpoint distance")
        if self.endpoint_distance_overrides_nm and self.maximum_endpoint_distance_nm is None:
            raise ValueError("Endpoint distance overrides require a default maximum distance")
        if len({pad.casefold() for pad in self.endpoint_distance_overrides_nm}) != len(
            self.endpoint_distance_overrides_nm
        ):
            raise ValueError("Endpoint distance overrides must use distinct pads")
        if self.endpoint_via_count_overrides and self.minimum_endpoint_via_count is None:
            raise ValueError(
                "Endpoint count overrides require a default minimum endpoint via count"
            )
        if len({pad.casefold() for pad in self.endpoint_via_count_overrides}) != len(
            self.endpoint_via_count_overrides
        ):
            raise ValueError("Endpoint via count overrides must use distinct pads")
        if (
            self.require_distinct_endpoint_via_allocation
            and self.minimum_endpoint_via_count is None
        ):
            raise ValueError(
                "Distinct endpoint via allocation requires a minimum endpoint via count"
            )
        if self.require_endpoint_via_barrel_eligibility and (
            self.minimum_endpoint_via_count is None or self.barrel_screen is None
        ):
            raise ValueError("Endpoint barrel eligibility requires a via count and barrel screen")
        if (
            self.minimum_endpoint_via_count is not None
            and self.maximum_endpoint_distance_nm is None
        ):
            raise ValueError("Endpoint via count requires a reviewed maximum endpoint distance")
        if (
            self.bank_current is not None
            and self.barrel_screen is not None
            and self.bank_current.allowable_current_per_via_a
            > self.barrel_screen.maximum_current_per_via_a
        ):
            raise ValueError("Bank per-via allowance exceeds the reviewed barrel current")
        if self.require_shared_layer_stitch_hops and self.maximum_stitch_hop_nm is None:
            raise ValueError("Shared-layer stitch hops require a maximum stitch hop")
        if self.require_redundant_stitch_hops and self.maximum_stitch_hop_nm is None:
            raise ValueError("Redundant stitch hops require a maximum stitch hop")
        if (
            self.minimum_center_spacing_nm is not None
            and self.maximum_stitch_hop_nm is not None
            and self.minimum_center_spacing_nm > self.maximum_stitch_hop_nm
        ):
            raise ValueError("Return via minimum spacing cannot exceed maximum stitch hop")
        if (
            self.minimum_center_spacing_nm is not None
            and self.maximum_nearest_center_spacing_nm is not None
            and self.minimum_center_spacing_nm > self.maximum_nearest_center_spacing_nm
        ):
            raise ValueError("Return via minimum spacing cannot exceed maximum nearest spacing")
        if (
            self.minimum_diameter_nm is not None
            and self.maximum_diameter_nm is not None
            and self.minimum_diameter_nm > self.maximum_diameter_nm
        ):
            raise ValueError("Return via diameter minimum cannot exceed the maximum")
        if (
            self.minimum_drill_nm is not None
            and self.maximum_drill_nm is not None
            and self.minimum_drill_nm > self.maximum_drill_nm
        ):
            raise ValueError("Return via drill minimum cannot exceed the maximum")
        if (
            self.maximum_annular_radial_loss_nm is not None
            and self.minimum_annular_width_nm is None
        ):
            raise ValueError("Annular radial loss requires a reviewed minimum annular width")
        if not via_dimension_bounds_feasible(
            minimum_drill_nm=self.minimum_drill_nm,
            maximum_drill_nm=self.maximum_drill_nm,
            maximum_diameter_nm=self.maximum_diameter_nm,
            minimum_annular_nm=self.minimum_annular_width_nm,
            radial_loss_nm=self.maximum_annular_radial_loss_nm or 0,
            aspect=self.aspect_limit,
        ):
            raise ValueError("Return via dimension bounds cannot satisfy annular or aspect limits")
        if self.layer_span is not None and (
            self.layer_span[0] == self.layer_span[1]
            or not all(is_canonical_copper_layer(layer) for layer in self.layer_span)
        ):
            raise ValueError("Return via layer span requires two distinct canonical copper layers")
        if self.layer_span is not None and self.kind is not None:
            outer = len(set(self.layer_span) & {"F.Cu", "B.Cu"})
            if (
                self.kind == "through"
                and outer != 2
                or self.kind == "blind"
                and outer != 1
                or self.kind == "buried"
                and outer != 0
            ):
                raise ValueError("Return via kind conflicts with its copper layer span")
        if all(
            value is None
            for value in (
                self.maximum_endpoint_distance_nm,
                self.minimum_center_spacing_nm,
                self.maximum_nearest_center_spacing_nm,
                self.maximum_stitch_hop_nm,
                self.minimum_copper_gap_nm,
                self.minimum_count,
                self.minimum_diameter_nm,
                self.maximum_diameter_nm,
                self.minimum_drill_nm,
                self.maximum_drill_nm,
                self.minimum_annular_width_nm,
                self.aspect_limit,
                self.barrel_screen,
                self.bank_current,
            )
        ):
            raise ValueError("Return via limits require at least one reviewed dimension or count")
        return self
